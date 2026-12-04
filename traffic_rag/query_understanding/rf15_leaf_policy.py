"""Deterministic RF15 leaf disposition policy.

This module is intentionally independent from retrieval and providers.  It
turns a reviewed action/vehicle combination into one of the RF15 dispositions
before a leaf can be executed.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Literal
from .rf15_schema import TrafficSituation

from .legal_evidence_profiles import (
    applicability_for,
    profiles_for,
    resolve_evidence_profile,
)

LeafDisposition = Literal["answer", "clarify", "not_applicable", "unsupported_scope"]


@dataclass(frozen=True)
class LeafPolicyDecision:
    disposition: LeafDisposition
    evidence_profile_id: str | None = None
    missing_slots: tuple[str, ...] = ()
    clarification_key: str | None = None
    reason_code: str = ""


def resolve_leaf_policy(*, intent: str | None, vehicle_type: str | None, query: str, situation: TrafficSituation | None = None) -> LeafPolicyDecision:
    """Resolve a leaf without inferring law from a neighbouring profile."""
    applicability = applicability_for(intent=intent, vehicle_type=vehicle_type)
    if applicability == "not_applicable":
        return LeafPolicyDecision("not_applicable", reason_code="reviewed_not_applicable")
    if applicability == "unsupported_scope":
        return LeafPolicyDecision("unsupported_scope", reason_code="unreviewed_applicability")

    profile = resolve_evidence_profile(intent, vehicle_type, query, situation=situation)
    if profile is not None:
        return LeafPolicyDecision("answer", evidence_profile_id=profile.profile_id, reason_code="reviewed_profile_selected")

    candidates = profiles_for(intent=intent, vehicle_type=vehicle_type)
    if not candidates:
        return LeafPolicyDecision("unsupported_scope", reason_code="reviewed_profile_absent")
    missing = _first_missing_material_slots(candidates, query, situation=situation)
    if missing:
        slot = missing[0]
        return LeafPolicyDecision(
            "clarify",
            missing_slots=missing,
            clarification_key=f"rf15.{intent}.{slot}",
            reason_code="reviewed_material_slot_missing",
        )
    # Facts were supplied but did not select a reviewed band.  Do not use a
    # nearby profile to manufacture an answer.
    return LeafPolicyDecision("unsupported_scope", reason_code="no_reviewed_profile_for_supplied_facts")


def _first_missing_material_slots(profiles: tuple[object, ...], query: str, *, situation: TrafficSituation | None = None) -> tuple[str, ...]:
    # Each profile owns its requirements. A union would ask unrelated facts;
    # choose a deterministic first profile order and ask its first missing slot.
    for profile in profiles:
        if getattr(profile, "minimum_speed_excess_kmh", None) is not None:
            if situation is not None:
                has_speed = situation.has_speed_excess or _has_speed_excess(query)
            else:
                has_speed = _has_speed_excess(query)
            if not has_speed:
                return ("speed_excess_kmh",)
        if getattr(profile, "minimum_alcohol_value", None) is not None:
            has_alcohol = (
                (situation is not None and situation.alcohol_value is not None)
                or _has_alcohol_value(query)
            )
            if not has_alcohol:
                return ("alcohol_value", "alcohol_unit")
    return ()


def _has_speed_excess(query: str) -> bool:
    import re
    from traffic_corpus.chunking.bm25 import strip_vietnamese_accents

    folded = strip_vietnamese_accents(query)
    return re.search(
        r"(?:vuot|qua)\s+toc do(?:\s+quy dinh)?\s+(?:tren|tu)?\s*\d+(?:[,.]\d+)?|toc do quy dinh\s+(?:tren|tu)?\s*\d+(?:[,.]\d+)?",
        folded,
    ) is not None


def _has_alcohol_value(query: str) -> bool:
    import re
    from traffic_corpus.chunking.bm25 import strip_vietnamese_accents

    folded = strip_vietnamese_accents(query)
    return (
        re.search(r"(?:nong do con|con)\s*\d+(?:[,.]\d+)?", folded) is not None
        or re.search(
            r"\d+(?:[,.]\d+)?\s*(?:mg|miligam)\s*/\s*(?:100\s*(?:ml|mililit)|(?:1\s*)?(?:l|lit))",
            folded,
        ) is not None
        or (
            "nong do con" in folded
            and re.search(r"(?:vuot(?:\s+qua)?|duoi|tren|tu|den)\s*\d+(?:[,.]\d+)?", folded) is not None
        )
    )
