"""Reviewed evidence contracts for vehicle-dependent legal answers.

This is deliberately a small allow-list, not a rule engine for all traffic
law.  A profile may force a retrieval target and make a branch citation
mandatory only when its facts are sufficiently specific.
"""
from __future__ import annotations

from dataclasses import dataclass
import re
from typing import Literal

from traffic_corpus.chunking.bm25 import strip_vietnamese_accents


@dataclass(frozen=True)
class LegalEvidenceProfile:
    profile_id: str
    intent: str
    vehicle_type: str | None
    target_chunk_ids: tuple[str, ...]
    required_slots: tuple[str, ...] = ()
    query_terms: tuple[str, ...] = ()
    minimum_speed_excess_kmh: float | None = None
    minimum_alcohol_value: float | None = None


@dataclass(frozen=True)
class ApplicabilityRule:
    """A legally reviewed applicability decision for one RF15 axis pair."""
    intent: str
    vehicle_type: str
    disposition: Literal["applicable", "not_applicable"]
    reason_code: str
    review_version: str = "rf15-applicability-v1"


PROFILES: tuple[LegalEvidenceProfile, ...] = (
    LegalEvidenceProfile("traffic_light_car", "traffic_light_violation", "car", ("ND-168-2024::dieu_6::khoan_9::diem_b::0130",), ("vehicle_type",)),
    LegalEvidenceProfile("traffic_light_motorcycle", "traffic_light_violation", "motorcycle", ("ND-168-2024::dieu_7::khoan_7::diem_c::0196",), ("vehicle_type",)),
    LegalEvidenceProfile("traffic_light_specialized", "traffic_light_violation", "specialized", ("ND-168-2024::dieu_8::khoan_7::diem_c::0259",), ("vehicle_type",)),
    LegalEvidenceProfile("traffic_light_bicycle", "traffic_light_violation", "bicycle", ("ND-168-2024::dieu_9::khoan_2::diem_dd::0291",), ("vehicle_type",)),
    LegalEvidenceProfile("no_driver_license_car", "no_driver_license", "car", ("ND-168-2024::dieu_18::khoan_8::diem_b::0457",), ("vehicle_type",)),
    LegalEvidenceProfile("no_driver_license_motorcycle", "no_driver_license", "motorcycle", ("ND-168-2024::dieu_18::khoan_5::diem_a::0448",), ("vehicle_type",)),
    LegalEvidenceProfile("speeding_motorcycle_over_20", "speeding", "motorcycle", ("ND-168-2024::dieu_7::khoan_8::diem_a::0199",), ("vehicle_type", "speed_excess_kmh"), minimum_speed_excess_kmh=20.0),
    LegalEvidenceProfile("speeding_car_10_20", "speeding", "car", ("ND-168-2024::dieu_6::khoan_5::diem_dd::0109",), ("vehicle_type", "speed_excess_kmh"), minimum_speed_excess_kmh=10.0),
    LegalEvidenceProfile("alcohol_car_high", "alcohol_violation", "car", ("ND-168-2024::dieu_6::khoan_11::diem_a::0135",), ("vehicle_type", "alcohol_value", "alcohol_unit"), query_terms=("mg/l",), minimum_alcohol_value=0.4),
    # A user may describe the highest alcohol band qualitatively.  This profile
    # only selects the evidence; answer generation must still state that an
    # exact sanction depends on the measured value and unit when omitted.
    LegalEvidenceProfile("alcohol_car_high_described", "alcohol_violation", "car", ("ND-168-2024::dieu_6::khoan_11::diem_a::0135",), ("vehicle_type", "alcohol_value", "alcohol_unit"), query_terms=("cao",)),
    LegalEvidenceProfile("helmet_motorcycle", "helmet_violation", "motorcycle", ("ND-168-2024::dieu_7::khoan_2::diem_h::0168",), ("vehicle_type",)),
    LegalEvidenceProfile("turn_signal_motorcycle", "missing_turn_signal_penalty", "motorcycle", ("ND-168-2024::dieu_7::khoan_3::diem_a::0171",), ("vehicle_type",)),
    LegalEvidenceProfile("over_passenger_motorcycle", "over_passenger_limit", "motorcycle", ("ND-168-2024::dieu_7::khoan_3::diem_b::0172",), ("vehicle_type",)),
    LegalEvidenceProfile("expressway_motorcycle", "enter_expressway", "motorcycle", ("ND-168-2024::dieu_7::khoan_7::diem_b::0195",), ("vehicle_type",)),
    LegalEvidenceProfile("wrong_way_motorcycle", "wrong_way", "motorcycle", ("ND-168-2024::dieu_7::khoan_7::diem_a::0194",), ("vehicle_type",)),
    LegalEvidenceProfile("wrong_lane_car", "wrong_lane_change", "car", ("ND-168-2024::dieu_6::khoan_2::diem_a::0074",), ("vehicle_type",)),
    LegalEvidenceProfile("stopping_car", "stopping_parking", "car", ("ND-168-2024::dieu_6::khoan_2::diem_d::0077",), ("vehicle_type",)),
    LegalEvidenceProfile("modification_car", "modification_declaration", "car", ("ND-168-2024::dieu_32::khoan_2::diem_b::0652",), ("vehicle_type",)),
    LegalEvidenceProfile("one_wheel_motorcycle", "vehicle_law", "motorcycle", ("ND-168-2024::dieu_7::khoan_11::diem_b::0214",), ("vehicle_type",), ("mot banh|boc dau",)),
    LegalEvidenceProfile("weaving_motorcycle", "vehicle_law", "motorcycle", ("ND-168-2024::dieu_7::khoan_9::diem_a::0201",), ("vehicle_type",), ("lang lach|danh vong",)),
)

