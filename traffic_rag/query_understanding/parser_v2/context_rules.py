"""Actor, vehicle, polarity, condition and temporal context rules."""

from __future__ import annotations

import re

from .intent_rules import IntentCandidate
from .normalize import NormalizedText
from .schema import Assertion, AssertionEvidenceV2, Intent, ProvenancedValueV2, SourceSpan
from .segmenter import Segment


_VEHICLES: tuple[tuple[str, str], ...] = (
    (r"\b(?:xe may|mo to|xe gan may)\b", "motorcycle"),
    (r"\b(?:o to|oto|xe con)\b", "car"),
    (r"\bxe tai\b", "truck"),
    (r"\bxe dap\b", "bicycle"),
    (r"\bxe chuyen dung\b", "specialized_vehicle"),
)
_ACTOR_PATTERNS: dict[str, str] = {
    "passenger": r"\b(?:nguoi ngoi sau|hanh khach|nguoi duoc cho)\b",
    "owner": r"\b(?:chu xe|toi la chu)\b",
    "pedestrian": r"\bnguoi di bo\b",
    "driver": r"\b(?:toi|minh|em|anh|chi|nguoi lai|tai xe|nguoi dieu khien)\b",
}
_EXPLICIT_SUBJECT = re.compile("|".join(_ACTOR_PATTERNS.values()))
_SUBJECT_IDENTITIES: tuple[tuple[str, str], ...] = (
    (r"\btoi\b", "toi"),
    (r"\bminh\b", "minh"),
    (r"\bem\b", "em"),
    (r"\banh\b", "anh"),
    (r"\bchi\b", "chi"),
    (r"\bnguoi ngoi sau\b", "passenger"),
    (r"\bhanh khach\b", "passenger"),
    (r"\bchu xe\b", "owner"),
    (r"\bnguoi di bo\b", "pedestrian"),
    (r"\bnguoi lai\b", "driver"),
    (r"\btai xe\b", "driver"),
    (r"\bnguoi dieu khien\b", "driver"),
)


def detect_vehicles(segment: Segment) -> tuple[str, ...]:
    matches = [(match.start(), canonical) for pattern, canonical in _VEHICLES if (match := re.search(pattern, segment.text))]
    return tuple(dict.fromkeys(canonical for _, canonical in sorted(matches)))


def detect_actors(segment: Segment, intent: Intent) -> tuple[str, ...]:
    text = segment.text
    actors: list[str] = []
    if re.search(r"\b(?:nguoi ngoi sau|hanh khach|nguoi duoc cho)\b", text):
        actors.append("passenger")
    if re.search(r"\b(?:chu xe|toi la chu)\b", text):
        actors.append("owner")
    if re.search(r"\bnguoi di bo\b", text) or intent == Intent.PEDESTRIAN:
        actors.append("pedestrian")
    if re.search(_ACTOR_PATTERNS["driver"], text):
        actors.append("driver")
    if not actors and intent not in {Intent.PRIORITY_VEHICLES, Intent.LEGAL_RULE}:
        actors.append("driver")
    return tuple(dict.fromkeys(actors))


def has_explicit_subject(segment: Segment) -> bool:
    """Whether this clause names an actor rather than continuing its subject."""

    return _EXPLICIT_SUBJECT.search(segment.text) is not None


def explicit_subject_identity(segment: Segment) -> str | None:
    """Return a conservative identity for an explicitly named clause subject."""

    for pattern, identity in _SUBJECT_IDENTITIES:
        if re.search(pattern, segment.text):
            return identity
    return None


def _quoted_span(source: str, span: SourceSpan) -> SourceSpan | None:
    pairs = (("\"", "\""), ("'", "'"), ("“", "”"), ("‘", "’"))
    for opener, closer in pairs:
        cursor = 0
        while True:
            left = source.find(opener, cursor)
            if left < 0:
                break
            right = source.find(closer, left + 1)
            if right < 0:
                break
            if left < span.start and span.end <= right + len(closer):
                return SourceSpan.from_text(source, left, right + len(closer))
            cursor = right + 1
    return None


