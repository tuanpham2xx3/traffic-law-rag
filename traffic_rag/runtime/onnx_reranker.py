"""CPU-safe ONNX cross-encoder reranking with deterministic fallback."""

from __future__ import annotations

from collections.abc import Sequence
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


def _effective_encoding_length(encoding: Any) -> int:
    """Return unpadded token count from an encoding without mutating tokenizer state."""
    ids_len = len(encoding.ids)
    if ids_len == 0:
        return 0
    mask = encoding.attention_mask
    if len(mask) >= ids_len and mask[ids_len - 1] == 1:
        return ids_len
    trimmed = min(ids_len, len(mask))
    while trimmed > 0 and mask[trimmed - 1] == 0:
        trimmed -= 1
    return trimmed


class OnnxCrossEncoderReranker:
    def __init__(
        self,
        model_path: Path,
        *,
        tokenizer_dir: Path | None = None,
        batch_size: int = 4,
        max_length: int = 384,
        intra_op_threads: int = 2,
        pad_id: int = 1,
        tokenizer: Any | None = None,
        session: Any | None = None,
    ) -> None:
        self.model_path = Path(model_path)
        self.batch_size = max(1, int(batch_size))
        self.max_length = max(32, int(max_length))
        self.pad_id = int(pad_id)
        if tokenizer is None:
            from tokenizers import Tokenizer

            tokenizer = Tokenizer.from_file(str((tokenizer_dir or self.model_path.parent) / "tokenizer.json"))
            tokenizer.enable_truncation(max_length=self.max_length)
            # Disable tokenizer-level padding once at init so batch scoring is thread-safe
            # and each dynamic micro-batch pads only to its local max sequence length.
            tokenizer.no_padding()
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

    def _build_batch_inputs(
        self,
        encodings: Sequence[Any],
        lengths: Sequence[int],
        indices: Sequence[int],
    ) -> dict[str, np.ndarray]:
        max_len = max((lengths[idx] for idx in indices), default=0)
        max_len = max(1, max_len)
        batch_len = len(indices)
        input_ids = np.full((batch_len, max_len), self.pad_id, dtype=np.int64)
        attention_mask = np.zeros((batch_len, max_len), dtype=np.int64)
        need_type_ids = "token_type_ids" in self.input_names
        token_type_ids = np.zeros((batch_len, max_len), dtype=np.int64) if need_type_ids else None

        for row_idx, pair_idx in enumerate(indices):
            enc = encodings[pair_idx]
            seq_len = lengths[pair_idx]
            if seq_len <= 0:
                continue
            input_ids[row_idx, :seq_len] = enc.ids[:seq_len]
            attention_mask[row_idx, :seq_len] = enc.attention_mask[:seq_len]
            if token_type_ids is not None:
                type_ids = getattr(enc, "type_ids", None)
                if type_ids is not None:
                    token_type_ids[row_idx, :seq_len] = type_ids[:seq_len]

        values: dict[str, np.ndarray] = {
            "input_ids": input_ids,
            "attention_mask": attention_mask,
        }
        if token_type_ids is not None:
            values["token_type_ids"] = token_type_ids
        return {name: value for name, value in values.items() if name in self.input_names}

    def _inputs(self, query: str, texts: list[str]) -> dict[str, np.ndarray]:
        encodings = self.tokenizer.encode_batch([(query, text) for text in texts])
        lengths = [_effective_encoding_length(enc) for enc in encodings]
        return self._build_batch_inputs(encodings, lengths, list(range(len(encodings))))

    def score_pairs(
        self,
        pairs: Sequence[tuple[str, str]],
        *,
        sort_by_length: bool = True,
    ) -> list[float]:
        """Score arbitrary (text_a, text_b) pairs with dedup and dynamic-length micro-batching."""
        if not pairs:
            return []

        pair_to_unique_idx: dict[tuple[str, str], int] = {}
        unique_pairs: list[tuple[str, str]] = []
        index_map: list[int] = []
        for text_a, text_b in pairs:
            key = (str(text_a), str(text_b))
            uidx = pair_to_unique_idx.get(key)
            if uidx is None:
                uidx = len(unique_pairs)
                pair_to_unique_idx[key] = uidx
                unique_pairs.append(key)
            index_map.append(uidx)

        encodings = self.tokenizer.encode_batch(unique_pairs)
        lengths = [_effective_encoding_length(enc) for enc in encodings]
        num_unique = len(unique_pairs)
        if sort_by_length and num_unique > self.batch_size:
            order = sorted(range(num_unique), key=lambda idx: (lengths[idx], idx))
        else:
            order = list(range(num_unique))

        unique_scores = [0.0] * num_unique
        for start in range(0, num_unique, self.batch_size):
            batch_indices = order[start : start + self.batch_size]
            inputs = self._build_batch_inputs(encodings, lengths, batch_indices)
            output = self.session.run(None, inputs)[0]
            flat = np.asarray(output).reshape(-1)
            for row_idx, pair_idx in enumerate(batch_indices):
                unique_scores[pair_idx] = float(flat[row_idx])

        return [unique_scores[uidx] for uidx in index_map]

    def score(self, query: str, texts: Sequence[str]) -> list[float]:
        if not texts:
            return []
        # Preserve candidate batch order on single-query scoring so INT8 dynamic activation
        # quantization produces exact baseline parity while still deduplicating repeat texts.
        return self.score_pairs([(query, text) for text in texts], sort_by_length=False)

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

    pair_scorer = getattr(reranker, "score_pairs", None)
    try:
        result = run_claim_evidence_union(
            query,
            blind_cands,
            scorer,
            config=UnionConfig(top_k=top_k, enable_article_clause_expansion=enable_article_clause_expansion),
            pair_scorer=pair_scorer if callable(pair_scorer) else None,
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
