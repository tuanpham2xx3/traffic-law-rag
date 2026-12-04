"""CPU-safe ONNX cross-encoder reranking with deterministic fallback."""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any, Protocol

import numpy as np

from traffic_rag.runtime.claim_evidence_union import UnionConfig, run_claim_evidence_union


class RerankerLike(Protocol):
    def rerank(self, query: str, rows: list[dict[str, Any]], chunks_by_id: dict[str, dict[str, Any]], *, top_k: int) -> list[dict[str, Any]]: ...


def _candidate_text(chunk: dict[str, Any]) -> str:
    heading = str(chunk.get("heading_text") or "").strip()
    body = str(chunk.get("text") or chunk.get("content") or chunk.get("enriched_text_lite") or "").strip()
    return "\n".join(part for part in (heading, body) if part)


class OnnxCrossEncoderReranker:
    def __init__(
        self,
        model_path: Path,
        *,
        tokenizer_dir: Path | None = None,
        batch_size: int = 4,
        max_length: int = 384,
        intra_op_threads: int = 2,
        tokenizer: Any | None = None,
        session: Any | None = None,
    ) -> None:
        self.model_path = Path(model_path)
        self.batch_size = max(1, int(batch_size))
        self.max_length = max(32, int(max_length))
        if tokenizer is None:
            from tokenizers import Tokenizer

            tokenizer = Tokenizer.from_file(str((tokenizer_dir or self.model_path.parent) / "tokenizer.json"))
            tokenizer.enable_truncation(max_length=self.max_length)
            tokenizer.enable_padding(pad_id=1, pad_token="<pad>")
        if session is None:
            import onnxruntime as ort

            options = ort.SessionOptions()
            options.intra_op_num_threads = max(1, int(intra_op_threads))
            options.inter_op_num_threads = 1
            options.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
            session = ort.InferenceSession(str(self.model_path), sess_options=options, providers=["CPUExecutionProvider"])
        self.tokenizer = tokenizer
        self.session = session
        self.input_names = {item.name for item in self.session.get_inputs()}

    def _inputs(self, query: str, texts: list[str]) -> dict[str, np.ndarray]:
        encodings = self.tokenizer.encode_batch([(query, text) for text in texts])
        values = {
            "input_ids": np.asarray([item.ids for item in encodings], dtype=np.int64),
            "attention_mask": np.asarray([item.attention_mask for item in encodings], dtype=np.int64),
            "token_type_ids": np.asarray([item.type_ids for item in encodings], dtype=np.int64),
        }
        return {name: value for name, value in values.items() if name in self.input_names}

    def score(self, query: str, texts: list[str]) -> list[float]:
        scores: list[float] = []
        for start in range(0, len(texts), self.batch_size):
            output = self.session.run(None, self._inputs(query, texts[start : start + self.batch_size]))[0]
            scores.extend(float(value) for value in np.asarray(output).reshape(-1))
        return scores

    def rerank(self, query: str, rows: list[dict[str, Any]], chunks_by_id: dict[str, dict[str, Any]], *, top_k: int) -> list[dict[str, Any]]:
        candidates = [dict(row) for row in rows]
        scores = self.score(query, [_candidate_text(chunks_by_id.get(str(row.get("chunk_id") or ""), {})) for row in candidates])
        for source_rank, (row, score) in enumerate(zip(candidates, scores, strict=True), start=1):
            row.update(source_rank=source_rank, reranker_score=score)
        candidates.sort(key=lambda row: (-float(row["reranker_score"]), int(row["source_rank"])))
        return candidates[:top_k]


def rerank_with_fallback(*, query: str, rows: list[dict[str, Any]], chunks_by_id: dict[str, dict[str, Any]], reranker: RerankerLike, top_k: int, max_latency_ms: float) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    started = time.perf_counter()
    try:
        ranked = reranker.rerank(query, rows, chunks_by_id, top_k=top_k)
    except Exception as exc:
        return rows[:top_k], {"applied": False, "fallback": type(exc).__name__, "latency_ms": (time.perf_counter() - started) * 1000}
    latency_ms = (time.perf_counter() - started) * 1000
    if latency_ms > max_latency_ms:
        return rows[:top_k], {"applied": False, "fallback": "latency_budget_exceeded", "latency_ms": latency_ms}
    return ranked, {"applied": True, "fallback": None, "latency_ms": latency_ms}


