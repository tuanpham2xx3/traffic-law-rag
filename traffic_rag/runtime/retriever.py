"""Production-safe runtime retriever adapter."""

from __future__ import annotations

import hashlib
import json
import os
import time
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from traffic_corpus.chunking.bm25 import build_bm25_index, search, strip_vietnamese_accents
from traffic_corpus.chunking.schema import doc_role_for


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


DOC_HINTS = [
    ("ND-168-2024", ["nghi dinh 168", "nd 168", "nd-168", "168/2024/nd", "168/2024"]),
    ("ND-165-2024", ["nghi dinh 165", "nd 165", "nd-165", "165/2024/nd", "165/2024"]),
    ("TT-79-2024-BCA", ["thong tu 79", "tt 79", "tt-79", "79/2024/tt", "79/2024"]),
    ("TT-65-2024-BCA", ["thong tu 65", "tt 65", "tt-65", "65/2024/tt", "65/2024"]),
    ("TT-47-2024-BGTVT", ["thong tu 47", "tt 47", "tt-47", "47/2024/tt", "47/2024"]),
    ("LAW-TTATGTDB-2024", ["luat trat tu an toan giao thong duong bo", "luat ttatgtdb", "ttatgtdb", "36/2024/qh"]),
    ("LAW-DUONGBO-2024", ["luat duong bo", "duong bo 2024", "35/2024/qh"]),
]

TOPIC_HINTS = [
    ("license_points_recovery", ["phuc hoi diem", "tru het diem", "kiem tra kien thuc", "gplx bi tru het diem"]),
    ("vehicle_registration_plates", ["dang ky xe", "bien so", "thu hoi chung nhan dang ky", "chung nhan dang ky xe"]),
    ("inspection_procedures", ["kiem dinh", "dang kiem", "khi thai", "co so dang kiem"]),
    ("road_infrastructure", ["ha tang duong bo", "cong trinh duong bo", "bao tri", "duong bo bao gom"]),
    ("penalty_points", ["muc phat", "phat tien", "nong do con", "qua toc do", "khong chap hanh", "tuoc", "tru diem"]),
    ("rules_of_road", ["dung xe", "do xe", "ham duong bo", "xe uu tien", "quy tac giao thong"]),
    ("procedures", ["thu tuc", "bao tri ket cau", "kiem tra bao duong", "sua chua dinh ky"]),
]

EXPANSIONS = [
    ("gplx", "giay phep lai xe"),
    ("phuc hoi diem", "kiem tra kien thuc phap luat phuc hoi diem giay phep lai xe"),
    ("tru het diem", "bi tru het diem giay phep lai xe khong duoc dieu khien phuong tien"),
    ("dang ky xe", "cap chung nhan dang ky xe bien so xe chu xe"),
    ("bien so", "bien so xe dinh danh"),
    ("thu hoi", "thu hoi chung nhan dang ky xe bien so xe"),
    ("muc phat", "phat tien xu phat vi pham hanh chinh"),
    ("hieu luc", "co hieu luc thi hanh ngay thang nam"),
    ("bai bo", "bai bo thay the het hieu luc"),
    ("thay the", "thay the bai bo hieu luc"),
]


@dataclass(frozen=True)
class RuntimeRetrieverConfig:
    variant: str = DEFAULT_RETRIEVER_VARIANT
    chunks_path: Path = Path("data/laws/chunks/corpus_v1_chunks.jsonl")
    top_k: int = 10
    candidate_k: int = 50
    config_version: str = CONFIG_VERSION


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    rows = []
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                row = json.loads(line)
                row.setdefault("doc_role", doc_role_for(row["doc_id"]))
                rows.append(row)
    return rows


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


def normalize(text: str) -> str:
    return strip_vietnamese_accents(text)


def infer_doc_id(query: str) -> str | None:
    folded = normalize(query)
    for doc_id, aliases in DOC_HINTS:
        if any(alias in folded for alias in aliases):
            return doc_id
    return None


def infer_topic(query: str) -> str | None:
    folded = normalize(query)
    for topic, aliases in TOPIC_HINTS:
        if any(alias in folded for alias in aliases):
            return topic
    return None


def expand_query(query: str) -> str:
    folded = normalize(query)
    extras = [extra for hint, extra in EXPANSIONS if hint in folded]
    return query if not extras else f"{query} {' '.join(extras)}"


def looks_multihop(query: str) -> bool:
    folded = normalize(query)
    return any(token in folded for token in (" va ", " so sanh ", "dong thoi", "khac gi"))


def _search_safe_router(index: dict[str, Any], query: str, *, top_k: int) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    if looks_multihop(query):
        return search(index, expand_query(query), top_k=top_k), {"router": "multihop_no_filter_expanded"}
    doc_id = infer_doc_id(query)
    topic = infer_topic(query)
    filters: dict[str, Any] = {"router": "singlehop_filter", "doc_id": doc_id, "topic": topic}
    results = search(index, query, top_k=top_k, doc_id=doc_id, topic=topic)
    if not results and (doc_id or topic):
        filters["fallback"] = "full_corpus_empty_filter_result"
        results = search(index, query, top_k=top_k)
    return results, filters


def _routed_intent(query: str) -> bool:
    folded = normalize(query)
    if any(hint in folded for hint in ("hieu luc", "chuyen tiep", "bai bo", "thay the", "het han")):
        return False
    return bool(
        infer_doc_id(query)
        or any(hint in folded for hint in ("dinh nghia", "duoc dinh nghia", "bao gom nhung gi", "thu tuc", "chung nhan dang ky"))
    )


def run_variant(
    *,
    variant: str,
    query: str,
    index: dict[str, Any],
    top_k: int,
    candidate_k: int,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    if variant == RETRIEVER_BM25_BASELINE:
        return search(index, query, top_k=top_k), {"doc_id": None, "topic": None}
    if variant == RETRIEVER_BM25_SAFE_ROUTER:
        return _search_safe_router(index, query, top_k=top_k)
    if variant == RETRIEVER_ROUTED_INTENT_RERANK:
        if not _routed_intent(query):
            rows, filters = _search_safe_router(index, query, top_k=top_k)
            filters["runtime_rerank"] = {"variant": variant, "routed": False, "candidate_k": candidate_k}
            return rows, filters
        candidates, filters = _search_safe_router(index, query, top_k=candidate_k)
        query_terms = set(normalize(query).split())
        rescored = []
        for rank, row in enumerate(candidates, start=1):
            haystack = " ".join(str(row.get(field) or "") for field in ("chunk_id", "doc_id", "title"))
            overlap = len(query_terms & set(normalize(haystack).split()))
            rescored.append({**row, "score": float(row.get("score") or 0.0) + overlap + (1.0 / max(rank, 1)), "bm25_rank": rank})
        rescored.sort(key=lambda row: (-float(row["score"]), int(row["bm25_rank"]), str(row["chunk_id"])))
        filters["runtime_rerank"] = {"variant": variant, "routed": True, "candidate_k": candidate_k}
        return rescored[:top_k], filters
    raise ValueError(f"unsupported retriever variant: {variant!r}")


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
