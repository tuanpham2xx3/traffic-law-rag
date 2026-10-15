"""Registry-driven intent candidate extraction."""

from __future__ import annotations

from dataclasses import dataclass
import re

from .schema import Intent
from .segmenter import Segment


@dataclass(frozen=True, slots=True)
class IntentRule:
    intent: Intent
    patterns: tuple[re.Pattern[str], ...]
    confidence: float
    reason_code: str
    negated_surface_is_offense: bool = False


@dataclass(frozen=True, slots=True)
class IntentCandidate:
    intent: Intent
    normalized_start: int
    normalized_end: int
    confidence: float
    reason_code: str
    negated_surface_is_offense: bool


def _patterns(*values: str) -> tuple[re.Pattern[str], ...]:
    return tuple(re.compile(value) for value in values)


INTENT_RULES: tuple[IntentRule, ...] = (
    IntentRule(Intent.SPEEDING, _patterns(r"\b(?:qua|vuot)\s+(?:toc do|toc)\b", r"\bchay\s+\d+(?:[,.]\d+)?\s*km\s*/?\s*h\b"), 0.96, "intent:speed"),
    IntentRule(Intent.ALCOHOL, _patterns(r"\bnong do con\b", r"\b\d+(?:[,.]\d+)?\s*mg\s*/", r"\b(?:uong|dung)\s+\d+\s*(?:lon|chai|coc)\s*(?:bia|ruou)\b"), 0.97, "intent:alcohol"),
    IntentRule(Intent.RED_LIGHT, _patterns(r"\bvuot\s+(?:den do|tin hieu do)\b", r"\bkhong chap hanh.{0,25}(?:den|tin hieu)\b"), 0.97, "intent:red_light"),
    IntentRule(Intent.HELMET, _patterns(r"\bkhong\s+(?:doi|co)\s+mu(?: bao hiem)?\b"), 0.96, "intent:helmet", True),
    IntentRule(Intent.PASSENGER_LIMIT, _patterns(r"\bcho\s+(?:qua\s+)?(?:\d+|hai|ba|bon|nam|sau)\s+(?:nguoi|khach)\b"), 0.94, "intent:passenger"),
    IntentRule(Intent.DRIVER_LICENSE, _patterns(r"\b(?:khong|chua)\s+co\s+(?:gplx|bang lai|giay phep lai xe)\b", r"\bmat\s+(?:gplx|bang lai)\b", r"\b(?:gplx|bang lai|giay phep lai xe)\s+(?:da\s+)?het\s+han\b"), 0.96, "intent:license", True),
    IntentRule(Intent.WRONG_WAY, _patterns(r"\bdi\s+nguoc\s+chieu\b"), 0.95, "intent:wrong_way"),
    IntentRule(Intent.TURN_SIGNAL, _patterns(r"\bkhong\s+(?:bat\s+)?(?:xi nhan|bao tin hieu)\b"), 0.95, "intent:turn_signal", True),
    IntentRule(Intent.EXPRESSWAY, _patterns(r"\b(?:vao|di tren|di vao).{0,15}\bcao toc\b", r"\bcao toc.{0,25}(?:cam|co duoc)\b"), 0.92, "intent:expressway"),
    IntentRule(Intent.VEHICLE_INSPECTION, _patterns(r"\b(?:dang kiem|kiem dinh(?!\s+khi thai))\b"), 0.91, "intent:inspection"),
    IntentRule(Intent.EMISSIONS_INSPECTION, _patterns(r"\b(?:kiem dinh\s+)?khi thai\b"), 0.96, "intent:emissions"),
    IntentRule(Intent.PRIORITY_VEHICLES, _patterns(r"\bxe\s+uu\s+tien\b"), 0.95, "intent:priority"),
    IntentRule(Intent.PEDESTRIAN, _patterns(r"\bnguoi\s+di\s+bo.{0,20}(?:qua|sang)\s+duong\b"), 0.94, "intent:pedestrian"),
    IntentRule(Intent.OWNERSHIP_TRANSFER, _patterns(r"\b(?:ban xe|chuyen quyen so huu).{0,35}(?:dang ky|bien so|thu hoi)\b"), 0.92, "intent:ownership"),
)


def detect_intents(segment: Segment) -> tuple[IntentCandidate, ...]:
    candidates: list[IntentCandidate] = []
    seen: set[Intent] = set()
    for rule in INTENT_RULES:
        best: re.Match[str] | None = None
        for pattern in rule.patterns:
            match = pattern.search(segment.text)
            if match and (best is None or match.start() < best.start()):
                best = match
        if best is None or rule.intent in seen:
            continue
        seen.add(rule.intent)
        candidates.append(
            IntentCandidate(
                intent=rule.intent,
                normalized_start=segment.normalized_start + best.start(),
                normalized_end=segment.normalized_start + best.end(),
                confidence=rule.confidence,
                reason_code=rule.reason_code,
                negated_surface_is_offense=rule.negated_surface_is_offense,
            )
        )
    return tuple(sorted(candidates, key=lambda item: item.normalized_start))
