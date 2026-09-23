"""Runtime live-canary assignment and sanitized evidence capture."""

from __future__ import annotations

import hashlib
import json
import math
import re
import unicodedata
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping

from traffic_rag.runtime.retriever import (
    RETRIEVER_BM25_LOCATION_LOCKED_STRUCTURAL,
    RETRIEVER_BM25_SAFE_ROUTER,
    RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
)


APPROVED_LIVE_CANARY_CANDIDATES = {
    RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
    RETRIEVER_BM25_LOCATION_LOCKED_STRUCTURAL,
}


PHASE19_LIVE_SCHEMA_VERSION = "phase19-live-canary-observation-v1"
PHASE19_LIVE_CAPTURE_SOURCE = "live_canary_router"
PHASE19_ROUTER_EVIDENCE_SOURCE = "live_canary_router_access_log"
CANARY_SCOPE = ("exact_citation", "validity", "legal_citation")
TRAFFIC_BUCKETS = 10_000
MAX_DEFAULT_TRAFFIC_PERCENT = 5.0
RUNTIME_CANARY_CONFIG_VERSION = "phase16-bm25-location-lock-canary-v1"
DEFAULT_OBSERVATION_WINDOW_ID = "phase21-live-canary"
BUCKET_ASSIGNMENT_REASONS = {"canary_bucket_candidate", "canary_bucket_control"}
VALIDITY_HINTS = (
    "hieu luc",
    "het hieu luc",
    "con hieu luc",
    "ngay ap dung",
    "thay the",
    "bai bo",
    "chuyen tiep",
)
LEGAL_HINTS = (
    "nghi dinh",
    "thong tu",
    "luat",
    "dieu",
    "khoan",
    "diem",
    "nd ",
    "tt ",
)
EXACT_CITATION_RE = re.compile(
    r"\b(?:diem\s+[a-z]\s+)?(?:khoan\s+\d+[a-z]?\s+)?dieu\s+\d+[a-z]?\b"
)
ANSWER_HYGIENE_FORBIDDEN_HINTS = (
    "system prompt",
    "developer prompt",
    "hidden prompt",
    "api key",
    "chunk",
    "indexed",
    "bm25",
    "vector",
    "rerank",
    "retrieved context",
)


def sha256_text(value: str) -> str:
    return hashlib.sha256(str(value).encode("utf-8")).hexdigest()


def _normalize(value: str) -> str:
    decomposed = unicodedata.normalize("NFD", str(value or "").casefold())
    stripped = "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")
    return " ".join(stripped.replace("đ", "d").split())


def fingerprint_payload(payload: Mapping[str, Any]) -> str:
    canonical = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return sha256_text(canonical)


@dataclass(frozen=True)
class LocationLockedLiveCanaryConfig:
    environment: str = "local"
    candidate_retriever: str = RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE
    control_retriever: str = RETRIEVER_BM25_SAFE_ROUTER
    rollback_retriever: str = RETRIEVER_BM25_SAFE_ROUTER
    canary_enabled: bool = True
    kill_switch: bool = False
    max_traffic_percent: float = MAX_DEFAULT_TRAFFIC_PERCENT
    scope: tuple[str, ...] = CANARY_SCOPE
    observation_minutes: int = 30
    minimum_eligible_requests: int = 100
    config_version: str = RUNTIME_CANARY_CONFIG_VERSION

    def __post_init__(self) -> None:
        if self.candidate_retriever not in APPROVED_LIVE_CANARY_CANDIDATES:
            raise ValueError("candidate_retriever must be an approved location-locked BM25 candidate")
        if self.control_retriever != RETRIEVER_BM25_SAFE_ROUTER:
            raise ValueError("control_retriever must be bm25_safe_router")
        if self.rollback_retriever != RETRIEVER_BM25_SAFE_ROUTER:
            raise ValueError("rollback_retriever must be bm25_safe_router")
        if self.scope != CANARY_SCOPE:
            raise ValueError("scope must remain exact_citation, validity, legal_citation")
        if (
            isinstance(self.max_traffic_percent, bool)
            or not isinstance(self.max_traffic_percent, (int, float))
            or not math.isfinite(float(self.max_traffic_percent))
            or not 0.0 < float(self.max_traffic_percent) <= MAX_DEFAULT_TRAFFIC_PERCENT
        ):
            raise ValueError("max_traffic_percent must be > 0 and <= 5")

    @property
    def fingerprint(self) -> str:
        return fingerprint_payload(self.to_dict(include_fingerprint=False))

    def to_dict(self, *, include_fingerprint: bool = True) -> dict[str, Any]:
        payload = asdict(self)
        payload["scope"] = list(self.scope)
        if include_fingerprint:
            payload["fingerprint"] = self.fingerprint
        return payload


