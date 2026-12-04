"""Exhaustive scoring against known TRAIN examples; emit only nearest candidates for human adjudication.

Every frozen evaluation query is scored against every source-bound positive in
the final TRAIN431 derivative and the earlier baseline training bundle. This is
candidate generation only: no score automatically clears semantic overlap.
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
OUT = V3 / "07-train-exposure-screen-v1"
TOP_K = 10
RERANK_K = 50


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def positive_candidates() -> list[dict]:
    rows = []
    questions = {q["id"]: q for q in load_jsonl(TRAIN)}
    for pos in load_jsonl(TRAIN_PAIRS):
        if float(pos.get("label", 0)) != 1.0:
            continue
        q = questions[pos["query_id"]]
        text = str(pos.get("passage") or "").strip()
        if not text:
            raise ValueError(f"empty_final_train_positive:{q['id']}")
        rows.append({
            "candidate_id": f"final::{q['id']}", "train_query_id": q["id"],
            "train_query": q["query"], "train_required_facts": q["required_facts"],
            "passage": text, "canonical_family": pos.get("canonical_family") or q["canonical_family"],
            "source": "final_train431", "source_split": q.get("split"),
        })
    old_pairs = load_jsonl(BASELINE_PAIRS)
    old_groups: dict[str, list[dict]] = {}
    for p in old_pairs:
        if float(p.get("label", 0)) == 1.0:
            old_groups.setdefault(p["query"], []).append(p)
    for query, group in old_groups.items():
        for p in group:
            text = str(p.get("passage") or "").strip()
            if not text:
                raise ValueError("empty_baseline_train_positive")
            rows.append({
                "candidate_id": "baseline::" + sha((query + "\0" + text).encode("utf-8"))[:20],
                "train_query_id": None, "train_query": query,
                "train_required_facts": [], "passage": text,
                "canonical_family": p.get("canonical_family"),
                "source": "historical_baseline_train332", "source_split": "train",
            })
    unique = {}
    for row in rows:
        # Preserve both provenance rows if they share content; they may come from
        # different query/family lineages and that information matters to review.
        unique[(row["candidate_id"], sha(row["passage"].encode("utf-8")))] = row
    return list(unique.values())


def build() -> dict:
    if OUT.exists():
        raise FileExistsError(f"immutable_output_exists:{OUT}")
    train = positive_candidates()
    queries = load_jsonl(EVAL) + load_jsonl(TEST)
    if len(queries) != 170 or len({q["id"] for q in queries}) != 170:
        raise ValueError("expected_170_frozen_evaluation_queries")
    chunks = []
    by_id = {}
    for r in train:
        chunk = {"chunk_id": r["candidate_id"], "doc_id": r.get("canonical_family", "") or "train",
                 "heading_text": r.get("canonical_family", ""), "text": r["passage"]}
        chunks.append(chunk)
        by_id[r["candidate_id"]] = r
    index = build_bm25_index(chunks, text_mode="enriched_text_lite")
    reranker = OnnxCrossEncoderReranker(
        MODEL, tokenizer_dir=TOKENIZER, batch_size=24, max_length=384, intra_op_threads=4,
    )
    output = []
    for q in queries:
        query = q["query"]
        # Search the whole TRAIN-positive catalog, then apply the local model to
        # a bounded first-stage set, matching the serving retrieval→rerank flow.
        bm_rows = search(index, query, top_k=min(RERANK_K, len(train)), query_strategy="normalized_rerank")
        bm_rank = {row["chunk_id"]: i + 1 for i, row in enumerate(bm_rows)}
        first_stage = [by_id[row["chunk_id"]] for row in bm_rows]
        scored = reranker.score(query, [r["passage"] for r in first_stage])
        rerank_order = sorted(range(len(first_stage)), key=lambda i: (-scored[i], first_stage[i]["candidate_id"]))
        rerank_rank = {first_stage[idx]["candidate_id"]: rank + 1 for rank, idx in enumerate(rerank_order)}
        score_by_id = {r["candidate_id"]: float(scored[i]) for i, r in enumerate(first_stage)}
        shortlist = set(list(bm_rank)[:TOP_K]) | {first_stage[i]["candidate_id"] for i in rerank_order[:TOP_K]}
        selected = sorted(shortlist, key=lambda cid: (min(bm_rank.get(cid, 10**9), rerank_rank.get(cid, 10**9)), cid))
        output.append({
            "query_id": q["id"], "split": q["split"], "query": query,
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
        "schema": "train432-evaluation-to-train-semantic-screen-v1",
        "gate": "PASS_EXHAUSTIVE_CANDIDATE_SCORING_PENDING_HUMAN_REVIEW",
        "evaluation_queries": len(queries), "train_positive_candidates": len(train),
        "all_pairs_scored": len(queries) * len(train),
        "candidate_channels": ["runtime BM25 normalized-rerank over every known TRAIN positive", f"pinned baseline ONNX reranker over the top-{RERANK_K} BM25 candidates"],
        "bm25_corpus_size_per_query": len(train), "reranker_pairs_scored_per_query_max": RERANK_K,
        "top_k_per_channel": TOP_K,
        "candidate_pairs_for_human_review": sum(r["candidate_count_reviewed"] for r in output),
        "evaluation_authorized": False, "train_admitted": False,
        "limitations": [
            "The full TRAIN-positive catalog was scanned by BM25; the baseline reranker rescored its top-50 only. Scores generate a shortlist and cannot automatically establish semantic novelty or clearance.",
            "Human reviewers must read each exported candidate against all required facts and source scope.",
            "The baseline reranker is trained data and is used only as a candidate generator, never as a judge.",
            "This finite full-corpus scoring pass does not certify legal-current status or relations not represented in the pinned registries.",
        ],
    }
    inputs = [TRAIN, TRAIN_PAIRS, BASELINE_PAIRS, BASELINE_MANIFEST, EVAL, TEST, MODEL, TOKENIZER / "tokenizer.json", Path(__file__)]
    write_stage(OUT, {"candidate-packets.jsonl": output, "summary.json": summary},
                schema=summary["schema"], inputs=inputs, passed=True)
    return summary


if __name__ == "__main__":
    print(json.dumps(build(), ensure_ascii=False, indent=2))
