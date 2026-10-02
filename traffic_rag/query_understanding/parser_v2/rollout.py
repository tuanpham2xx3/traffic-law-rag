"""Fail-closed request-scoped Parser V2 rollout selection."""

from __future__ import annotations

import hashlib
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from traffic_rag.query_understanding.rf15_schema import TrafficSituation
from traffic_rag.query_understanding.scenario_schema import ScenarioParseResult

from .adapters import to_scenario_parse_result, to_traffic_situation
from .parser import parse_query
from .schema import ParseResultV2, QueryType


CRITICAL_LOSS_PREFIXES = (
    "range_not_representable:",
    "multiple_quantities_not_representable:",
    "multiple_vehicles_not_representable",
    "alcohol_unit_not_representable",
    "non_legal_query_type_not_representable",
)


@dataclass(frozen=True, slots=True)
class ParserSelection:
    parse_result: ScenarioParseResult
    situation: TrafficSituation
    selected_parser: str
    v2_result: ParseResultV2 | None
    event: dict[str, Any]


def _assigned(*, request_id: str, query: str, percent: float) -> bool:
    if percent <= 0:
        return False
    if percent >= 100:
        return True
    digest = hashlib.sha256(f"{request_id}:{query}".encode("utf-8")).digest()
    bucket = int.from_bytes(digest[:8], "big") / float(2**64)
    return bucket < percent / 100.0


def _critical_losses(warnings: tuple[str, ...]) -> tuple[str, ...]:
    return tuple(
        warning for warning in warnings
        if any(warning.startswith(prefix) for prefix in CRITICAL_LOSS_PREFIXES)
    )


def select_parser_for_request(
    query: str,
    *,
    request_id: str,
    mode: str,
    canary_percent: float,
    legacy_parse: ScenarioParseResult,
    legacy_situation: TrafficSituation,
    assisted_situation: TrafficSituation | None = None,
    parse_fn: Callable[[str], ParseResultV2] = parse_query,
) -> ParserSelection:
    """Run V2 once and select it only when downstream adaptation is lossless."""
    started = time.perf_counter()
    query_hash = hashlib.sha256(query.encode("utf-8")).hexdigest()
    try:
        v2 = parse_fn(query)
    except Exception as exc:
        return ParserSelection(
            legacy_parse,
            assisted_situation or legacy_situation,
            "v1",
            None,
            {
                "stage": "parser_v2_shadow",
                "status": "failed",
                "decision": "fallback_v1_parser_error",
                "reason_codes": ["parser_v2_exception"],
                "output": {
                    "query_sha256": query_hash,
                    "requested_mode": mode,
                    "error_type": type(exc).__name__,
                    "latency_ms": round((time.perf_counter() - started) * 1000.0, 3),
                },
            },
        )

    scenario = to_scenario_parse_result(v2)
    situation = to_traffic_situation(v2)
    warnings = tuple(dict.fromkeys((*scenario.warnings, *situation.warnings)))
    losses = _critical_losses(warnings)
    canary_assigned = mode == "canary" and _assigned(
        request_id=request_id,
        query=query,
        percent=canary_percent,
    )
    eligible = mode == "serve" or canary_assigned
    assisted_changed = assisted_situation is not None and assisted_situation != legacy_situation
    if assisted_changed:
        losses = (*losses, "slot_assist_not_represented_in_v2")

    selected = eligible and not losses
    if mode == "shadow":
        decision = "shadow_not_applied"
        reasons = ["parser_v2_read_only"]
    elif mode == "canary" and not canary_assigned:
        decision = "canary_control_v1"
        reasons = ["parser_v2_canary_not_assigned"]
    elif losses:
        decision = "fallback_v1_adapter_loss"
        reasons = list(losses)
    elif selected:
        decision = "parser_v2_selected"
        reasons = ["parser_v2_lossless_adapter"]
    else:
        decision = "fallback_v1_mode_off"
        reasons = ["parser_v2_mode_off"]

    event = {
        "stage": "parser_v2_shadow",
        "status": "passed",
        "decision": decision,
        "reason_codes": reasons,
        "output": {
            "query_sha256": query_hash,
            "requested_mode": mode,
            "canary_assigned": canary_assigned,
            "selected_parser": "v2" if selected else "v1",
            "v2_version": v2.version,
            "query_type": v2.query_type.value,
            "issue_count": len(v2.issues),
            "committed_issue_count": len(scenario.parse.issues),
            "clarification_slot_count": len(v2.clarification_slots),
            "warning_count": len(warnings),
            "critical_loss_count": len(losses),
            "latency_ms": round((time.perf_counter() - started) * 1000.0, 3),
        },
    }
    if selected:
        return ParserSelection(scenario.parse, situation.situation, "v2", v2, event)
    return ParserSelection(
        legacy_parse,
        assisted_situation or legacy_situation,
        "v1",
        v2,
        event,
    )
