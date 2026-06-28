"""Replay-safe Phase 8 request tracing helpers.

Traces are intentionally allowlisted. Callers may pass rich runtime payloads,
but this module only emits stable identifiers, hashes, route metadata, and
bounded error/status fields. Raw queries, prompts, provider payloads, and keys
must never be serialized by default.
"""

from __future__ import annotations

import hashlib
import json
import uuid
from pathlib import Path
from typing import Any, Iterable


TRACE_SCHEMA_VERSION = "phase8-safe-trace-v1"
FORBIDDEN_TRACE_KEYS = {
    "api_key",
    "full_prompt",
    "gemini_api_key",
    "key",
    "prompt",
    "provider_payload",
    "query",
    "raw_gemini_key",
    "raw_key",
    "raw_prompt",
    "raw_provider_payload",
    "raw_query",
    "retrieved_text",
    "text",
}
REQUIRED_TRACE_FIELDS = (
    "trace_id",
    "request_id",
    "query_sha256",
    "mode",
    "retriever_variant",
    "router_variant",
    "route_decision",
    "model_id",
    "config_version",
    "source_fingerprints",
    "cache_key_sha256",
    "cache_hit_by_layer",
    "retrieved_chunk_ids",
    "expanded_chunk_ids",
    "citation_ids",
    "source_verdict",
    "latency_ms_by_stage",
    "provider_error_class",
    "fallback",
    "rollback_used",
)


def sha256_text(value: str) -> str:
    return hashlib.sha256(str(value).encode("utf-8")).hexdigest()


def deterministic_trace_id(*, request_id: str, query: str, config_version: str) -> str:
    material = json.dumps(
        {
            "config_version": str(config_version),
            "query_sha256": sha256_text(query),
            "request_id": str(request_id),
            "schema": TRACE_SCHEMA_VERSION,
        },
        ensure_ascii=True,
        sort_keys=True,
        separators=(",", ":"),
    )
    return str(uuid.uuid5(uuid.NAMESPACE_URL, material))


def new_trace_id() -> str:
    return str(uuid.uuid4())


def _string_list(values: Iterable[Any] | None) -> list[str]:
    if values is None:
        return []
    result: list[str] = []
    seen: set[str] = set()
    for value in values:
        text = str(value)
        if text and text not in seen:
            seen.add(text)
            result.append(text)
    return result


def _safe_mapping(value: Any) -> dict[str, Any]:
    if not isinstance(value, dict):
        return {}
    return {str(key): value[key] for key in sorted(value) if str(key) not in FORBIDDEN_TRACE_KEYS}


def _safe_route_decision(value: Any) -> dict[str, Any]:
    if hasattr(value, "to_trace"):
        value = value.to_trace()
    if not isinstance(value, dict):
        return {}
    allowed = {
        "context_budget",
        "confidence",
        "rationale_code",
        "rollback_allowed",
        "route",
        "router_variant",
        "selected_retriever_variant",
        "signals",
    }
    safe = {key: value[key] for key in sorted(set(value) & allowed)}
    if isinstance(safe.get("signals"), dict):
        safe["signals"] = {
            str(key): safe["signals"][key]
            for key in sorted(safe["signals"])
            if key not in FORBIDDEN_TRACE_KEYS
        }
    return safe


def build_safe_trace(
    *,
    request_id: str,
    query: str,
    mode: str,
    retriever_variant: str,
    router_variant: str,
    route_decision: dict[str, Any] | Any,
    model_id: str,
    config_version: str,
    source_fingerprints: dict[str, Any] | None = None,
    cache_key: str | None = None,
    cache_key_sha256: str | None = None,
    cache_hit_by_layer: dict[str, Any] | None = None,
    retrieved_chunk_ids: Iterable[Any] | None = None,
    expanded_chunk_ids: Iterable[Any] | None = None,
    citation_ids: Iterable[Any] | None = None,
    source_verdict: str | None = None,
    latency_ms_by_stage: dict[str, Any] | None = None,
    provider_error_class: str | None = None,
    fallback: str | None = None,
    rollback_used: bool = False,
    trace_id: str | None = None,
    deterministic_id: bool = True,
    **ignored_raw_payload: Any,
) -> dict[str, Any]:
    """Build an allowlisted trace and ignore any raw payload kwargs."""
    effective_trace_id = trace_id
    if effective_trace_id is None:
        effective_trace_id = (
            deterministic_trace_id(request_id=request_id, query=query, config_version=config_version)
            if deterministic_id
            else new_trace_id()
        )
    effective_cache_key = cache_key_sha256 or cache_key
    trace = {
        "trace_schema_version": TRACE_SCHEMA_VERSION,
        "trace_id": effective_trace_id,
        "request_id": str(request_id),
        "query_sha256": sha256_text(query),
        "mode": str(mode),
        "retriever_variant": str(retriever_variant),
        "router_variant": str(router_variant),
        "route_decision": _safe_route_decision(route_decision),
        "model_id": str(model_id),
        "config_version": str(config_version),
        "source_fingerprints": _safe_mapping(source_fingerprints),
        "cache_key_sha256": sha256_text(str(effective_cache_key))
        if effective_cache_key and len(str(effective_cache_key)) != 64
        else str(effective_cache_key or ""),
        "cache_hit_by_layer": _safe_mapping(cache_hit_by_layer),
        "retrieved_chunk_ids": _string_list(retrieved_chunk_ids),
        "expanded_chunk_ids": _string_list(expanded_chunk_ids),
        "citation_ids": _string_list(citation_ids),
        "source_verdict": str(source_verdict or ""),
        "latency_ms_by_stage": _safe_mapping(latency_ms_by_stage),
        "provider_error_class": str(provider_error_class or ""),
        "fallback": str(fallback or ""),
        "rollback_used": bool(rollback_used),
    }
    assert_safe_trace(trace)
    return trace


def assert_safe_trace(trace: dict[str, Any]) -> None:
    missing = [field for field in REQUIRED_TRACE_FIELDS if field not in trace]
    if missing:
        raise ValueError(f"missing trace fields: {missing}")
    forbidden = sorted(set(trace) & FORBIDDEN_TRACE_KEYS)
    if forbidden:
        raise ValueError(f"forbidden trace fields: {forbidden}")
    route = trace.get("route_decision")
    if isinstance(route, dict):
        route_forbidden = sorted(set(route) & FORBIDDEN_TRACE_KEYS)
        if route_forbidden:
            raise ValueError(f"forbidden route decision fields: {route_forbidden}")
    nested_forbidden = _nested_forbidden_keys(trace)
    if nested_forbidden:
        raise ValueError(f"forbidden nested trace fields: {nested_forbidden}")


def _nested_forbidden_keys(value: Any) -> list[str]:
    found: set[str] = set()
    if isinstance(value, dict):
        for key, nested in value.items():
            text_key = str(key)
            if text_key in FORBIDDEN_TRACE_KEYS:
                found.add(text_key)
            found.update(_nested_forbidden_keys(nested))
    elif isinstance(value, list):
        for nested in value:
            found.update(_nested_forbidden_keys(nested))
    return sorted(found)


def write_trace_jsonl(path: Path | str, traces: Iterable[dict[str, Any]]) -> None:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("w", encoding="utf-8", newline="\n") as handle:
        for trace in traces:
            assert_safe_trace(trace)
            handle.write(json.dumps(trace, ensure_ascii=False, sort_keys=True) + "\n")