def rerank_with_claim_union_fallback(
    *,
    query: str,
    rows: list[dict[str, Any]],
    chunks_by_id: dict[str, dict[str, Any]],
    reranker: RerankerLike,
    top_k: int,
    max_latency_ms: float,
    enable_article_clause_expansion: bool = False,
) -> tuple[list[dict[str, Any]], dict[str, Any], dict[str, Any]]:
    """Run P4 claim-wise evidence union reranking with strict latency/error fallback."""
    if not rows:
        return (
            [],
            {"applied": False, "fallback": "empty_rows", "latency_ms": 0.0},
            {"applied": False, "is_multi_claim": False, "claims": [], "claim_to_citations": {}, "stats": {}, "fallback": "empty_rows"},
        )
    scorer = getattr(reranker, "score", None)
    if not callable(scorer):
        ranked, measured = rerank_with_fallback(
            query=query,
            rows=rows,
            chunks_by_id=chunks_by_id,
            reranker=reranker,
            top_k=top_k,
            max_latency_ms=max_latency_ms,
        )
        return (
            ranked,
            measured,
            {"applied": False, "fallback": "scorer_unavailable", "is_multi_claim": False, "claims": [], "claim_to_citations": {}, "stats": {}},
        )

    started = time.perf_counter()
    rows_by_id: dict[str, tuple[int, dict[str, Any]]] = {}
    blind_cands: list[dict[str, Any]] = []
    for source_rank, row in enumerate(rows, start=1):
        cid = str(row.get("chunk_id") or "").strip()
        if not cid or cid in rows_by_id:
            continue
        rows_by_id[cid] = (source_rank, row)
        chunk = chunks_by_id.get(cid) or {}
        passage = _candidate_text(chunk) or cid
        cand: dict[str, Any] = {"chunk_id": cid, "passage": passage}
        doc_id = row.get("doc_id") or chunk.get("doc_id")
        if doc_id:
            cand["doc_id"] = doc_id
        if isinstance(chunk.get("article_path"), dict):
            cand["article_path"] = chunk["article_path"]
        blind_cands.append(cand)

    try:
        result = run_claim_evidence_union(
            query,
            blind_cands,
            scorer,
            config=UnionConfig(top_k=top_k, enable_article_clause_expansion=enable_article_clause_expansion),
        )
    except Exception as exc:
        latency_ms = (time.perf_counter() - started) * 1000
        fallback_name = type(exc).__name__
        return (
            rows[:top_k],
            {"applied": False, "fallback": fallback_name, "latency_ms": latency_ms},
            {"applied": False, "fallback": fallback_name, "is_multi_claim": False, "claims": [], "claim_to_citations": {}, "stats": {}},
        )

    latency_ms = (time.perf_counter() - started) * 1000
    if latency_ms > max_latency_ms:
        return (
            rows[:top_k],
            {"applied": False, "fallback": "latency_budget_exceeded", "latency_ms": latency_ms},
            {"applied": False, "fallback": "latency_budget_exceeded", "is_multi_claim": False, "claims": [], "claim_to_citations": {}, "stats": {}},
        )

    traces_by_id = {trace.chunk_id: trace for trace in result.traces}
    ranked_rows: list[dict[str, Any]] = []
    for cid in result.ordered_chunk_ids[:top_k]:
        source_rank, orig_row = rows_by_id[cid]
        trace = traces_by_id[cid]
        updated = dict(orig_row)
        updated.update(
            source_rank=source_rank,
            reranker_score=trace.global_score,
            p4_selection_reason=trace.selection_reason,
            p4_admitted_by_claims=list(trace.admitted_by_claims),
        )
        ranked_rows.append(updated)

    claim_union_meta = {
        "applied": True,
        "fallback": None,
        "version": result.decomposition.version,
        "is_multi_claim": result.decomposition.is_multi_claim,
        "claims": [
            {
                "claim_id": c.claim_id,
                "focus_text": c.focus_text,
                "retrieval_query": c.retrieval_query,
                "split_reason": c.split_reason,
            }
            for c in result.decomposition.claims
        ],
        "claim_to_citations": {k: list(v) for k, v in result.claim_to_citations.items()},
        "stats": dict(result.stats),
    }
    return ranked_rows, {"applied": True, "fallback": None, "latency_ms": latency_ms, "mode": "claim_evidence_union"}, claim_union_meta