# Deliberately explicit: absence of a row is unsupported scope, never a claim
# that a legal action does not apply. The current role is the driver/operator;
# passenger and specialist role variants need their own reviewed rows.
APPLICABILITY_RULES: tuple[ApplicabilityRule, ...] = (
    ApplicabilityRule("traffic_light_violation", "car", "applicable", "reviewed_driver_traffic_light"),
    ApplicabilityRule("traffic_light_violation", "motorcycle", "applicable", "reviewed_driver_traffic_light"),
    ApplicabilityRule("traffic_light_violation", "specialized", "applicable", "reviewed_driver_traffic_light"),
    ApplicabilityRule("traffic_light_violation", "bicycle", "applicable", "reviewed_driver_traffic_light"),
    ApplicabilityRule("helmet_violation", "car", "not_applicable", "reviewed_driver_car_helmet_outside_profile"),
    ApplicabilityRule("helmet_violation", "motorcycle", "applicable", "reviewed_driver_motorcycle_helmet"),
    ApplicabilityRule("over_passenger_limit", "motorcycle", "applicable", "reviewed_driver_motorcycle_passenger"),
    ApplicabilityRule("speeding", "motorcycle", "applicable", "reviewed_motorcycle_speed_band"),
    ApplicabilityRule("speeding", "car", "applicable", "reviewed_car_speed_band"),
    ApplicabilityRule("alcohol_violation", "car", "applicable", "reviewed_car_alcohol_band"),
    ApplicabilityRule("no_driver_license", "car", "applicable", "reviewed_car_license"),
    ApplicabilityRule("no_driver_license", "motorcycle", "applicable", "reviewed_motorcycle_license"),
    ApplicabilityRule("missing_turn_signal_penalty", "motorcycle", "applicable", "reviewed_motorcycle_signal"),
    ApplicabilityRule("enter_expressway", "motorcycle", "applicable", "reviewed_motorcycle_expressway"),
    ApplicabilityRule("wrong_way", "motorcycle", "applicable", "reviewed_motorcycle_wrong_way"),
    ApplicabilityRule("wrong_lane_change", "car", "applicable", "reviewed_car_lane_change"),
    ApplicabilityRule("stopping_parking", "car", "applicable", "reviewed_car_stopping"),
    ApplicabilityRule("modification_declaration", "car", "applicable", "reviewed_car_modification"),
    ApplicabilityRule("vehicle_law", "motorcycle", "applicable", "reviewed_motorcycle_one_wheel"),
    ApplicabilityRule("vehicle_law", "motorcycle", "applicable", "reviewed_motorcycle_weaving"),
)


def applicability_for(*, intent: str | None, vehicle_type: str | None) -> Literal["applicable", "not_applicable", "unsupported_scope"]:
    rule = next((item for item in APPLICABILITY_RULES if item.intent == intent and item.vehicle_type == vehicle_type), None)
    return rule.disposition if rule else "unsupported_scope"


def profiles_for(*, intent: str | None, vehicle_type: str | None) -> tuple[LegalEvidenceProfile, ...]:
    return tuple(profile for profile in PROFILES if profile.intent == intent and profile.vehicle_type == vehicle_type)


