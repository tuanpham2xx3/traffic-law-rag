"""Screen unselected held source scopes against every TRAIN pair for replacement capacity.

This stage does not author questions, clear source scopes, or authorize evaluation.
It supplies a bounded BM25/reranker shortlist for independent source-scope review.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from tools.data.all33_answer_units import ROOT, load_jsonl, write_stage
from tools.data.build_train432_train_exposure_screen import positive_candidates
from tools.data.build_train432_negative_exposure_screen import negative_candidates
from tools.data.train432_normalize_metadata import digest
from traffic_corpus.chunking.bm25 import build_bm25_index, search
from traffic_rag.runtime.onnx_reranker import OnnxCrossEncoderReranker

V3 = ROOT / "reports/train432-pretrain-v3"
SCOPE_PATHS = [
    ROOT / "reports/train432-pretrain-v2/evaluation-scope-audit/reviewed-source-scopes.jsonl",
    ROOT / "reports/train432-pretrain-v2/evaluation-scope-audit/extra-scopes-v2.jsonl",
    V3 / "evaluation-extra2-scopes/scopes.jsonl",
]
HELD = V3 / "04-frozen-evaluation-allocation/held-scopes.json"
ALLOC = V3 / "04-frozen-evaluation-allocation/evaluation-slots.jsonl"
MODEL = ROOT / "reports/train332-colab-v2/baseline/model-int8.onnx"
TOKENIZER = ROOT / "reports/train332-colab-v2/tokenizer"
OUT = V3 / "07-held-scope-exposure-screen-v1"
TOP_K = 10
RERANK_K = 50


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def reserve_scopes() -> list[dict]:
    records = [r for path in SCOPE_PATHS for r in load_jsonl(path)]
    by_id = {r["scope_id"]: r for r in records}
    if len(by_id) != len(records):
        raise ValueError("duplicate_scope_id_across_scope_sources")
    held = json.loads(HELD.read_text(encoding="utf-8"))
    selected = {r["scope_id"] for r in load_jsonl(ALLOC)}
    if set(held) & selected:
        raise ValueError("held_scope_already_selected")
    if not set(held) <= set(by_id):
        raise ValueError("held_scope_missing_source_record")
    return [by_id[sid] for sid in sorted(held)]


def main() -> None:
    if OUT.exists():
        raise FileExistsError(f"immutable_output_exists:{OUT}")
    scopes = reserve_scopes()
    train = positive_candidates() + negative_candidates()
    ids = [r["candidate_id"] for r in train]
    if len(ids) != len(set(ids)):
        raise ValueError("duplicate_train_candidate_id_across_labels")
    chunks = [{
        "chunk_id": r["candidate_id"], "doc_id": r.get("canonical_family") or "train",
        "heading_text": r.get("canonical_family") or "", "text": r["passage"],
    } for r in train]
    by_id = {r["candidate_id"]: r for r in train}
    index = build_bm25_index(chunks, text_mode="enriched_text_lite")
    reranker = OnnxCrossEncoderReranker(
        MODEL, tokenizer_dir=TOKENIZER, batch_size=24, max_length=384, intra_op_threads=4,
    )
    packets = []
    for scope in scopes:
        query = str(scope.get("fact_quote") or "").strip()
        if not query:
            raise ValueError(f"empty_reserve_scope_fact:{scope['scope_id']}")
        bm_rows = search(index, query, top_k=min(RERANK_K, len(train)),
                         query_strategy="normalized_rerank")
        bm_rank = {row["chunk_id"]: i + 1 for i, row in enumerate(bm_rows)}
        first = [by_id[row["chunk_id"]] for row in bm_rows]
        scores = reranker.score(query, [r["passage"] for r in first])
        order = sorted(range(len(first)), key=lambda i: (-scores[i], first[i]["candidate_id"]))
        rr_rank = {first[i]["candidate_id"]: rank + 1 for rank, i in enumerate(order)}
        score_by_id = {r["candidate_id"]: float(scores[i]) for i, r in enumerate(first)}
        short = set(list(bm_rank)[:TOP_K]) | {first[i]["candidate_id"] for i in order[:TOP_K]}
        selected = sorted(short, key=lambda cid: (min(bm_rank.get(cid, 10**9), rr_rank.get(cid, 10**9)), cid))
        packets.append({
            "scope_id": scope["scope_id"], "scope_digest": digest(scope),
            "scope": scope, "scope_fact_as_query": query,
            "required_scope_fact": scope.get("fact_quote"),
            "candidate_count_scored": len(train), "candidate_count_reviewed": len(selected),
            "candidates": [{
                **by_id[cid], "bm25_rank": bm_rank.get(cid),
                "baseline_reranker_rank": rr_rank.get(cid),
                "baseline_reranker_score": score_by_id.get(cid),
                "passage_sha256": sha(by_id[cid]["passage"].encode("utf-8")),
            } for cid in selected],
        })
    summary = {
        "schema": "train432-held-source-scope-to-train-exposure-screen-v1",
        "gate": "PASS_HELD_SCOPE_CANDIDATE_SCORING_PENDING_HUMAN_REVIEW",
        "held_source_scopes": len(scopes), "train_pair_passages": len(train),
        "bm25_query_passage_pairs": len(scopes) * len(train),
        "reranker_pairs_scored": len(scopes) * min(RERANK_K, len(train)),
        "candidate_channels": ["BM25 over every final/historical positive and negative TRAIN passage",
                               f"baseline ONNX reranker over each scope's BM25 top-{RERANK_K}"],
        "review_candidate_pairs": sum(p["candidate_count_reviewed"] for p in packets),
        "evaluation_authorized": False, "questions_authored": 0, "train_admitted": False,
        "limitations": [
            "Scope fact text is a retrieval probe, not an authored user question.",
            "Ranking scores only shortlist passages; reviewers must compare source fact, actors, scope and legal effect.",
            "A scope with no shortlisted overlap is only bounded-cleared after manual review and source/relation obligations.",
            "No source scope, split, or evaluation authorization is changed by this stage.",
        ],
    }
    inputs = [*SCOPE_PATHS, HELD, ALLOC, V3 / "04-frozen-evaluation-allocation/manifest.json",
              V3 / "06-safe-training-data-v3/questions.jsonl",
              V3 / "06-safe-training-data-v3/train-pairs.jsonl",
              ROOT / "reports/train332-colab-v2/train_pairs.jsonl",
              ROOT / "reports/train332-colab-v2/manifest.json", MODEL,
              TOKENIZER / "tokenizer.json", Path(__file__)]
    write_stage(OUT, {"review-packets.jsonl": packets, "summary.json": summary},
                schema=summary["schema"], inputs=inputs, passed=True)
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
