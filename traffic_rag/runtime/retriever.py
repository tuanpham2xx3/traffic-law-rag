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

from traffic_corpus.chunking.bm25 import (
    build_bm25_index,
    location_candidate_indexes,
    parse_legal_location,
    search,
    strip_vietnamese_accents,
)
from traffic_corpus.chunking.schema import doc_role_for


RETRIEVER_BM25_SAFE_ROUTER = "bm25_safe_router"
RETRIEVER_ROUTED_INTENT_RERANK = "routed_intent_rerank"
RETRIEVER_BM25_BASELINE = "bm25_baseline"
RETRIEVER_BM25_VALIDITY_CANDIDATE = "bm25_validity_candidate"
RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE = "bm25_validity_location_locked_candidate"
DEFAULT_RETRIEVER_VARIANT = RETRIEVER_BM25_SAFE_ROUTER
ROLLBACK_RETRIEVER_VARIANT = RETRIEVER_BM25_SAFE_ROUTER
ALLOWED_RETRIEVER_VARIANTS = {
    RETRIEVER_BM25_SAFE_ROUTER,
    RETRIEVER_ROUTED_INTENT_RERANK,
    RETRIEVER_BM25_BASELINE,
    RETRIEVER_BM25_VALIDITY_CANDIDATE,
    RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
}
CONFIG_VERSION = "r2-runtime-adapter-v2"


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
    ("penalty_points", ["muc phat", "phat tien", "xu phat", "nong do con", "qua toc do", "khong chap hanh", "tuoc", "tru diem"]),
    ("rules_of_road", ["dung xe", "do xe", "ham duong bo", "xe uu tien", "quy tac giao thong"]),
    ("procedures", ["thu tuc", "bao tri ket cau", "kiem tra bao duong", "sua chua dinh ky"]),
]

TRAFFIC_LIGHT_TARGET_CHUNKS = {
    "car": "ND-168-2024::dieu_6::khoan_9::diem_b::0112",
    "motorcycle": "ND-168-2024::dieu_7::khoan_7::diem_c::0164",
    "specialized": "ND-168-2024::dieu_8::khoan_7::diem_c::0218",
    "bicycle": "ND-168-2024::dieu_9::khoan_2::diem_dd::0248",
}
TRAFFIC_LIGHT_CANONICAL_PHRASE = (
    "khong chap hanh hieu lenh cua den tin hieu giao thong "
    "ND-168-2024 phat tien tru diem giay phep lai xe"
)
TRAFFIC_LIGHT_SIGNAL_TERMS = (
    "den do",
    "den tin hieu",
    "tin hieu giao thong",
    "khong chap hanh hieu lenh cua den",
)
TRAFFIC_LIGHT_NEGATIVE_TERMS = (
    "vuot xe",
    "cam vuot",
    "vuot phia truoc",
    "vuot qua so nguoi",
)

EXPANSIONS = [
    ("gplx", "giay phep lai xe"),
    ("phuc hoi diem", "kiem tra kien thuc phap luat phuc hoi diem giay phep lai xe"),
    ("tru het diem", "bi tru het diem giay phep lai xe khong duoc dieu khien phuong tien"),
    ("dang ky xe", "cap chung nhan dang ky xe bien so xe chu xe"),
    ("bien so", "bien so xe dinh danh"),
    ("thu hoi", "thu hoi chung nhan dang ky xe bien so xe"),
    ("muc phat", "phat tien xu phat vi pham hanh chinh"),
    ("mu bao hiem", "khong doi mu bao hiem doi mu bao hiem khong cai quai xe mo to xe gan may phat tien ND-168-2024 dieu 7 khoan 2 diem h"),
    ("doi mu bao hiem", "khong doi mu bao hiem doi mu bao hiem khong cai quai xe mo to xe gan may phat tien ND-168-2024 dieu 7 khoan 2 diem h"),
    ("hieu luc", "co hieu luc thi hanh ngay thang nam"),
    ("bai bo", "bai bo thay the het hieu luc"),
    ("thay the", "thay the bai bo hieu luc"),
]

VALIDITY_FALLBACK_DOC_IDS = (
    "LAW-TTATGTDB-2024",
    "LAW-DUONGBO-2024",
    "TT-79-2024-BCA",
)


