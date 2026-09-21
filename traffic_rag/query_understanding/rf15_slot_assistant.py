"""Constrained LLM assistance for RF15 user-provided situation slots.

The assistant never supplies legal sources or legal conclusions.  It may only
propose normalized values that are explicitly grounded in a span of the user's
own message; RF15 rule policy remains the authority for every decision.
"""
from __future__ import annotations

import json
import hashlib
import os
from dataclasses import dataclass
from typing import Any

from traffic_corpus.chunking.bm25 import strip_vietnamese_accents

from .query_decomposer import detect_actions
from .rf15_schema import SlotValue, TrafficSituation


SLOT_NAMES = frozenset({"vehicle_type", "speed_excess_kmh", "alcohol_value", "alcohol_unit"})
VEHICLE_TYPES = frozenset({"car", "motorcycle", "specialized", "bicycle"})
ALCOHOL_UNITS = frozenset({"breath_mg_l", "blood_mg_100ml"})
ACTION_TYPES = frozenset({
    "red_light", "over_passenger_limit", "missing_turn_signal", "helmet_violation",
    "speeding", "alcohol_violation", "no_driver_license", "wrong_way",
    "enter_expressway", "wrong_lane_change", "stopping_parking", "modification_declaration",
    "one_wheel_vehicle_operation", "recognized_but_unmapped",
})
ACTION_HINTS = {
    "red_light": "vuot den do",
    "over_passenger_limit": "cho qua so nguoi quy dinh",
    "missing_turn_signal": "khong bat tin hieu bao re",
    "helmet_violation": "khong doi mu bao hiem",
    "speeding": "vuot toc do",
    "alcohol_violation": "nong do con",
    "no_driver_license": "khong co giay phep lai xe",
    "wrong_way": "di nguoc chieu",
    "enter_expressway": "di vao cao toc",
    "wrong_lane_change": "chuyen lan",
    "stopping_parking": "dung do tren phan duong xe chay",
    "modification_declaration": "cai tao xe",
    "one_wheel_vehicle_operation": "dieu khien xe chay bang mot banh",
}
MAX_SLOTS = 4
MAX_ACTIONS = 3
NATURAL_TRAFFIC_SIGNALS = (
    "xe", "lai", "chay", "say", "ruou", "bia", "cho", "cong", "den", "xi nhan",
    "toc do", "bang lai", "giay phep", "nguoc chieu", "cao toc", "chuyen lan",
    "dung", "do", "quay dau", "mu bao hiem", "dang kiem", "bien so", "phat",
)


def _raise_malformed() -> None:
    # Import lazily so the query-understanding package remains independent of
    # runtime initialization; ProductionRuntime imports this module itself.
    from traffic_rag.runtime.gemini import GeminiRuntimeError

    raise GeminiRuntimeError("malformed_response")


