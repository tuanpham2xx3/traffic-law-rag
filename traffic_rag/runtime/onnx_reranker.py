"""CPU-safe ONNX cross-encoder reranking with deterministic fallback."""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any, Protocol

import numpy as np


class RerankerLike(Protocol):
    def rerank(
        self,
        query: str,
        rows: list[dict[str, Any]],
        chunks_by_id: dict[str, dict[str, Any]],
        *,
        top_k: int,
    ) -> list[dict[str, Any]]: ...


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
        batch_size: int = 8,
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

            tokenizer_path = (tokenizer_dir or self.model_path.parent) / "tokenizer.json"
            tokenizer = Tokenizer.from_file(str(tokenizer_path))
            tokenizer.enable_truncation(max_length=self.max_length)
            tokenizer.enable_padding(pad_id=1, pad_token="<pad>")
        if session is None:
            import onnxruntime as ort

            options = ort.SessionOptions()
            options.intra_op_num_threads = max(1, int(intra_op_threads))
            options.inter_op_num_threads = 1
            options.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
            session = ort.InferenceSession(
                str(self.model_path),
                sess_options=options,
                providers=["CPUExecutionProvider"],
            )
        self.tokenizer = tokenizer
        self.session = session
        self.input_names = {item.name for item in self.session.get_inputs()}

    def _inputs(self, query: str, texts: list[str]) -> dict[str, np.ndarray]:
        if callable(self.tokenizer):
            encoded = self.tokenizer(
                [query] * len(texts),
                texts,
                padding=True,
                truncation=True,
                max_length=self.max_length,
                return_tensors="np",
            )
            values = {key: np.asarray(value, dtype=np.int64) for key, value in encoded.items()}
        else:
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
            batch = texts[start : start + self.batch_size]
            output = self.session.run(None, self._inputs(query, batch))[0]
            scores.extend(float(value) for value in np.asarray(output).reshape(-1))
        return scores

    def rerank(
        self,
        query: str,
        rows: list[dict[str, Any]],
        chunks_by_id: dict[str, dict[str, Any]],
        *,
        top_k: int,
    ) -> list[dict[str, Any]]:
        candidates = [dict(row) for row in rows]
        texts = [_candidate_text(chunks_by_id.get(str(row.get("chunk_id") or ""), {})) for row in candidates]
        scores = self.score(query, texts)
        for source_rank, (row, score) in enumerate(zip(candidates, scores, strict=True), start=1):
            row["source_rank"] = source_rank
            row["reranker_score"] = score
        candidates.sort(key=lambda row: (-float(row["reranker_score"]), int(row["source_rank"])))
        return candidates[:top_k]


def rerank_with_fallback(
    *,
    query: str,
    rows: list[dict[str, Any]],
    chunks_by_id: dict[str, dict[str, Any]],
    reranker: RerankerLike,
    top_k: int,
    max_latency_ms: float,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    started = time.perf_counter()
    try:
        ranked = reranker.rerank(query, rows, chunks_by_id, top_k=top_k)
    except Exception as exc:
        return rows[:top_k], {
            "applied": False,
            "fallback": type(exc).__name__,
            "latency_ms": (time.perf_counter() - started) * 1000,
        }
    latency_ms = (time.perf_counter() - started) * 1000
    if latency_ms > max_latency_ms:
        return rows[:top_k], {
            "applied": False,
            "fallback": "latency_budget_exceeded",
            "latency_ms": latency_ms,
        }
    return ranked, {"applied": True, "fallback": None, "latency_ms": latency_ms}
