"""Build blind evaluation pools from the full pinned-source runtime chunk corpus."""
from __future__ import annotations

import json
from pathlib import Path

from tokenizers import Tokenizer

from tools.data.all33_answer_units import ROOT, load_jsonl, sha_bytes, write_stage
from tools.data.build_train432_independent_eval_corpus import OUT as CORPUS_DIR
from traffic_rag.runtime.retriever import RuntimeRetriever, RuntimeRetrieverConfig


REPORT = ROOT / "reports/train432-pretrain-v3"
OUT = REPORT / "05-independent-eval-pools-v2"
MAX_LENGTH = 384


def model_visible_prefix(tokenizer: Tokenizer, query: str, passage: str) -> tuple[str, int]:
    """Return exact passage prefix visible to the pinned reranker tokenizer."""
    tokenizer.enable_truncation(max_length=MAX_LENGTH, direction="right")
    encoding = tokenizer.encode(query, passage)
    if len(encoding.ids) > MAX_LENGTH:
        raise ValueError("tokenizer_truncation_contract_failed")
    query_only = tokenizer.encode(query)
    if len(query_only.ids) > MAX_LENGTH - 4:
        raise ValueError("query_exceeds_pair_budget")
    ends = [end for sequence, (_, end) in zip(encoding.sequence_ids, encoding.offsets) if sequence == 1 and end > 0]
    if not ends:
        raise ValueError("reranker_visible_passage_empty")
    visible = passage[:max(ends)]
    check = tokenizer.encode(query, visible)
    if len(check.ids) > MAX_LENGTH:
        raise ValueError("visible_prefix_exceeds_pair_budget")
    return visible, len(check.ids)


def build_pools(*, corpus_path: Path, questions: list[dict], tokenizer_path: Path) -> tuple[list[dict], dict]:
    corpus = load_jsonl(corpus_path)
    if any(row["chunk_id"].startswith(("source-unit::", "reviewed-eval-window::")) for row in corpus):
        raise ValueError("target_or_answer_unit_chunk_injection_detected")
    tokenizer = Tokenizer.from_file(str(tokenizer_path))
    retriever = RuntimeRetriever(RuntimeRetrieverConfig(
        variant="bm25_safe_router", chunks_path=corpus_path,
        top_k=10, candidate_k=50, reranker_enabled=False,
    ))
    by_id = {row["chunk_id"]: row for row in corpus}
    pools = []
    for question in questions:
        result = retriever.retrieve(question["query"])
        candidates = []
        for scored in result["candidate_pool"]:
            source = by_id[scored["chunk_id"]]
            full = str(source.get("text") or "").strip()
            visible, pair_tokens = model_visible_prefix(tokenizer, question["query"], full)
            candidates.append({
                "rank": scored["pool_rank"],
                "chunk_id": source["chunk_id"],
                "doc_id": source["doc_id"],
                "source_id": source["source_id"],
                "source_file_sha256": source["source_file_sha256"],
                "source_doc_id": source.get("source_doc_id"),
                "article_path": source.get("article_path") or {},
                "heading_chain": source.get("heading_chain") or [],
                "page_start": source.get("page_start"),
                "page_end": source.get("page_end"),
                "score": scored.get("score"),
                "bm25_rank": scored.get("bm25_rank"),
                "full_passage_sha256": sha_bytes(full.encode("utf-8")),
                "passage": visible,
                "passage_sha256": sha_bytes(visible.encode("utf-8")),
                "pair_tokens": pair_tokens,
                "truncated_for_model": visible != full,
                "label_status": "PENDING_RELEVANCE_REVIEW",
            })
        if len(candidates) != 50:
            raise ValueError(f"candidate_pool_not_50:{question['id']}:{len(candidates)}")
        pools.append({
            "query_id": question["id"], "split": question["split"], "query": question["query"],
            "required_facts": question["required_facts"],
            "expected_answer": question["expected_answer"],
            "candidates": candidates,
            "retriever": "RuntimeRetriever/bm25_safe_router",
            "reranker_scoring": False,
            "retriever_latency_ms": result["latency_ms"],
        })
    summary = {
        "schema": "train432-independent-evaluation-pools-v1",
        "queries": len(pools), "pool_min": min((len(row["candidates"]) for row in pools), default=0),
        "candidate_pairs": sum(len(row["candidates"]) for row in pools),
        "relevance_reviews_pending": sum(len(row["candidates"]) for row in pools),
        "candidate_pair_max_tokens": max((c["pair_tokens"] for row in pools for c in row["candidates"]), default=0),
        "truncated_candidates": sum(c["truncated_for_model"] for row in pools for c in row["candidates"]),
        "model_scoring_runs": 0,
        "target_derived_windows": 0,
        "candidate_hit_metrics": "not computed until blind relevance receipts are complete",
        "test_policy": "locked; pool hash freezes before any model experiment",
    }
    return pools, summary


def main() -> None:
    if OUT.exists():
        raise ValueError(f"immutable_output_exists:{OUT}")
    corpus_path = CORPUS_DIR / "chunks.jsonl"
    v3 = REPORT
    questions = load_jsonl(v3 / "05-validation-reviewed-v2/questions.jsonl") + load_jsonl(v3 / "05-test-reviewed-v2/questions.jsonl")
    tokenizer_path = ROOT / "reports/train332-colab-v2/tokenizer/tokenizer.json"
    pools, summary = build_pools(corpus_path=corpus_path, questions=questions, tokenizer_path=tokenizer_path)
    if summary["queries"] != 170 or summary["candidate_pairs"] != 8500 or summary["candidate_pair_max_tokens"] > MAX_LENGTH:
        raise ValueError("independent_pool_integrity_failed")
    write_stage(
        OUT, {"pools.jsonl": pools, "summary.json": summary},
        schema="train432-independent-evaluation-pools-v1",
        inputs=[CORPUS_DIR / "manifest.json", v3 / "05-validation-reviewed-v2/manifest.json",
                v3 / "05-test-reviewed-v2/manifest.json", tokenizer_path, Path(__file__),
                ROOT / "traffic_rag/runtime/retriever.py", ROOT / "traffic_corpus/chunking/bm25.py",
                ROOT / "traffic_rag/runtime/onnx_reranker.py"],
        passed=False,
    )
    print(json.dumps(summary, ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()
