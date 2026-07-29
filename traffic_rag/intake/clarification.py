from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any

from traffic_rag.runtime.cache import canonical_json, sha256_text
from traffic_rag.query_understanding.rf15_continuation import (
    RF15_PENDING_INTENT,
    resolve_reply as resolve_rf15_reply,
    resumed_query as rf15_resumed_query,
)

from .intent_catalog import Choice, Intent, IntentCatalog, Slot


ORIGINAL_MESSAGE_SLOT = "__original_message"


class ClarificationDecisionType(StrEnum):
    READY = "ready"
    NEEDS_CLARIFICATION = "needs_clarification"
    OUT_OF_SCOPE = "out_of_scope"
    CANCELLED = "cancelled"


@dataclass(frozen=True)
class ClarificationChoice:
    value: str
    label: str


@dataclass(frozen=True)
class ClarificationSlotValue:
    slot_name: str
    normalized_value: str
    source_message_id: str
    confidence: str = "high"
    source: str = "rule"

    def as_safe_dict(self) -> dict[str, str]:
        return {
            "slot_name": self.slot_name,
            "normalized_value": self.normalized_value,
            "source_message_id": self.source_message_id,
            "confidence": self.confidence,
            "source": self.source,
        }


@dataclass(frozen=True)
class PendingClarification:
    clarification_id: str
    intent: str
    current_slot: str | None
    round_count: int
    collected_slots: dict[str, str] = field(default_factory=dict)
    version: int = 1


@dataclass(frozen=True)
class ClarificationDecision:
    type: ClarificationDecisionType
    intent: str | None = None
    resolved_query: str | None = None
    missing_slot: str | None = None
    question: str | None = None
    choices: tuple[ClarificationChoice, ...] = ()
    slots: dict[str, str] = field(default_factory=dict)
    slot_values: tuple[ClarificationSlotValue, ...] = ()
    catalog_version: str = ""
    round_count: int = 0
    reason_code: str = ""

    @property
    def slot_state_hash(self) -> str:
        return sha256_text(canonical_json({"intent": self.intent, "slots": self.slots}))