@dataclass(frozen=True)
class RuntimeRetrieverConfig:
    variant: str = DEFAULT_RETRIEVER_VARIANT
    chunks_path: Path = Path("data/laws/chunks/corpus_v1_chunks.jsonl")
    top_k: int = 10
    candidate_k: int = 50
    bm25_text_mode: str = "enriched_text_lite"
    query_date: str | None = None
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
    return RuntimeRetrieverConfig(
        variant=variant,
        bm25_text_mode=values.get("RETRIEVER_BM25_TEXT_MODE", "enriched_text_lite"),
        query_date=values.get("RETRIEVER_QUERY_DATE") or None,
    )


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
    if infer_traffic_light_intent(query):
        return "penalty_points"
    for topic, aliases in TOPIC_HINTS:
        if any(alias in folded for alias in aliases):
            return topic
    return None


def infer_traffic_light_intent(query: str) -> bool:
    folded = normalize(query)
    return any(term in folded for term in TRAFFIC_LIGHT_SIGNAL_TERMS)


def infer_vehicle_type(query: str) -> str | None:
    folded = normalize(query)
    if any(term in folded for term in ("xe may chuyen dung", "may chuyen dung")):
        return "specialized"
    if any(term in folded for term in ("xe dap", "tho so")):
        return "bicycle"
    if any(term in folded for term in ("xe may", "mo to", "moto", "gan may")):
        return "motorcycle"
    if any(term in folded for term in ("o to", "oto", "xe con", "xe tai", "xe khach")):
        return "car"
    return None


def expand_query(query: str) -> str:
    folded = normalize(query)
    extras = [extra for hint, extra in EXPANSIONS if hint in folded]
    if infer_traffic_light_intent(query):
        extras.append(TRAFFIC_LIGHT_CANONICAL_PHRASE)
        vehicle_type = infer_vehicle_type(query)
        target = TRAFFIC_LIGHT_TARGET_CHUNKS.get(vehicle_type or "")
        if target:
            extras.append(target.replace("::", " "))
    return query if not extras else f"{query} {' '.join(extras)}"


def looks_multihop(query: str) -> bool:
    folded = normalize(query)
    return any(token in folded for token in (" va ", " so sanh ", "dong thoi", "khac gi"))


def _search_safe_router(index: dict[str, Any], query: str, *, top_k: int) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    expanded_query = expand_query(query)
    if looks_multihop(query):
        return search(index, expanded_query, top_k=top_k), {"router": "multihop_no_filter_expanded"}
    doc_id = infer_doc_id(query)
    topic = infer_topic(query)
    traffic_light = infer_traffic_light_intent(query)
    if traffic_light and doc_id is None:
        doc_id = "ND-168-2024"
    filters: dict[str, Any] = {"router": "singlehop_filter", "doc_id": doc_id, "topic": topic}
    if traffic_light:
        filters["intent"] = "traffic_light_violation"
        filters["vehicle_type"] = infer_vehicle_type(query)
    if expanded_query != query:
        filters["query_expanded"] = True
    search_top_k = max(top_k, 50) if traffic_light else top_k
    results = search(index, expanded_query, top_k=search_top_k, doc_id=doc_id, topic=topic)
    if not results and (doc_id or topic):
        filters["fallback"] = "full_corpus_empty_filter_result"
        results = search(index, expanded_query, top_k=search_top_k)
    if traffic_light:
        results = _rerank_traffic_light_results(query, results)[:top_k]
    return results, filters


def _location_lock_filter_kwargs(parsed: dict[str, Any]) -> dict[str, str]:
    location = parsed.get("parsed_location") or {}
    level = int(parsed.get("level") or 0)
    filters: dict[str, str] = {}
    if level >= 1 and location.get("doc_id"):
        filters["doc_id"] = str(location["doc_id"])
    if level >= 2 and location.get("article"):
        filters["article"] = str(location["article"])
    if level >= 3 and location.get("clause"):
        filters["clause"] = str(location["clause"])
    if level >= 4 and location.get("point"):
        filters["point"] = str(location["point"])
    return filters


def _location_candidate_doc_indexes(index: dict[str, Any], filters: dict[str, str]) -> list[int]:
    return location_candidate_indexes(
        index,
        doc_id=filters.get("doc_id"),
        article=filters.get("article"),
        clause=filters.get("clause"),
        point=filters.get("point"),
    )


def _location_candidate_count(index: dict[str, Any], filters: dict[str, str]) -> int:
    return len(_location_candidate_doc_indexes(index, filters))


def _short_circuit_location_rows(index: dict[str, Any], doc_indexes: list[int], *, top_k: int) -> list[dict[str, Any]]:
    documents = index.get("documents", [])
    rows: list[dict[str, Any]] = []
    for rank, doc_index in enumerate(doc_indexes[:top_k], start=1):
        if doc_index >= len(documents):
            continue
        doc = documents[doc_index]
        rows.append(
            {
                "score": 1_000_000.0 - rank,
                "base_score": 0.0,
                "rerank_boost": 0.0,
                "score_source": "location_index_short_circuit",
                **doc,
            }
        )
    return rows


