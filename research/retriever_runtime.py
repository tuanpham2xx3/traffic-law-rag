"""Runtime retriever adapter with feature-flagged C3 candidate support.

This module is intentionally small: the repository does not currently contain
a real API/app runtime, so R2 wires the runtime contract at the research layer
and exposes metadata a future API can log without leaking full prompts.
"""

from __future__ import annotations

import hashlib
import os
import time
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from chunking.bm25 import build_bm25_index
from research.answer_generation import load_jsonl
from research.phase4_targeted_rerank import run_variant


RETRIEVER_BM25_SAFE_ROUTER = "bm25_safe_router"
RETRIEVER_ROUTED_INTENT_RERANK = "routed_intent_rerank"
RETRIEVER_BM25_BASELINE = "bm25_baseline"
DEFAULT_RETRIEVER_VARIANT = RETRIEVER_BM25_SAFE_ROUTER
ROLLBACK_RETRIEVER_VARIANT = RETRIEVER_BM25_SAFE_ROUTER
ALLOWED_RETRIEVER_VARIANTS = {
    RETRIEVER_BM25_SAFE_ROUTER,
    RETRIEVER_ROUTED_INTENT_RERANK,
    RETRIEVER_BM25_BASELINE,
}
CONFIG_VERSION = "r2-runtime-adapter-v1"


@dataclass(frozen=True)
class RuntimeRetrieverConfig:
    variant: str = DEFAULT_RETRIEVER_VARIANT
    chunks_path: Path = Path("data/laws/chunks/corpus_v1_chunks.jsonl")
    top_k: int = 10
    candidate_k: int = 50
    config_version: str = CONFIG_VERSION


def query_hash(query: str) -> str:
    return hashlib.sha256(query.encode("utf-8")).hexdigest()


def config_from_env(env: dict[str, str] | None = None) -> RuntimeRetrieverConfig:
    values = env if env is not None else os.environ
    variant = values.get("RETRIEVER_VARIANT", DEFAULT_RETRIEVER_VARIANT)
    if variant not in ALLOWED_RETRIEVER_VARIANTS:
        raise ValueError(
            f"unsupported RETRIEVER_VARIANT={variant!r}; "
            f"allowed={sorted(ALLOWED_RETRIEVER_VARIANTS)}"
        )
    return RuntimeRetrieverConfig(variant=variant)


class RuntimeRetriever:
    def __init__(self, config: RuntimeRetrieverConfig | None = None) -> None:
        self.config = config or config_from_env()
        self._chunks: list[dict[str, Any]] | None = None
        self._chunks_by_id: dict[str, dict[str, Any]] | None = None
        self._index: dict[str, Any] | None = None

    @property
    def chunks(self) -> list[dict[str, Any]]:
        if self._chunks is None:
            self._chunks = load_jsonl(self.config.chunks_path)
        return self._chunks

    @property
    def chunks_by_id(self) -> dict[str, dict[str, Any]]:
        if self._chunks_by_id is None:
            self._chunks_by_id = {str(chunk["chunk_id"]): chunk for chunk in self.chunks}
        return self._chunks_by_id

    @property
    def index(self) -> dict[str, Any]:
        if self._index is None:
            self._index = build_bm25_index(self.chunks)
        return self._index

    def retrieve(self, query: str, *, request_id: str | None = None) -> dict[str, Any]:
        request_id = request_id or str(uuid.uuid4())
        started = time.perf_counter()
        rows, filters = run_variant(
            variant=self.config.variant,
            query=query,
            index=self.index,
            chunks_by_id=self.chunks_by_id,
            top_k=self.config.top_k,
            candidate_k=self.config.candidate_k,
        )
        latency_ms = (time.perf_counter() - started) * 1000
        ranked_chunks = []
        for rank, row in enumerate(rows, start=1):
            chunk_id = str(row["chunk_id"])
            chunk = self.chunks_by_id.get(chunk_id) or {}
            ranked_chunks.append(
                {
                    "rank": rank,
                    "chunk_id": chunk_id,
                    "doc_id": row.get("doc_id") or chunk.get("doc_id"),
                    "score": row.get("score"),
                    "bm25_rank": row.get("bm25_rank"),
                    "title": chunk.get("title"),
                }
            )
        return {
            "request_id": request_id,
            "retriever_variant": self.config.variant,
            "config_version": self.config.config_version,
            "top_k": self.config.top_k,
            "candidate_k": self.config.candidate_k if self.config.variant == RETRIEVER_ROUTED_INTENT_RERANK else None,
            "latency_ms": latency_ms,
            "query_sha256": query_hash(query),
            "retrieved_chunk_ids": [row["chunk_id"] for row in ranked_chunks],
            "retrieved_doc_ids": [row["doc_id"] for row in ranked_chunks],
            "ranked_chunks": ranked_chunks,
            "filters": filters,
            "error": None,
            "fallback": None,
        }


def retrieve(query: str, *, request_id: str | None = None, config: RuntimeRetrieverConfig | None = None) -> dict[str, Any]:
    return RuntimeRetriever(config).retrieve(query, request_id=request_id)