def evaluate_clarification(
    *,
    catalog: IntentCatalog,
    message: str,
    message_id: str,
    pending: PendingClarification | None = None,
    action: str | None = None,
    max_rounds: int = 3,
) -> ClarificationDecision:
    text = message.strip()
    normalized = normalize_text(text)
    if action == "cancel" or normalized in {"huy", "cancel", "hủy"}:
        return ClarificationDecision(
            type=ClarificationDecisionType.CANCELLED,
            intent=pending.intent if pending else None,
            catalog_version=catalog.version,
            reason_code="cancelled_by_user",
        )

    if pending is not None and action != "new_question":
        if pending.intent == RF15_PENDING_INTENT:
            collected, resume = resolve_rf15_reply(stored_slots=pending.collected_slots, message=message)
            next_round = min(pending.round_count + 1, max_rounds)
            if resume is None:
                if pending.round_count >= max_rounds:
                    return ClarificationDecision(
                        type=ClarificationDecisionType.CANCELLED,
                        intent=RF15_PENDING_INTENT,
                        slots=collected,
                        catalog_version="rf15-mi-v2",
                        round_count=max_rounds,
                        reason_code="rf15_pending_max_rounds",
                    )
                return ClarificationDecision(
                    type=ClarificationDecisionType.NEEDS_CLARIFICATION,
                    intent=RF15_PENDING_INTENT,
                    missing_slot=pending.current_slot,
                    question="Bạn đã vượt quá tốc độ giới hạn bao nhiêu km/h?",
                    slots=collected,
                    catalog_version="rf15-mi-v2",
                    round_count=next_round,
                    reason_code="rf15_pending_slot_unresolved",
                )
            return ClarificationDecision(
                type=ClarificationDecisionType.READY,
                intent=RF15_PENDING_INTENT,
                resolved_query=rf15_resumed_query(collected),
                slots={
                    **collected,
                    "__rf15_resume_case_id": str(resume["case_id"]),
                    "__rf15_resume_issue_id": str(resume["issue_id"]),
                },
                catalog_version="rf15-mi-v2",
                round_count=next_round,
                reason_code="rf15_pending_leaf_ready",
            )
        if _looks_like_new_question(normalized):
            candidate = classify_intent(catalog, normalized)
            if candidate is None or candidate.name != pending.intent:
                return evaluate_clarification(
                    catalog=catalog,
                    message=message,
                    message_id=message_id,
                    action="new_question",
                    max_rounds=max_rounds,
                )
        intent = catalog.intent(pending.intent)
        if intent is None:
            return ClarificationDecision(
                type=ClarificationDecisionType.CANCELLED,
                intent=pending.intent,
                catalog_version=catalog.version,
                reason_code="unknown_pending_intent",
            )
        collected = dict(pending.collected_slots)
        slot_values: list[ClarificationSlotValue] = []
        if pending.current_slot:
            parsed = parse_slot(intent.slots[pending.current_slot], text)
            if parsed is not None:
                collected[pending.current_slot] = parsed
                slot_values.append(
                    ClarificationSlotValue(
                        slot_name=pending.current_slot,
                        normalized_value=parsed,
                        source_message_id=message_id,
                        source="clarification_reply",
                    )
                )
        return _decision_for_intent(
            catalog=catalog,
            intent=intent,
            collected=collected,
            source_message_id=message_id,
            slot_values=tuple(slot_values),
            round_count=pending.round_count + 1,
            max_rounds=max_rounds,
        )

    intent = classify_intent(catalog, normalized)
    if intent is None:
        return ClarificationDecision(
            type=ClarificationDecisionType.READY,
            resolved_query=text,
            slots={},
            catalog_version=catalog.version,
            reason_code="uncataloged_pass_through",
        )
    collected: dict[str, str] = {}
    slot_values: list[ClarificationSlotValue] = []
    for slot_name in intent.required_slots:
        parsed = parse_slot(intent.slots[slot_name], text)
        if parsed is not None:
            collected[slot_name] = parsed
            slot_values.append(
                ClarificationSlotValue(
                    slot_name=slot_name,
                    normalized_value=parsed,
                    source_message_id=message_id,
                    source="original_message",
                )
            )
    return _decision_for_intent(
        catalog=catalog,
        intent=intent,
        collected=collected,
        source_message_id=message_id,
        slot_values=tuple(slot_values),
        round_count=1,
        max_rounds=max_rounds,
        original_message=text,
    )


def classify_intent(catalog: IntentCatalog, normalized_text: str) -> Intent | None:
    scores: list[tuple[int, Intent]] = []
    for intent in catalog.intents.values():
        if not _has_intent_signal(intent.name, normalized_text):
            continue
        score = 0
        for example in intent.examples:
            for token in set(normalize_text(example).split()):
                if len(token) >= 3 and token in normalized_text:
                    score += 1
        # Strong reviewed hints for initial intents.
        if intent.name == "speeding_penalty" and any(term in normalized_text for term in ("toc do", "qua toc", "vuot toc")):
            score += 5
        if intent.name == "alcohol_penalty" and any(term in normalized_text for term in ("nong do con", "ruou", "bia", "mg/l")):
            score += 5
        if intent.name == "license_violation" and any(term in normalized_text for term in ("bang lai", "gplx", "giay phep lai")):
            score += 5
        if intent.name == "traffic_light_violation" and any(term in normalized_text for term in ("den do", "den tin hieu")):
            score += 5
        if score:
            scores.append((score, intent))
    if not scores:
        return None
    scores.sort(key=lambda item: item[0], reverse=True)
    return scores[0][1] if scores[0][0] >= 2 else None