def classify_assertion_evidence(
    normalized: NormalizedText, segment: Segment, candidate: IntentCandidate
) -> AssertionEvidenceV2:
    trigger_span = normalized.original_span(candidate.normalized_start, candidate.normalized_end)
    quoted_span = _quoted_span(normalized.original, trigger_span)
    if quoted_span:
        return AssertionEvidenceV2(assertion=Assertion.QUOTED, source_span=quoted_span)
    before_start = max(segment.normalized_start, candidate.normalized_start - 28)
    before = normalized.text[before_start : candidate.normalized_start]
    whole = segment.text
    rule_question = re.search(
        r"\b(?:quy dinh|quy tac|co duoc|co bi phat|muc phat|phat the nao|ap dung muc nao|la gi|nhu the nao|ra sao|bao lau|o dau|(?:phai|can)\s+(?:\w+\s+){0,3}gi)\b",
        whole,
    )
    first_person_actor = re.search(r"\b(?:toi|minh|em|anh|chi)\b", whole)
    hypothetical = re.search(r"\b(?:neu|gia su|gia nhu|truong hop neu)\b", whole)
    is_third_person_conditional_rule = bool(
        hypothetical
        and hypothetical.group(0) == "neu"
        and rule_question is not None
        and first_person_actor is None
    )
    if hypothetical and not is_third_person_conditional_rule:
        return AssertionEvidenceV2(
            assertion=Assertion.HYPOTHETICAL,
            source_span=normalized.original_span(
                segment.normalized_start + hypothetical.start(), segment.normalized_start + hypothetical.end()
            ),
        )
    denied = re.search(r"\b(?:khong|chua|chang)(?:\s+co)?\s*$", before)
    if not candidate.negated_surface_is_offense and denied:
        denied_end = before_start + denied.end()
        while denied_end > before_start and normalized.text[denied_end - 1].isspace():
            denied_end -= 1
        return AssertionEvidenceV2(
            assertion=Assertion.DENIED,
            source_span=normalized.original_span(before_start + denied.start(), denied_end),
        )
    if rule_question and (
        is_third_person_conditional_rule
        or not re.search(r"\b(?:toi|minh|em|anh|chi|tai xe|nguoi dieu khien)\b", whole)
    ):
        return AssertionEvidenceV2(
            assertion=Assertion.RULE_QUESTION,
            source_span=normalized.original_span(
                segment.normalized_start + rule_question.start(), segment.normalized_start + rule_question.end()
            ),
        )
    return AssertionEvidenceV2(assertion=Assertion.OCCURRED, source_span=trigger_span)


def classify_assertion(normalized: NormalizedText, segment: Segment, candidate: IntentCandidate) -> Assertion:
    """Compatibility wrapper for callers interested only in assertion state."""

    return classify_assertion_evidence(normalized, segment, candidate).assertion


def detect_conditions(segment: Segment) -> tuple[str, ...]:
    conditions: list[str] = []
    if "den do" in segment.text or "tin hieu do" in segment.text:
        conditions.append("red_signal")
    if "duong cao toc" in segment.text or "cao toc" in segment.text:
        conditions.append("expressway")
    return tuple(conditions)


def detect_exceptions(segment: Segment) -> tuple[str, ...]:
    result: list[str] = []
    if re.search(r"\b(?:tru|ngoai tru|truong hop)\b", segment.text):
        result.append(segment.text)
    if "bien cho phep re phai" in segment.text:
        result.append("right_turn_permitted_by_sign")
    return tuple(result)


def detect_time_context(segment: Segment) -> tuple[str, ...]:
    result: list[str] = []
    for pattern in (r"\btruoc\s+(?:nam\s+)?20\d{2}\b", r"\bsau\s+(?:nam\s+)?20\d{2}\b", r"\b(?:hien nay|bay gio)\b"):
        result.extend(match.group(0) for match in re.finditer(pattern, segment.text))
    return tuple(result)


_VEHICLE_PATTERNS = {canonical: pattern for pattern, canonical in _VEHICLES}
_CONDITION_PATTERNS: dict[str, str] = {
    "red_signal": r"\b(?:den do|tin hieu do)\b",
    "expressway": r"\b(?:duong cao toc|cao toc)\b",
}
_EXCEPTION_PATTERNS: dict[str, str] = {
    "right_turn_permitted_by_sign": r"\bbien cho phep re phai\b",
}


def extract_context_provenance(
    normalized: NormalizedText,
    segment: Segment,
    *,
    actors: tuple[str, ...],
    vehicles: tuple[str, ...],
    conditions: tuple[str, ...],
    exceptions: tuple[str, ...],
    time_context: tuple[str, ...],
) -> tuple[
    tuple[ProvenancedValueV2, ...],
    tuple[ProvenancedValueV2, ...],
    tuple[ProvenancedValueV2, ...],
    tuple[ProvenancedValueV2, ...],
    tuple[ProvenancedValueV2, ...],
]:
    """Attach source evidence while preserving the legacy tuple-of-string fields."""

    def source_for(value: str, pattern: str | None = None) -> SourceSpan:
        if value == segment.text:
            return segment.source_span
        match = re.search(pattern or re.escape(value), segment.text)
        if match:
            return normalized.original_span(
                segment.normalized_start + match.start(), segment.normalized_start + match.end()
            )
        # Inferred values (for example the default driver) remain traceable to
        # the clause from which they were inferred.
        return segment.source_span

    def values(items: tuple[str, ...], patterns: dict[str, str]) -> tuple[ProvenancedValueV2, ...]:
        return tuple(ProvenancedValueV2(value=item, source_span=source_for(item, patterns.get(item))) for item in items)

    return (
        values(actors, _ACTOR_PATTERNS),
        values(vehicles, _VEHICLE_PATTERNS),
        values(conditions, _CONDITION_PATTERNS),
        values(exceptions, _EXCEPTION_PATTERNS),
        tuple(ProvenancedValueV2(value=item, source_span=source_for(item)) for item in time_context),
    )
