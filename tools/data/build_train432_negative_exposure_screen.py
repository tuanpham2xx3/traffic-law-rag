"""Screen evaluation queries against every negative passage used in TRAIN.

This complements build_train432_train_exposure_screen.py, which scans positives.
Negative examples can still contain an evaluation answer fact, so they are scored
and reviewed as a separate immutable catalog. Ranking is candidate generation only.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from tools.data.all33_answer_units import ROOT, load_jsonl, write_stage
from traffic_corpus.chunking.bm25 import build_bm25_index, search
from traffic_rag.runtime.onnx_reranker import OnnxCrossEncoderReranker

V3 = ROOT / "reports/train432-pretrain-v3"
TRAIN = V3 / "06-safe-training-data-v3/questions.jsonl"
TRAIN_PAIRS = V3 / "06-safe-training-data-v3/train-pairs.jsonl"
BASELINE_PAIRS = ROOT / "reports/train332-colab-v2/train_pairs.jsonl"
BASELINE_MANIFEST = ROOT / "reports/train332-colab-v2/manifest.json"
EVAL = V3 / "05-validation-reviewed-v2/questions.jsonl"
TEST = V3 / "05-test-reviewed-v2/questions.jsonl"
MODEL = ROOT / "reports/train332-colab-v2/baseline/model-int8.onnx"
TOKENIZER = ROOT / "reports/train332-colab-v2/tokenizer"
OUT = V3 / "07-train-negative-exposure-screen-v1"
TOP_K = 10
RERANK_K = 50


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def negative_candidates() -> list[dict]:
    questions = {q["id"]: q for q in load_jsonl(TRAIN)}
    rows: list[dict] = []
    for pair in load_jsonl(TRAIN_PAIRS):
        if float(pair.get("label", 0)) != 0.0:
            continue
        qid = pair["query_id"]
        q = questions[qid]
        text = str(pair.get("passage") or "").strip()
        if not text:
            raise ValueError(f"empty_final_train_negative:{qid}")
        pid = str(pair.get("pair_id") or "")
        if not pid:
            raise ValueError(f"missing_final_train_negative_pair_id:{qid}")
        rows.append({
            "candidate_id": f"final-negative::{pid}", "train_query_id": qid,
            "train_query": q["query"], "train_required_facts": q["required_facts"],
            "passage": text,
            "canonical_family": pair.get("canonical_family") or q.get("canonical_family"),
            "source": "final_train431_negative", "source_split": q.get("split"),
            "train_label": 0.0,
        })

    for pair in load_jsonl(BASELINE_PAIRS):
        if float(pair.get("label", 0)) != 0.0:
            continue
        query = str(pair.get("query") or "").strip()
        text = str(pair.get("passage") or "").strip()
        if not query or not text:
            raise ValueError("empty_baseline_train_negative")
        key = sha((query + "\0" + text).encode("utf-8"))
        rows.append({
            "candidate_id": f"baseline-negative::{key[:20]}",
            "train_query_id": pair.get("query_id"), "train_query": query,
            "train_required_facts": [], "passage": text,
            "canonical_family": pair.get("canonical_family"),
            "source": "historical_baseline_train332_negative",
            "source_split": "train", "train_label": 0.0,
        })

    unique: dict[tuple[str, str], dict] = {}
    for row in rows:
        key = (row["candidate_id"], sha(row["passage"].encode("utf-8")))
        unique[key] = row
    return list(unique.values())


def build() -> dict:
    if OUT.exists():
        raise FileExistsError(f"immutable_output_exists:{OUT}")
    train = negative_candidates()
    queries = load_jsonl(EVAL) + load_jsonl(TEST)
    if len(queries) != 170 or len({q["id"] for q in queries}) != 170:
        raise ValueError("expected_170_frozen_evaluation_queries")
    chunks = [{
        "chunk_id": row["candidate_id"], "doc_id": row.get("canonical_family") or "train",
        "heading_text": row.get("canonical_family") or "", "text": row["passage"],
    } for row in train]
    by_id = {row["candidate_id"]: row for row in train}
    index = build_bm25_index(chunks, text_mode="enriched_text_lite")
    reranker = OnnxCrossEncoderReranker(
        MODEL, tokenizer_dir=TOKENIZER, batch_size=24, max_length=384, intra_op_threads=4,
    )
    output = []
    for q in queries:
        bm_rows = search(index, q["query"], top_k=min(RERANK_K, len(train)),
                         query_strategy="normalized_rerank")
        bm_rank = {row["chunk_id"]: i + 1 for i, row in enumerate(bm_rows)}
        first_stage = [by_id[row["chunk_id"]] for row in bm_rows]
        scores = reranker.score(q["query"], [row["passage"] for row in first_stage])
        order = sorted(range(len(first_stage)), key=lambda i: (-scores[i], first_stage[i]["candidate_id"]))
        rerank_rank = {first_stage[i]["candidate_id"]: rank + 1 for rank, i in enumerate(order)}
        score_by_id = {row["candidate_id"]: float(scores[i]) for i, row in enumerate(first_stage)}
        shortlist = set(list(bm_rank)[:TOP_K]) | {first_stage[i]["candidate_id"] for i in order[:TOP_K]}
        selected = sorted(shortlist, key=lambda cid: (min(bm_rank.get(cid, 10**9), rerank_rank.get(cid, 10**9)), cid))
        output.append({
            "query_id": q["id"], "split": q["split"], "query": q["query"],
            "required_facts": q["required_facts"], "candidate_count_scored": len(train),
            "candidate_count_reviewed": len(selected),
            "candidates": [{
                **by_id[cid], "bm25_rank": bm_rank.get(cid),
                "baseline_reranker_rank": rerank_rank.get(cid),
                "baseline_reranker_score": score_by_id.get(cid),
                "passage_sha256": sha(by_id[cid]["passage"].encode("utf-8")),
            } for cid in selected],
        })
    summary = {
        "schema": "train432-evaluation-to-train-negative-semantic-screen-v1",
        "gate": "PASS_NEGATIVE_CATALOG_SCORING_PENDING_HUMAN_REVIEW",
        "evaluation_queries": len(queries), "train_negative_candidates": len(train),
        "all_pairs_scored": len(queries) * len(train),
        "candidate_channels": [
            "runtime BM25 normalized-rerank over every final and historical TRAIN negative pair",
            f"pinned baseline ONNX reranker over each query's top-{RERANK_K} BM25 negative candidates",
        ],
        "bm25_corpus_size_per_query": len(train),
        "reranker_pairs_scored_per_query_max": RERANK_K,
        "top_k_per_channel": TOP_K,
        "candidate_pairs_for_human_review": sum(row["candidate_count_reviewed"] for row in output),
        "evaluation_authorized": False, "train_admitted": False,
        "limitations": [
            "This is a candidate shortlist over the complete negative-pair catalog; semantic clearance requires human review.",
            "Negative passages can still contain evaluation facts; a negative label for its paired TRAIN query does not make the passage universally irrelevant.",
            "The baseline reranker only generates candidates and is not a judge.",
            "This bounded multi-channel screen does not certify legal-current status or unrecorded semantic relations.",
        ],
    }
    inputs = [TRAIN, TRAIN_PAIRS, BASELINE_PAIRS, BASELINE_MANIFEST, EVAL, TEST,
              MODEL, TOKENIZER / "tokenizer.json", Path(__file__)]
    write_stage(OUT, {"candidate-packets.jsonl": output, "summary.json": summary},
                schema=summary["schema"], inputs=inputs, passed=True)
    return summary


if __name__ == "__main__":
    print(json.dumps(build(), ensure_ascii=False, indent=2))