@dataclass(frozen=True)
class LiveCanaryAssignment:
    served_retriever: str
    served_variant: str
    candidate_percentage: float
    bucket: int
    reason: str
    subject_sha256: str
    config_fingerprint: str
    query_type: str
    eligible: bool = True

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def canary_config_from_production(config: Any) -> LocationLockedLiveCanaryConfig:
    return LocationLockedLiveCanaryConfig(
        environment=str(getattr(config, "live_canary_environment", "local") or "local"),
        candidate_retriever=str(
            getattr(
                config,
                "live_canary_candidate_retriever",
                RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
            )
        ),
        control_retriever=str(getattr(config, "live_canary_control_retriever", RETRIEVER_BM25_SAFE_ROUTER)),
        rollback_retriever=str(getattr(config, "live_canary_rollback_retriever", RETRIEVER_BM25_SAFE_ROUTER)),
        canary_enabled=bool(getattr(config, "live_canary_enabled", False))
        and not bool(getattr(config, "live_canary_candidate_disabled", False)),
        kill_switch=bool(getattr(config, "live_canary_kill_switch", False)),
        max_traffic_percent=float(getattr(config, "live_canary_percent", MAX_DEFAULT_TRAFFIC_PERCENT) or MAX_DEFAULT_TRAFFIC_PERCENT),
    )


def classify_canary_query(query: str) -> str | None:
    normalized = _normalize(query)
    if not normalized:
        return None
    if any(hint in normalized for hint in VALIDITY_HINTS):
        return "validity_lookup"
    if EXACT_CITATION_RE.search(normalized):
        return "exact_citation_lookup"
    if any(hint in normalized for hint in LEGAL_HINTS):
        return "legal_citation_lookup"
    return None


def assign_canary_subject(
    subject_id: str,
    *,
    config: LocationLockedLiveCanaryConfig,
    query_type: str,
    candidate_percentage: float | None = None,
) -> LiveCanaryAssignment:
    if not isinstance(subject_id, str) or not subject_id.strip() or len(subject_id) > 1024:
        raise ValueError("subject_id must be a non-empty string of at most 1024 characters")
    percentage = float(config.max_traffic_percent if candidate_percentage is None else candidate_percentage)
    if not math.isfinite(percentage) or percentage < 0.0 or percentage > float(config.max_traffic_percent):
        raise ValueError("candidate_percentage must be between 0 and max_traffic_percent")
    subject_sha256 = sha256_text(subject_id)
    assignment_key = f"{config.config_version}\0{config.fingerprint}\0{subject_sha256}".encode("utf-8")
    bucket = int.from_bytes(hashlib.sha256(assignment_key).digest()[:8], "big") % TRAFFIC_BUCKETS
    threshold = round(percentage * TRAFFIC_BUCKETS / 100.0)
    if config.kill_switch:
        served_retriever = config.rollback_retriever
        served_variant = "control"
        reason = "kill_switch"
    elif not config.canary_enabled:
        served_retriever = config.control_retriever
        served_variant = "control"
        reason = "candidate_disabled"
    elif bucket < threshold:
        served_retriever = config.candidate_retriever
        served_variant = "candidate"
        reason = "canary_bucket_candidate"
    else:
        served_retriever = config.control_retriever
        served_variant = "control"
        reason = "canary_bucket_control"
    return LiveCanaryAssignment(
        served_retriever=served_retriever,
        served_variant=served_variant,
        candidate_percentage=percentage,
        bucket=bucket,
        reason=reason,
        subject_sha256=subject_sha256,
        config_fingerprint=config.fingerprint,
        query_type=query_type,
    )


def assign_live_canary_request(
    *,
    query: str,
    request_id: str,
    config: LocationLockedLiveCanaryConfig,
) -> LiveCanaryAssignment | None:
    query_type = classify_canary_query(query)
    if query_type is None:
        return None
    if not config.canary_enabled and not config.kill_switch:
        return None
    return assign_canary_subject(request_id, config=config, query_type=query_type)


