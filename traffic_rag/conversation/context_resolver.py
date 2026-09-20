"""Deterministic RF12 follow-up resolver."""

from __future__ import annotations

import re
import unicodedata

from .schema import ConversationState, FollowupResolution


FOLLOWUP_HINTS = (
    "khoan do",
    "diem do",
    "dieu do",
    "hanh vi do",
    "quy dinh tren",
    "quy dinh do",
    "muc phat do",
    "con hieu luc khong",
    "vay thi sao",
    "con xe may thi sao",
    "con oto thi sao",
    "con o to thi sao",
    "ap dung cho xe gi",
    "hanh vi thu hai",
)

DIRECT_SMALLTALK_NORMALIZED = {
    "cam on",
    "xin chao",
    "chao",
    "ok",
    "oke",
    "thanks",
    "thank you",
}


def normalize_text(value: str) -> str:
    value = unicodedata.normalize("NFD", str(value or "").casefold()).replace("\u0111", "d")
    value = "".join(ch for ch in value if unicodedata.category(ch) != "Mn")
    value = re.sub(r"[^a-z0-9]+", " ", value)
    return " ".join(value.split())


def _matched_hints(message: str) -> tuple[str, ...]:
    normalized = normalize_text(message)
    return tuple(hint for hint in FOLLOWUP_HINTS if hint in normalized)


def is_direct_smalltalk_like(message: str) -> bool:
    normalized = normalize_text(message)
    if normalized in DIRECT_SMALLTALK_NORMALIZED:
        return True
    polite_suffixes = {"a", "ah", "nha", "nhe", "nhi", "ban", "ban nhe", "ban nha"}
    return any(
        normalized.startswith(f"{greeting} ")
        and normalized[len(greeting) + 1 :] in polite_suffixes
        for greeting in DIRECT_SMALLTALK_NORMALIZED
    )


def resolve_followup(message: str, state: ConversationState) -> FollowupResolution:
    if is_direct_smalltalk_like(message):
        return FollowupResolution(
            is_followup=False,
            resolved=False,
            needs_clarification=False,
            reason="direct_intake_skip",
        )
    hints = _matched_hints(message)
    if not hints:
        return FollowupResolution(
            is_followup=False,
            resolved=False,
            needs_clarification=False,
            reason="no_followup_hint",
        )
    if state.last_legal_seed is None:
        return FollowupResolution(
            is_followup=True,
            resolved=False,
            needs_clarification=True,
            reason="missing_same_conversation_legal_context",
            matched_hints=hints,
        )
    return FollowupResolution(
        is_followup=True,
        resolved=True,
        needs_clarification=False,
        reason="resolved_from_same_conversation_seed",
        seed=state.last_legal_seed,
        matched_hints=hints,
    )
