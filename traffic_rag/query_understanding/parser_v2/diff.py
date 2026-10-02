"""Redacted Parser V1/V2 shadow comparison for safe rollout telemetry."""

from __future__ import annotations

import hashlib
import time
from collections.abc import Callable
from typing import Any

from traffic_rag.query_understanding.rf15_schema import TrafficSituation

from .parser import parse_query
from .schema import ParseResultV2


def _legacy_summary(situation: TrafficSituation) -> dict[str, Any]:
    return {
        "violation_type": situation.violation_type,
        "vehicle_type": situation.vehicle_type,
        "speed_excess_present": situation.speed_excess_kmh is not None,
        "alcohol_present": situation.alcohol_value is not None,
        "missing_slot_count": len(situation.missing_slots),
        "conflicting_slot_count": len(situation.conflicting_slots),
    }


def _v2_summary(result: ParseResultV2) -> dict[str, Any]:
    return {
        "version": result.version,
        "query_type": result.query_type.value,
        "issue_count": len(result.issues),
        "intents": [issue.intent.value for issue in result.issues],
        "vehicle_sets": [list(issue.vehicles) for issue in result.issues],
        "clarification_slot_count": len(result.clarification_slots),
        "warning_count": len(result.warnings),
    }


def build_shadow_event(
    query: str,
    legacy_situation: TrafficSituation,
    *,
    requested_mode: str,
    parse_fn: Callable[[str], ParseResultV2] = parse_query,
) -> dict[str, Any]:
    """Run V2 read-only and return telemetry containing no raw query text."""

    started = time.perf_counter()
    query_sha256 = hashlib.sha256(query.encode("utf-8")).hexdigest()
    try:
        result = parse_fn(query)
    except Exception as exc:
        return {
            "stage": "parser_v2_shadow",
            "status": "failed",
            "decision": "fallback_v1_parser_error",
            "reason_codes": ["parser_v2_exception"],
            "output": {
                "query_sha256": query_sha256,
                "requested_mode": requested_mode,
                "latency_ms": round((time.perf_counter() - started) * 1000.0, 3),
                "error_type": type(exc).__name__,
            },
        }

    v1 = _legacy_summary(legacy_situation)
    v2 = _v2_summary(result)
    legacy_intent = v1["violation_type"]
    disagreements = []
    if legacy_intent and legacy_intent not in v2["intents"]:
        disagreements.append("primary_intent")
    if legacy_situation.vehicle_type and all(
        legacy_situation.vehicle_type not in vehicles for vehicles in v2["vehicle_sets"]
    ):
        disagreements.append("vehicle")
    decision = "shadow_not_applied" if requested_mode == "shadow" else "fallback_v1_unmigrated"
    reason_codes = ["parser_v2_read_only"] if requested_mode == "shadow" else ["parser_v2_consumers_not_migrated"]
    return {
        "stage": "parser_v2_shadow",
        "status": "passed",
        "decision": decision,
        "reason_codes": reason_codes,
        "output": {
            "query_sha256": query_sha256,
            "requested_mode": requested_mode,
            "latency_ms": round((time.perf_counter() - started) * 1000.0, 3),
            "v1": v1,
            "v2": v2,
            "disagreements": disagreements,
        },
    }