def _validity_focus_score(row: dict[str, Any]) -> float:
    heading = normalize(str(row.get("heading_text") or ""))
    score = 0.0
    if "hieu luc thi hanh" in heading or "dieu khoan thi hanh" in heading:
        score += 100.0
    if row.get("effective_date"):
        score += 20.0
    if row.get("effective_date_verified"):
        score += 10.0
    if row.get("status_hint"):
        score += 5.0
    return score


def _search_doc_only_validity_focus(
    index: dict[str, Any],
    query: str,
    *,
    doc_id: str,
    top_k: int,
    query_date: str | None,
) -> list[dict[str, Any]]:
    candidates = search(
        index,
        query,
        top_k=max(top_k, 100),
        doc_id=doc_id,
        query_strategy="normalized_rerank",
        query_date=query_date,
        include_zero_score=True,
    )
    rescored = []
    for rank, row in enumerate(candidates, start=1):
        focus = _validity_focus_score(row)
        rescored.append(
            {
                **row,
                "score": focus + float(row.get("score") or 0.0) * 0.01,
                "validity_focus_score": focus,
                "bm25_rank": row.get("bm25_rank") or rank,
            }
        )
    rescored.sort(key=lambda row: (-float(row["score"]), int(row["bm25_rank"]), str(row["chunk_id"])))
    return rescored[:top_k]


def _validity_unresolved_doc_ids(query: str) -> list[str]:
    folded = normalize(query)
    doc_ids: list[str] = []
    if any(term in folded for term in ("gplx", "giay phep lai xe", "sat hach", "luat moi", "luat trat tu")):
        doc_ids.append("LAW-TTATGTDB-2024")
    if any(term in folded for term in ("duong bo", "duong dang khai thac", "thi cong", "cong trinh duong", "bao hanh")):
        doc_ids.append("LAW-DUONGBO-2024")
    if any(term in folded for term in ("dang ky", "bien so", "chung nhan dang ky")):
        doc_ids.extend(["TT-79-2024-BCA", "LAW-TTATGTDB-2024"])
    for doc_id in VALIDITY_FALLBACK_DOC_IDS:
        if doc_id not in doc_ids:
            doc_ids.append(doc_id)
    return doc_ids


def _transition_detail_query(query: str) -> bool:
    folded = normalize(query)
    return any(
        term in folded
        for term in (
            "doi cap lai",
            "cap lai",
            "chua doi",
            "duoc tiep tuc",
            "duoc dung",
            "duoc lai",
            "hang nao",
            "loai xe",
            "xe nao",
        )
    )


def _search_unresolved_validity_focus(
    index: dict[str, Any],
    query: str,
    *,
    top_k: int,
    query_date: str | None,
) -> list[dict[str, Any]]:
    merged: list[dict[str, Any]] = []
    for doc_id in _validity_unresolved_doc_ids(query):
        if _transition_detail_query(query):
            merged.extend(
                search(
                    index,
                    query,
                    top_k=top_k,
                    doc_id=doc_id,
                    query_strategy="normalized_rerank",
                    query_date=query_date,
                )
            )
        else:
            merged.extend(_search_doc_only_validity_focus(index, query, doc_id=doc_id, top_k=top_k, query_date=query_date))
    deduped: dict[str, dict[str, Any]] = {}
    for row in merged:
        chunk_id = str(row.get("chunk_id") or "")
        if not chunk_id:
            continue
        previous = deduped.get(chunk_id)
        if previous is None or float(row.get("score") or 0.0) > float(previous.get("score") or 0.0):
            deduped[chunk_id] = row
    rows = list(deduped.values())
    rows.sort(key=lambda row: (-float(row.get("score") or 0.0), int(row.get("bm25_rank") or 999999), str(row.get("chunk_id"))))
    return rows[:top_k]


