"""Constrained LLM assistance for RF15 user-provided situation slots.

The assistant never supplies legal sources or legal conclusions.  It may only
propose normalized values that are explicitly grounded in a span of the user's
own message; RF15 rule policy remains the authority for every decision.
"""
from __future__ import annotations

import json
import hashlib
from dataclasses import dataclass
from typing import Any

from traffic_corpus.chunking.bm25 import strip_vietnamese_accents

from .rf15_schema import SlotValue, TrafficSituation


SLOT_NAMES = frozenset({"vehicle_type", "speed_excess_kmh", "alcohol_value", "alcohol_unit"})
VEHICLE_TYPES = frozenset({"car", "motorcycle", "specialized", "bicycle"})
ALCOHOL_UNITS = frozenset({"breath_mg_l", "blood_mg_100ml"})
MAX_SLOTS = 4


def _raise_malformed() -> None:
    # Import lazily so the query-understanding package remains independent of
    # runtime initialization; ProductionRuntime imports this module itself.
    from traffic_rag.runtime.gemini import GeminiRuntimeError

    raise GeminiRuntimeError("malformed_response")


def validate_slot_assist_response(value: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(value, dict) or set(value) != {"slots", "missing_slots", "suggested_question"}:
        _raise_malformed()
    slots = value["slots"]
    if not isinstance(slots, dict) or len(slots) > MAX_SLOTS or any(name not in SLOT_NAMES for name in slots):
        _raise_malformed()
    normalized_slots: dict[str, dict[str, Any]] = {}
    for name, candidate in slots.items():
        if not isinstance(candidate, dict) or set(candidate) != {"value", "source_span", "confidence"}:
            _raise_malformed()
        if not isinstance(candidate["source_span"], str) or not candidate["source_span"].strip() or len(candidate["source_span"]) > 160:
            _raise_malformed()
        if not isinstance(candidate["confidence"], (int, float)) or not 0 <= float(candidate["confidence"]) <= 1:
            _raise_malformed()
        normalized_slots[name] = {
            "value": candidate["value"],
            "source_span": candidate["source_span"].strip(),
            "confidence": round(float(candidate["confidence"]), 3),
        }
    missing_slots = value["missing_slots"]
    if not isinstance(missing_slots, list) or len(missing_slots) > MAX_SLOTS or any(item not in SLOT_NAMES for item in missing_slots):
        _raise_malformed()
    question = value["suggested_question"]
    if question is not None and (not isinstance(question, str) or not question.strip() or len(question) > 240):
        _raise_malformed()
    return {"slots": normalized_slots, "missing_slots": list(dict.fromkeys(missing_slots)), "suggested_question": question.strip() if isinstance(question, str) else None}


def needs_slot_assist(situation: TrafficSituation) -> bool:
    if situation.violation_type is None:
        return False
    if situation.vehicle_type is None:
        return True
    if situation.violation_type == "speeding" and situation.speed_excess_kmh is None:
        return True
    return situation.violation_type == "alcohol" and (situation.alcohol_value is None or situation.alcohol_unit is None)


def _prompt(*, query: str, situation: TrafficSituation) -> str:
    return (
        "You extract only user-stated slots for a Vietnamese traffic-law assistant. "
        "Return exactly one JSON object and no prose. Never infer a fact that is not explicitly supported "
        "by source_span copied from the user message. Do not provide legal advice, citations, penalties, or law names. "
        "Allowed vehicle_type values: car, motorcycle, specialized, bicycle. "
        "Allowed alcohol_unit values: breath_mg_l, blood_mg_100ml. "
        "speed_excess_kmh and alcohol_value must be numbers. If a value is absent, omit that slot and list it in missing_slots.\n"
        'Schema: {"slots":{"vehicle_type":{"value":"motorcycle","source_span":"...","confidence":0.0}},"missing_slots":["..."],"suggested_question":null}\n'
        f"Rule parser state: {json.dumps({'violation_type': situation.violation_type, 'vehicle_type': situation.vehicle_type, 'speed_excess_kmh': situation.speed_excess_kmh, 'alcohol_value': situation.alcohol_value, 'alcohol_unit': situation.alcohol_unit}, ensure_ascii=False)}\n"
        f"User message: {json.dumps(query, ensure_ascii=False)}"
    )


@dataclass(frozen=True)
class SlotAssistResult:
    candidate_slots: dict[str, dict[str, Any]]
    missing_slots: tuple[str, ...]
    suggested_question: str | None
    meta: dict[str, Any]


class RF15SlotAssistant:
    def __init__(self, runtime: Any) -> None:
        self.runtime = runtime

    def assist(self, *, query: str, situation: TrafficSituation, request_id: str) -> SlotAssistResult | None:
        response = self.runtime.generate(
            prompt=_prompt(query=query, situation=situation),
            query=query,
            request_id=request_id,
            task_role="rf15_slot_assist",
            response_validator=validate_slot_assist_response,
            rotate_on_errors=frozenset({"provider_error", "timeout", "malformed_response"}),
            max_key_attempts=1,
        )
        if not response.get("ok"):
            return None
        return SlotAssistResult(
            candidate_slots=dict(response["slots"]),
            missing_slots=tuple(response["missing_slots"]),
            suggested_question=response["suggested_question"],
            meta=dict(response.get("meta") or {}),
        )


def fuse_slot_assist(*, query: str, situation: TrafficSituation, result: SlotAssistResult) -> tuple[TrafficSituation, dict[str, Any]]:
    """Accept only source-grounded, non-conflicting normalized slot candidates."""
    values = dict(situation.__dict__)
    slots = list(situation.slots)
    accepted: list[str] = []
    rejected: dict[str, str] = {}
    folded_query = strip_vietnamese_accents(query)
    for name, candidate in result.candidate_slots.items():
        span = str(candidate["source_span"])
        if strip_vietnamese_accents(span) not in folded_query:
            rejected[name] = "source_span_not_in_user_message"
            continue
        value = candidate["value"]
        normalized: str | float | None
        if name == "vehicle_type":
            normalized = str(value) if isinstance(value, str) and value in VEHICLE_TYPES else None
        elif name in {"speed_excess_kmh", "alcohol_value"}:
            normalized = float(value) if isinstance(value, (int, float)) and float(value) >= 0 else None
        else:
            normalized = str(value) if isinstance(value, str) and value in ALCOHOL_UNITS else None
        if normalized is None:
            rejected[name] = "invalid_normalized_value"
            continue
        field = "alcohol_value" if name == "alcohol_value" else name
        current = values.get(field)
        if current is not None and current != normalized:
            rejected[name] = "conflicts_with_rule_parser"
            continue
        if current is None:
            values[field] = normalized
            slots.append(SlotValue(name=name, value=normalized, extractor="llm_supported", confidence="medium"))
            accepted.append(name)
    fused = TrafficSituation(**{**values, "slots": tuple(slots)})
    trace = {
        "candidate_slot_names": sorted(result.candidate_slots),
        "accepted_slots": accepted,
        "rejected_slots": rejected,
        "missing_slots_suggested": list(result.missing_slots),
        "suggested_question_present": bool(result.suggested_question),
        "source_span_sha256": {name: hashlib.sha256(str(value["source_span"]).encode("utf-8")).hexdigest() for name, value in result.candidate_slots.items()},
        "provider": {
            "model_id": result.meta.get("model_id"),
            "provider_attempts": result.meta.get("provider_attempts"),
            "latency_ms": result.meta.get("latency_ms"),
        },
    }
    return fused, trace