def _has_intent_signal(intent_name: str, normalized_text: str) -> bool:
    if intent_name == "speeding_penalty":
        return any(
            term in normalized_text
            for term in (
                "toc do",
                "qua toc",
                "vuot toc",
                "vuot qua toc",
                "km/h",
                "kmh",
            )
        )
    if intent_name == "alcohol_penalty":
        return any(term in normalized_text for term in ("nong do con", "ruou", "bia", "mg/l"))
    if intent_name == "license_violation":
        return any(term in normalized_text for term in ("bang lai", "gplx", "giay phep lai"))
    if intent_name == "traffic_light_violation":
        return any(term in normalized_text for term in ("den do", "den tin hieu"))
    return True


def _looks_like_new_question(normalized_text: str) -> bool:
    return any(
        term in normalized_text
        for term in (
            "bi phat",
            "xu phat",
            "phat bao nhieu",
            "the nao",
            "quy dinh",
            "co bi",
        )
    )


def parse_slot(slot: Slot, text: str) -> str | None:
    normalized = normalize_text(text)
    for choice in slot.choices:
        if _choice_matches(choice, normalized):
            return choice.value
    if slot.name == "excess_speed_range":
        number = _first_number(normalized)
        if number is None:
            return None
        if number < 5:
            return "under_5"
        if number < 10:
            return "from_5_to_10"
        if number <= 20:
            return "from_10_to_20"
        return "over_20"
    if slot.name == "alcohol_level":
        number = _first_number(normalized)
        return f"{number:g}" if number is not None else None
    return None


def normalize_text(value: str) -> str:
    decomposed = unicodedata.normalize("NFD", value.casefold())
    stripped = "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")
    return re.sub(r"\s+", " ", stripped.replace("đ", "d")).strip()


def build_resolved_query(*, intent: Intent, slots: dict[str, str], original_message: str = "") -> str:
    clean_slots = _public_slots(slots)
    recovered_original = original_message.strip() or str(slots.get(ORIGINAL_MESSAGE_SLOT) or "").strip()
    facts = "; ".join(f"{name}={value}" for name, value in sorted(clean_slots.items()))
    prefix = f"Original request: {recovered_original}\n" if recovered_original else ""
    return (
        f"{prefix}User-provided facts: {facts}.\n"
        "Question: Under currently effective Vietnamese traffic law, what penalty or legal consequence applies to this case?"
    )


def _public_slots(slots: dict[str, str]) -> dict[str, str]:
    return {name: value for name, value in slots.items() if not name.startswith("__")}


def _decision_for_intent(
    *,
    catalog: IntentCatalog,
    intent: Intent,
    collected: dict[str, str],
    source_message_id: str,
    slot_values: tuple[ClarificationSlotValue, ...],
    round_count: int,
    max_rounds: int,
    original_message: str = "",
) -> ClarificationDecision:
    public_collected = _public_slots(collected)
    missing = [slot for slot in intent.slot_order if slot in intent.required_slots and slot not in public_collected]
    if not missing or round_count > max_rounds:
        return ClarificationDecision(
            type=ClarificationDecisionType.READY,
            intent=intent.name,
            resolved_query=build_resolved_query(intent=intent, slots=collected, original_message=original_message),
            slots=dict(public_collected),
            slot_values=slot_values,
            catalog_version=catalog.version,
            round_count=round_count,
            reason_code="ready" if not missing else "max_rounds_conditional",
        )
    current = missing[0]
    slot = intent.slots[current]
    return ClarificationDecision(
        type=ClarificationDecisionType.NEEDS_CLARIFICATION,
        intent=intent.name,
        missing_slot=current,
        question=slot.question,
        choices=tuple(ClarificationChoice(value=choice.value, label=choice.label) for choice in slot.choices),
        slots=dict(public_collected),
        slot_values=slot_values,
        catalog_version=catalog.version,
        round_count=round_count,
        reason_code="missing_required_slot",
    )


def _choice_matches(choice: Choice, normalized_text: str) -> bool:
    candidates = (choice.value, choice.label, *choice.aliases)
    return any(normalize_text(candidate) in normalized_text for candidate in candidates)


def _first_number(normalized_text: str) -> float | None:
    match = re.search(r"(?<!\d)(\d+(?:[\.,]\d+)?)(?!\d)", normalized_text)
    if not match:
        return None
    return float(match.group(1).replace(",", "."))