def _search_validity_location_locked(
    index: dict[str, Any],
    query: str,
    *,
    top_k: int,
    query_date: str | None,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    parsed = parse_legal_location(query)
    location_lock = {
        "applied": False,
        "detected": bool(parsed.get("detected")),
        "ambiguous": bool(parsed.get("ambiguous")),
        "validity_query": bool(parsed.get("validity_query")),
        "confidence": parsed.get("confidence"),
        "level": int(parsed.get("level") or 0),
        "parsed_location": parsed.get("parsed_location") or {},
        "candidate_count": 0,
        "candidate_count_total": 0,
        "candidate_count_ranked": 0,
        "short_circuit": False,
        "score_source": None,
        "reason": parsed.get("reason"),
        "fallback_reason": None,
    }
    filters: dict[str, Any] = {
        "router": "bm25_validity_location_locked_candidate",
        "query_strategy": "normalized_rerank",
        "query_date": query_date,
        "location_lock": location_lock,
    }
    if parsed.get("ambiguous"):
        location_lock["fallback_reason"] = str(parsed.get("reason") or "ambiguous_citation")
        if parsed.get("validity_query"):
            rows = _search_unresolved_validity_focus(index, query, top_k=top_k, query_date=query_date)
            filters["fallback"] = "validity_intent_unresolved_location"
        else:
            rows, safe_filters = _search_safe_router(index, query, top_k=top_k)
            filters["fallback"] = "bm25_safe_router_for_unresolved_location"
            filters["fallback_filters"] = safe_filters
        return rows, filters
    hard_lock_allowed = bool(parsed.get("lockable")) and not (parsed.get("validity_query") and int(parsed.get("level") or 0) < 4)
    if hard_lock_allowed:
        lock_filters = _location_lock_filter_kwargs(parsed)
        candidate_count = _location_candidate_count(index, lock_filters)
        location_lock["candidate_count"] = candidate_count
        location_lock["candidate_count_total"] = candidate_count
        if candidate_count:
            candidate_doc_indexes = _location_candidate_doc_indexes(index, lock_filters)
            short_circuit_allowed = bool(
                candidate_doc_indexes
                and (
                    candidate_count == 1
                    or (location_lock["level"] == 4 and not location_lock["validity_query"])
                )
            )
            if short_circuit_allowed:
                rows = _short_circuit_location_rows(index, candidate_doc_indexes, top_k=top_k)
                if rows:
                    location_lock["applied"] = True
                    location_lock["candidate_count_ranked"] = len(rows)
                    location_lock["short_circuit"] = True
                    location_lock["score_source"] = "location_index_short_circuit"
                    filters["location_filter"] = lock_filters
                    return rows, filters
            rows = search(
                index,
                query,
                top_k=top_k,
                query_strategy="normalized_rerank",
                query_date=query_date,
                include_zero_score=location_lock["level"] >= 2,
                **lock_filters,
            )
            if rows:
                location_lock["applied"] = True
                location_lock["candidate_count_ranked"] = len(rows)
                location_lock["score_source"] = "bm25_locked_normalized_rerank"
                filters["location_filter"] = lock_filters
                return rows, filters
        location_lock["fallback_reason"] = "no_matching_location"
        if location_lock["level"] >= 2:
            rows, safe_filters = _search_safe_router(index, query, top_k=top_k)
            filters["fallback"] = "bm25_safe_router_for_unresolved_location"
            filters["fallback_filters"] = safe_filters
            return rows, filters
    elif parsed.get("detected"):
        location_lock["fallback_reason"] = (
            "validity_query_uses_unlocked_rerank"
            if parsed.get("validity_query") and int(parsed.get("level") or 0) < 4
            else str(parsed.get("reason") or "not_lockable")
        )
        if int(parsed.get("level") or 0) == 0 and parsed.get("validity_query"):
            rows = _search_unresolved_validity_focus(index, query, top_k=top_k, query_date=query_date)
            filters["fallback"] = "validity_intent_unresolved_location"
            return rows, filters
        if int(parsed.get("level") or 0) == 1:
            doc_id = (parsed.get("parsed_location") or {}).get("doc_id")
            if parsed.get("validity_query") and doc_id:
                rows = _search_doc_only_validity_focus(index, query, doc_id=str(doc_id), top_k=top_k, query_date=query_date)
                filters["fallback"] = "doc_only_validity_focus"
                return rows, filters
            rows, safe_filters = _search_safe_router(index, query, top_k=top_k)
            filters["fallback"] = "bm25_safe_router_for_doc_only_location"
            filters["fallback_filters"] = safe_filters
            return rows, filters
        if int(parsed.get("level") or 0) >= 2 and parsed.get("validity_query"):
            doc_id = (parsed.get("parsed_location") or {}).get("doc_id")
            if doc_id:
                rows = _search_doc_only_validity_focus(index, query, doc_id=str(doc_id), top_k=top_k, query_date=query_date)
                filters["fallback"] = "doc_validity_focus_for_unresolved_location"
                return rows, filters
    rows = search(index, query, top_k=top_k, query_strategy="normalized_rerank", query_date=query_date)
    if not rows:
        location_lock["fallback_reason"] = "unlocked_normalized_rerank_empty"
    location_lock["candidate_count_ranked"] = len(rows)
    return rows, filters


def _traffic_light_score(query: str, row: dict[str, Any]) -> float:
    haystack = " ".join(
        str(row.get(field) or "")
        for field in ("chunk_id", "doc_id", "title", "text", "content", "excerpt", "enriched_text")
    )
    folded = normalize(haystack)
    score = 0.0
    if any(term in folded for term in ("den tin hieu", "tin hieu giao thong", "den do")):
        score += 25.0
    if "khong chap hanh hieu lenh" in folded:
        score += 15.0
    if str(row.get("doc_id") or "") == "ND-168-2024":
        score += 5.0
    vehicle_type = infer_vehicle_type(query)
    if vehicle_type and str(row.get("chunk_id") or "") == TRAFFIC_LIGHT_TARGET_CHUNKS.get(vehicle_type):
        score += 50.0
    if any(term in folded for term in TRAFFIC_LIGHT_NEGATIVE_TERMS) and not any(term in folded for term in TRAFFIC_LIGHT_SIGNAL_TERMS):
        score -= 20.0
    return score


def _rerank_traffic_light_results(query: str, rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rescored = []
    for rank, row in enumerate(rows, start=1):
        base_score = float(row.get("score") or 0.0)
        rescored.append(
            {
                **row,
                "score": base_score + _traffic_light_score(query, row),
                "bm25_rank": row.get("bm25_rank") or rank,
            }
        )
    rescored.sort(key=lambda row: (-float(row["score"]), int(row["bm25_rank"]), str(row["chunk_id"])))
    return rescored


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
    query_date: str | None = None,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    if variant == RETRIEVER_BM25_BASELINE:
        return search(index, query, top_k=top_k), {"doc_id": None, "topic": None}
    if variant == RETRIEVER_BM25_VALIDITY_CANDIDATE:
        return search(index, query, top_k=top_k, query_strategy="normalized_rerank", query_date=query_date), {
            "router": "bm25_validity_candidate",
            "query_strategy": "normalized_rerank",
            "query_date": query_date,
        }
    if variant == RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE:
        return _search_validity_location_locked(index, query, top_k=top_k, query_date=query_date)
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
            self._index = build_bm25_index(self.chunks, text_mode=self.config.bm25_text_mode)
        return self._index

    def retrieve(self, query: str, *, request_id: str | None = None, query_date: str | None = None) -> dict[str, Any]:
        request_id = request_id or str(uuid.uuid4())
        started = time.perf_counter()
        cold_start = self._index is None
        index_started = time.perf_counter()
        index = self.index
        index_latency_ms = (time.perf_counter() - index_started) * 1000
        search_started = time.perf_counter()
        rows, filters = run_variant(
            variant=self.config.variant,
            query=query,
            index=index,
            top_k=self.config.top_k,
            candidate_k=self.config.candidate_k,
            query_date=query_date or self.config.query_date,
        )
        search_latency_ms = (time.perf_counter() - search_started) * 1000
        ranking_started = time.perf_counter()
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
        ranking_latency_ms = (time.perf_counter() - ranking_started) * 1000
        latency_ms = (time.perf_counter() - started) * 1000
        return {
            "request_id": request_id,
            "retriever_variant": self.config.variant,
            "config_version": self.config.config_version,
            "top_k": self.config.top_k,
            "candidate_k": self.config.candidate_k if self.config.variant == RETRIEVER_ROUTED_INTENT_RERANK else None,
            "bm25_text_mode": self.config.bm25_text_mode,
            "latency_ms": latency_ms,
            "cold_start": cold_start,
            "stage_timings_ms": {
                "index_load": index_latency_ms,
                "search": search_latency_ms,
                "ranked_chunks": ranking_latency_ms,
                "total": latency_ms,
            },
            "query_sha256": query_hash(query),
            "retrieved_chunk_ids": [row["chunk_id"] for row in ranked_chunks],
            "retrieved_doc_ids": [row["doc_id"] for row in ranked_chunks],
            "ranked_chunks": ranked_chunks,
            "filters": filters,
            "error": None,
            "fallback": None,
        }


def retrieve(query: str, *, request_id: str | None = None, query_date: str | None = None, config: RuntimeRetrieverConfig | None = None) -> dict[str, Any]:
    return RuntimeRetriever(config).retrieve(query, request_id=request_id, query_date=query_date)