def profile_intent_for_action(action: str) -> str | None:
    """Resolve a reviewed intent from one canonical issue action only.

    This deliberately does not inspect the original multi-action question: a
    red-light phrase in a sibling issue must never select the red-light profile
    for an excess-passenger leaf.
    """
    folded = strip_vietnamese_accents(action)
    if any(term in folded for term in ("den do", "den tin hieu", "khong chap hanh hieu lenh")):
        return "traffic_light_violation"
    if "cho qua so nguoi" in folded:
        return "over_passenger_limit"
    if any(term in folded for term in ("boc dau", "mot banh", "chay bang mot banh", "di mot banh", "di xe bang mot banh", "lang lach", "danh vong")):
        return "vehicle_law"
    if "mu bao hiem" in folded:
        return "helmet_violation"
    if any(term in folded for term in ("xi nhan", "bao re", "bao hieu khi chuyen huong")):
        return "missing_turn_signal_penalty"
    if any(
        term in folded
        for term in (
            "khong co giay phep lai xe",
            "chua co giay phep lai xe",
            "khong co gplx",
            "chua co gplx",
            "khong co bang lai",
            "chua co bang lai",
        )
    ):
        return "no_driver_license"
    if any(term in folded for term in ("vuot toc do", "qua toc do")):
        return "speeding"
    if "cai tao" in folded:
        return "modification_declaration"
    if any(term in folded for term in ("nong do con", "ruou", "bia")):
        return "alcohol_violation"
    if "di nguoc chieu" in folded:
        return "wrong_way"
    if "cao toc" in folded:
        return "enter_expressway"
    if "chuyen lan" in folded:
        return "wrong_lane_change"
    if any(term in folded for term in ("dung xe", "do xe")):
        return "stopping_parking"
    if "cai tao" in folded:
        return "modification_declaration"
    return None


def infer_profile_intent(query: str) -> str | None:
    return profile_intent_for_action(query)


def resolve_evidence_profile(intent: str | None, vehicle_type: str | None, query: str) -> LegalEvidenceProfile | None:
    resolved_intent = intent or infer_profile_intent(query)
    folded = strip_vietnamese_accents(query)
    for profile in PROFILES:
        if profile.intent != resolved_intent or profile.vehicle_type != vehicle_type:
            continue
        # A term may describe a reviewed synonym group using ``a|b``. Every
        # group is required, while any member inside a group may match. This
        # lets raw colloquial text ("boc dau") and the canonical action
        # ("chay bang mot banh") resolve to the same reviewed evidence without
        # weakening unrelated profiles.
        if profile.query_terms and not all(
            any(option in folded for option in term.split("|"))
            for term in profile.query_terms
        ):
            continue
        if profile.minimum_speed_excess_kmh is not None:
            match = re.search(r"(?:vuot|qua)\s+toc do\s+(\d+(?:[,.]\d+)?)", folded)
            if not match or float(match.group(1).replace(",", ".")) <= profile.minimum_speed_excess_kmh:
                continue
        if profile.minimum_alcohol_value is not None:
            match = re.search(r"(?:nong do con|con)\s*(\d+(?:[,.]\d+)?)", folded)
            if not match or float(match.group(1).replace(",", ".")) <= profile.minimum_alcohol_value:
                continue
        return profile
    return None


def profile_by_id(profile_id: str | None) -> LegalEvidenceProfile | None:
    return next((profile for profile in PROFILES if profile.profile_id == profile_id), None)


def matching_profile_citations(profile_id: str | None, citations: tuple[str, ...] | list[str]) -> tuple[str, ...]:
    """Return active-build ids that match a reviewed legal location.

    The trailing sequence is regenerated with each corpus build, so evidence
    contracts compare document/article/clause/point and preserve the concrete
    id emitted by the active release.
    """
    profile = profile_by_id(profile_id)
    if profile is None:
        return ()
    target_locations = {value.rsplit("::", 1)[0] for value in profile.target_chunk_ids}
    return tuple(
        citation
        for citation in citations
        if citation.rsplit("::", 1)[0] in target_locations
    )


def target_chunk_ids_for(intent: str | None, vehicle_type: str | None, query: str) -> tuple[str, ...]:
    profile = resolve_evidence_profile(intent, vehicle_type, query)
    return profile.target_chunk_ids if profile else ()


def profile_citation_issue(profile_id: str | None, citations: list[str]) -> str | None:
    profile = profile_by_id(profile_id)
    if profile is None:
        return None
    # The final numeric suffix is assigned by a particular corpus build.  The
    # legal hierarchy before it (document/article/clause/point) is stable and
    # is the reviewed identity that must match across corpus rebuilds.
    if not matching_profile_citations(profile_id, citations):
        return "branch_wrong_evidence_profile"
    return None