def validate_slot_assist_response(value: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(value, dict) or set(value) != {"slots", "candidate_actions", "missing_slots", "suggested_question"}:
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
    candidate_actions = value["candidate_actions"]
    if not isinstance(candidate_actions, list) or len(candidate_actions) > MAX_ACTIONS:
        _raise_malformed()
    normalized_actions: list[dict[str, Any]] = []
    for candidate in candidate_actions:
        if not isinstance(candidate, dict) or set(candidate) != {"type", "source_span", "confidence"}:
            _raise_malformed()
        if candidate["type"] not in ACTION_TYPES:
            _raise_malformed()
        if not isinstance(candidate["source_span"], str) or not candidate["source_span"].strip() or len(candidate["source_span"]) > 160:
            _raise_malformed()
        if not isinstance(candidate["confidence"], (int, float)) or not 0 <= float(candidate["confidence"]) <= 1:
            _raise_malformed()
        normalized_actions.append({"type": candidate["type"], "source_span": candidate["source_span"].strip(), "confidence": round(float(candidate["confidence"]), 3)})
    missing_slots = value["missing_slots"]
    if not isinstance(missing_slots, list) or len(missing_slots) > MAX_SLOTS or any(item not in SLOT_NAMES for item in missing_slots):
        _raise_malformed()
    question = value["suggested_question"]
    if question is not None and (not isinstance(question, str) or not question.strip() or len(question) > 240):
        _raise_malformed()
    return {"slots": normalized_slots, "candidate_actions": normalized_actions, "missing_slots": list(dict.fromkeys(missing_slots)), "suggested_question": question.strip() if isinstance(question, str) else None}


def needs_slot_assist(situation: TrafficSituation) -> bool:
    if situation.violation_type is None:
        return False
    if situation.vehicle_type is None:
        return True
    if situation.violation_type == "speeding" and situation.speed_excess_kmh is None:
        return True
    return situation.violation_type == "alcohol" and (situation.alcohol_value is None or situation.alcohol_unit is None)


def needs_situation_assist(query: str, situation: TrafficSituation) -> bool:
    """Use one assist call only when rules leave slots or actions incomplete."""
    if needs_slot_assist(situation):
        return True
    folded = f" {strip_vietnamese_accents(query)} "
    # Let the model interpret colloquial or misspelled traffic-law questions
    # that the deterministic parser could not classify. The model still has
    # to return a bounded action and a verbatim source span before fusion can
    # affect retrieval, so this broadens recall without granting legal authority.
    if situation.violation_type is None:
        return any(signal in folded for signal in NATURAL_TRAFFIC_SIGNALS)
    has_joiner = any(marker in folded for marker in (" va ", " roi ", " dong thoi ", ";"))
    action_signal_count = sum(
        1 for signal in ("cho ", "cong ", "doi mu", "xi nhan", "toc do", "nong do con", "bang lai", "nguoc chieu", "cao toc", "chuyen lan", "dung do")
        if signal in folded
    )
    # A complete deterministic decomposition is preferable to an unnecessary
    # LLM call. Ask only when a joined action signal remains unaccounted for.
    return situation.violation_type is not None and has_joiner and action_signal_count > 0 and len(detect_actions(query)) < 2


def _prompt(*, query: str, situation: TrafficSituation) -> str:
    return (
        "You extract only user-stated situation slots and possible violation actions for a Vietnamese traffic-law assistant. "
        "Return exactly one JSON object and no prose. Never infer a fact that is not explicitly supported "
        "by source_span copied from the user message. Do not provide legal advice, citations, penalties, or law names. "
        "Allowed vehicle_type values: car, motorcycle, specialized, bicycle. "
        "Allowed alcohol_unit values: breath_mg_l, blood_mg_100ml. "
        "Allowed action types: red_light, over_passenger_limit, missing_turn_signal, helmet_violation, speeding, alcohol_violation, no_driver_license, wrong_way, enter_expressway, wrong_lane_change, stopping_parking, modification_declaration, one_wheel_vehicle_operation, recognized_but_unmapped. "
        "Use recognized_but_unmapped when the message clearly describes a traffic-law behavior but no more specific allowed action type fits. "
        "speed_excess_kmh and alcohol_value must be numbers. If a value is absent, omit that slot and list it in missing_slots.\n"
        'Schema: {"slots":{"vehicle_type":{"value":"motorcycle","source_span":"...","confidence":0.0}},"candidate_actions":[{"type":"over_passenger_limit","source_span":"...","confidence":0.0}],"missing_slots":["..."],"suggested_question":null}\n'
        f"Rule parser state: {json.dumps({'violation_type': situation.violation_type, 'vehicle_type': situation.vehicle_type, 'speed_excess_kmh': situation.speed_excess_kmh, 'alcohol_value': situation.alcohol_value, 'alcohol_unit': situation.alcohol_unit}, ensure_ascii=False)}\n"
        f"User message: {json.dumps(query, ensure_ascii=False)}"
    )


@dataclass(frozen=True)
class SlotAssistResult:
    candidate_slots: dict[str, dict[str, Any]]
    candidate_actions: tuple[dict[str, Any], ...]
    missing_slots: tuple[str, ...]
    suggested_question: str | None
    meta: dict[str, Any]


class RF15SlotAssistant:
    def __init__(self, runtime: Any) -> None:
        self.runtime = runtime
        self._cache: dict[str, SlotAssistResult] = {}

    def assist(self, *, query: str, situation: TrafficSituation, request_id: str) -> SlotAssistResult | None:
        cache_key = strip_vietnamese_accents(query).strip()
        cached = self._cache.get(cache_key)
        if cached is not None:
            return cached
        response = self.runtime.generate(
            prompt=_prompt(query=query, situation=situation),
            query=query,
            request_id=request_id,
            task_role="rf15_slot_assist",
            response_validator=validate_slot_assist_response,
            rotate_on_errors=frozenset({"provider_error", "timeout", "malformed_response"}),
            max_key_attempts=1,
            timeout_seconds=float(os.environ.get("TRAFFIC_RAG_INTENT_TIMEOUT_SECONDS", "10")),
        )
        if not response.get("ok"):
            return None
        result = SlotAssistResult(
            candidate_slots=dict(response["slots"]),
            candidate_actions=tuple(response["candidate_actions"]),
            missing_slots=tuple(response["missing_slots"]),
            suggested_question=response["suggested_question"],
            meta=dict(response.get("meta") or {}),
        )
        if len(self._cache) >= 256:
            self._cache.pop(next(iter(self._cache)))
        self._cache[cache_key] = result
        return result


def fuse_slot_assist(*, query: str, situation: TrafficSituation, result: SlotAssistResult) -> tuple[TrafficSituation, dict[str, Any]]:
    """Accept only source-grounded, non-conflicting normalized slot candidates."""
    values = dict(situation.__dict__)
    slots = list(situation.slots)
    accepted: list[str] = []
    rejected: dict[str, str] = {}
    accepted_actions: list[str] = []
    rejected_actions: dict[str, str] = {}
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
    for candidate in result.candidate_actions:
        action = str(candidate["type"])
        span = str(candidate["source_span"])
        if strip_vietnamese_accents(span) not in folded_query:
            rejected_actions[action] = "source_span_not_in_user_message"
            continue
        if action not in accepted_actions:
            accepted_actions.append(action)
    fused = TrafficSituation(**{**values, "slots": tuple(slots)})
    trace = {
        "candidate_slot_names": sorted(result.candidate_slots),
        "candidate_action_types": [str(action["type"]) for action in result.candidate_actions],
        "accepted_slots": accepted,
        "rejected_slots": rejected,
        "accepted_actions": accepted_actions,
        "rejected_actions": rejected_actions,
        "missing_slots_suggested": list(result.missing_slots),
        "suggested_question_present": bool(result.suggested_question),
        "source_span_sha256": {
            **{f"slot:{name}": hashlib.sha256(str(value["source_span"]).encode("utf-8")).hexdigest() for name, value in result.candidate_slots.items()},
            **{f"action:{value['type']}": hashlib.sha256(str(value["source_span"]).encode("utf-8")).hexdigest() for value in result.candidate_actions},
        },
        "provider": {
            "model_id": result.meta.get("model_id"),
            "provider_attempts": result.meta.get("provider_attempts"),
            "latency_ms": result.meta.get("latency_ms"),
        },
    }
    return fused, trace


def action_hints(action_types: list[str]) -> tuple[str, ...]:
    return tuple(ACTION_HINTS[action] for action in action_types if action in ACTION_HINTS)