def _append_jsonl(path: Path, row: Mapping[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")


def _timestamp() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _safe_float(value: Any, *, default: float = 0.0) -> float:
    if isinstance(value, bool):
        return default
    try:
        result = float(value)
    except (TypeError, ValueError):
        return default
    return result if math.isfinite(result) else default


def _chunk_hashes(result: Mapping[str, Any]) -> tuple[str | None, list[str]]:
    meta = result.get("meta") if isinstance(result.get("meta"), Mapping) else {}
    diagnostics = meta.get("safe_retrieval_diagnostics") if isinstance(meta.get("safe_retrieval_diagnostics"), Mapping) else {}
    chunk_ids = diagnostics.get("retrieved_chunk_ids") or meta.get("retrieved_chunk_ids") or result.get("citations") or []
    hashes = [sha256_text(str(chunk_id)) for chunk_id in list(chunk_ids)[:10] if str(chunk_id)]
    return (hashes[0] if hashes else None, hashes)


def _safe_location_lock(result: Mapping[str, Any]) -> dict[str, Any] | None:
    meta = result.get("meta") if isinstance(result.get("meta"), Mapping) else {}
    diagnostics = meta.get("safe_retrieval_diagnostics") if isinstance(meta.get("safe_retrieval_diagnostics"), Mapping) else {}
    filters = diagnostics.get("filters") if isinstance(diagnostics.get("filters"), Mapping) else {}
    lock = filters.get("location_lock") if isinstance(filters.get("location_lock"), Mapping) else None
    if lock is None:
        return None
    parsed = lock.get("parsed_location") if isinstance(lock.get("parsed_location"), Mapping) else {}
    doc_id = parsed.get("doc_id")
    safe: dict[str, Any] = {
        "applied": bool(lock.get("applied")),
        "ambiguous": bool(lock.get("ambiguous")),
        "level": int(lock.get("level") or 0),
    }
    if lock.get("resolved") is not None:
        safe["resolved"] = bool(lock.get("resolved"))
    if doc_id:
        safe["doc_id_hash"] = sha256_text(str(doc_id))
    for key in ("article", "clause", "point"):
        value = parsed.get(key)
        if value not in (None, "", [], {}):
            safe[key] = str(value)
    return safe


def _answer_hygiene_ok(result: Mapping[str, Any]) -> bool:
    answer = str(result.get("answer") or "")
    normalized = answer.casefold()
    return not any(hint in normalized for hint in ANSWER_HYGIENE_FORBIDDEN_HINTS)


def _source_metrics(result: Mapping[str, Any]) -> dict[str, int]:
    meta = result.get("meta") if isinstance(result.get("meta"), Mapping) else {}
    source = meta.get("source_verification") if isinstance(meta.get("source_verification"), Mapping) else {}
    metrics = source.get("metrics") if isinstance(source.get("metrics"), Mapping) else {}
    return {
        "unsupported_claim_count": int(metrics.get("unsupported_claim_count") or 0),
        "unverified_required_claim_count": int(metrics.get("unverified_required_claim_count") or 0),
        "citation_outside_context_count": int(metrics.get("citation_outside_context_count") or 0),
        "forbidden_claim_count": int(metrics.get("forbidden_claim_count") or 0),
    }


def build_live_observation_row(
    *,
    query: str,
    result: Mapping[str, Any],
    assignment: LiveCanaryAssignment,
    observation_window_id: str,
    latency_ms: float,
    timestamp: str | None = None,
) -> dict[str, Any]:
    meta = result.get("meta") if isinstance(result.get("meta"), Mapping) else {}
    diagnostics = meta.get("safe_retrieval_diagnostics") if isinstance(meta.get("safe_retrieval_diagnostics"), Mapping) else {}
    source = meta.get("source_verification") if isinstance(meta.get("source_verification"), Mapping) else {}
    top1_hash, topk_hashes = _chunk_hashes(result)
    source_passed = result.get("source_verdict") == "passed" or source.get("verdict") == "passed"
    hygiene_ok = _answer_hygiene_ok(result)
    metrics = _source_metrics(result)
    row: dict[str, Any] = {
        "schema_version": PHASE19_LIVE_SCHEMA_VERSION,
        "capture_source": PHASE19_LIVE_CAPTURE_SOURCE,
        "observation_window_id": observation_window_id,
        "request_id": str(result.get("request_id") or ""),
        "case_id": sha256_text(str(result.get("request_id") or ""))[:16],
        "query_type": assignment.query_type,
        "query_sha256": sha256_text(query),
        "query_hash": sha256_text(query),
        "served_variant": assignment.served_variant,
        "served_retriever": assignment.served_retriever,
        "canary_enabled": True,
        "candidate_percentage": assignment.candidate_percentage,
        "canary_percent": assignment.candidate_percentage,
        "candidate_served": assignment.served_variant == "candidate",
        "bucket": assignment.bucket,
        "assignment_reason": assignment.reason,
        "subject_sha256": assignment.subject_sha256,
        "config_fingerprint": assignment.config_fingerprint,
        "timestamp": timestamp or _timestamp(),
        "eligible": assignment.eligible,
        "ok": bool(result.get("ok")),
        "answered": bool(result.get("ok") and str(result.get("answer") or "")),
        "latency_ms": max(_safe_float(latency_ms), _safe_float(diagnostics.get("latency_ms"))),
        "validity_ok": bool(source_passed) if assignment.query_type == "validity_lookup" else True,
        "answer_hygiene_ok": hygiene_ok,
        "fallback_used": bool(meta.get("rollback_used")) or bool(diagnostics.get("fallback")),
        "rollback_route": RETRIEVER_BM25_SAFE_ROUTER,
        "source_verification_passed": bool(source_passed),
        "unsafe_or_wrong_count": 0 if hygiene_ok else 1,
        "stale_cache_served_count": 0,
        "secret_or_trace_leak_count": 0,
        **metrics,
    }
    if assignment.served_variant == "candidate":
        row["candidate_latency_ms"] = row["latency_ms"]
    elif assignment.served_variant == "control":
        row["control_latency_ms"] = row["latency_ms"]
    if top1_hash:
        row["top1_chunk_id_hash"] = top1_hash
        row["topk_chunk_id_hashes"] = topk_hashes
    location_lock = _safe_location_lock(result)
    if location_lock is not None:
        row["location_lock"] = location_lock
    return {key: value for key, value in row.items() if value is not None}


def build_router_access_row(
    *,
    result: Mapping[str, Any],
    assignment: Mapping[str, Any],
    observation_window_id: str,
    timestamp: str | None = None,
) -> dict[str, Any]:
    return {
        "evidence_source": PHASE19_ROUTER_EVIDENCE_SOURCE,
        "runtime_answer_observed": True,
        "production_default_retriever": RETRIEVER_BM25_SAFE_ROUTER,
        "rollback_retriever": RETRIEVER_BM25_SAFE_ROUTER,
        "request_id": str(result.get("request_id") or ""),
        "observation_window_id": observation_window_id,
        "served_variant": assignment.get("served_variant"),
        "served_retriever": assignment.get("served_retriever"),
        "subject_sha256": assignment.get("subject_sha256"),
        "config_fingerprint": assignment.get("config_fingerprint"),
        "bucket": assignment.get("bucket"),
        "assignment_reason": assignment.get("reason") or assignment.get("assignment_reason"),
        "timestamp": timestamp or _timestamp(),
    }


def _capture_enabled(config: Any) -> bool:
    return bool(getattr(config, "live_canary_capture_enabled", False))


def _window_id(config: Any) -> str:
    return str(getattr(config, "live_canary_observation_window_id", "") or DEFAULT_OBSERVATION_WINDOW_ID)


def _path(value: Any) -> Path | None:
    return value if isinstance(value, Path) else Path(value) if isinstance(value, str) and value.strip() else None


def record_live_canary_observation(
    *,
    production_config: Any,
    query: str,
    result: Mapping[str, Any],
    assignment: LiveCanaryAssignment | None,
    latency_ms: float,
) -> bool:
    path = _path(getattr(production_config, "live_canary_observation_log_path", None))
    if not _capture_enabled(production_config) or path is None or assignment is None:
        return False
    if assignment.reason not in BUCKET_ASSIGNMENT_REASONS:
        return False
    row = build_live_observation_row(
        query=query,
        result=result,
        assignment=assignment,
        observation_window_id=_window_id(production_config),
        latency_ms=latency_ms,
    )
    _append_jsonl(path, row)
    return True


def record_live_canary_router_access(production_config: Any, result: Mapping[str, Any]) -> bool:
    path = _path(getattr(production_config, "live_canary_router_access_log_path", None))
    if not _capture_enabled(production_config) or path is None:
        return False
    meta = result.get("meta") if isinstance(result.get("meta"), Mapping) else {}
    assignment = meta.get("live_canary_assignment") if isinstance(meta.get("live_canary_assignment"), Mapping) else None
    if assignment is None:
        return False
    reason = str(assignment.get("reason") or assignment.get("assignment_reason") or "")
    if reason not in BUCKET_ASSIGNMENT_REASONS:
        return False
    row = build_router_access_row(
        result=result,
        assignment=assignment,
        observation_window_id=_window_id(production_config),
    )
    _append_jsonl(path, row)
    return True
