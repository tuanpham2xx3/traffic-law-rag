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
from .rf15_schema import TrafficSituation
from .parser_v2.schema import Intent


@dataclass(frozen=True)
class LegalEvidenceProfile:
    profile_id: str
    intent: str
    vehicle_type: str | None
    target_chunk_ids: tuple[str, ...]
    required_slots: tuple[str, ...] = ()
    query_terms: tuple[str, ...] = ()
    minimum_speed_excess_kmh: float | None = None
    maximum_speed_excess_kmh: float | None = None
    minimum_speed_excess_inclusive: bool = False
    requires_speed_interval: bool = False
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
    LegalEvidenceProfile("traffic_light_car", "traffic_light_violation", "car", ("ND-168-2024::dieu_6::khoan_9::diem_b::0112",), ("vehicle_type",)),
    LegalEvidenceProfile("traffic_light_motorcycle", "traffic_light_violation", "motorcycle", ("ND-168-2024::dieu_7::khoan_7::diem_c::0164",), ("vehicle_type",)),
    LegalEvidenceProfile("traffic_light_specialized", "traffic_light_violation", "specialized", ("ND-168-2024::dieu_8::khoan_7::diem_c::0218",), ("vehicle_type",)),
    LegalEvidenceProfile("traffic_light_bicycle", "traffic_light_violation", "bicycle", ("ND-168-2024::dieu_9::khoan_2::diem_dd::0248",), ("vehicle_type",)),
    LegalEvidenceProfile("no_driver_license_car", "no_driver_license", "car", ("ND-168-2024::dieu_18::khoan_8::diem_b::0407",), ("vehicle_type",)),
    LegalEvidenceProfile("no_driver_license_motorcycle", "no_driver_license", "motorcycle", ("ND-168-2024::dieu_18::khoan_5::diem_a::0395",), ("vehicle_type",)),
    LegalEvidenceProfile("expired_license_car_under_one_year", "expired_driver_license", "car", ("ND-168-2024::dieu_18::khoan_8::diem_a::0456",), ("vehicle_type",)),
    LegalEvidenceProfile("rental_driver_license_conditions", "rental_driver_license", None, ("LAW-DUONGBO-2024::dieu_78::khoan_2::diem_a::0708",), ()),
    LegalEvidenceProfile("speeding_car_10_to_20", "speeding", "car", ("ND-168-2024::dieu_6::khoan_5::diem_dd::0109",), ("vehicle_type", "speed_excess_kmh"), minimum_speed_excess_kmh=10.0, maximum_speed_excess_kmh=20.0, minimum_speed_excess_inclusive=True, requires_speed_interval=True),
    LegalEvidenceProfile("speeding_car_over_20_to_35", "speeding", "car", ("ND-168-2024::dieu_6::khoan_6::diem_a::0121",), ("vehicle_type", "speed_excess_kmh"), minimum_speed_excess_kmh=20.0, maximum_speed_excess_kmh=35.0),
    LegalEvidenceProfile("speeding_motorcycle_over_20_points", "speeding", "motorcycle", ("ND-168-2024::dieu_7::khoan_8::diem_a::0167", "ND-168-2024::dieu_7::khoan_13::diem_b::0185"), ("vehicle_type", "speed_excess_kmh"), query_terms=("diem",), minimum_speed_excess_kmh=20.0),
    LegalEvidenceProfile("speeding_motorcycle_over_20", "speeding", "motorcycle", ("ND-168-2024::dieu_7::khoan_8::diem_a::0167",), ("vehicle_type", "speed_excess_kmh"), minimum_speed_excess_kmh=20.0),
    LegalEvidenceProfile(
        "alcohol_car_low_high_comparison",
        "alcohol_violation",
        "car",
        (
            "LAW-TTATGTDB-2024-P1::dieu_9::khoan_2::0068",
            "ND-168-2024::dieu_6::khoan_6::diem_c::0123",
            "ND-168-2024::dieu_6::khoan_11::diem_a::0135",
        ),
        ("vehicle_type",),
        query_terms=("50", "80", "mau"),
    ),
    LegalEvidenceProfile(
        "alcohol_car_low_points",
        "alcohol_violation",
        "car",
        ("ND-168-2024::dieu_6::khoan_6::diem_c::0105", "ND-168-2024::dieu_6::khoan_16::diem_b::0125"),
        ("vehicle_type", "alcohol_value", "alcohol_unit"),
        query_terms=("diem",),
        minimum_alcohol_value=0.0,
    ),
    LegalEvidenceProfile(
        "alcohol_car_low",
        "alcohol_violation",
        "car",
        ("ND-168-2024::dieu_6::khoan_6::diem_c::0105",),
        ("vehicle_type", "alcohol_value", "alcohol_unit"),
        minimum_alcohol_value=0.0,
    ),
    LegalEvidenceProfile("alcohol_car_high", "alcohol_violation", "car", ("ND-168-2024::dieu_6::khoan_11::diem_a::0115",), ("vehicle_type", "alcohol_value", "alcohol_unit"), query_terms=("mg/l",), minimum_alcohol_value=0.4),
    LegalEvidenceProfile("alcohol_car_test_refusal", "alcohol_violation", "car", ("ND-168-2024::dieu_6::khoan_11::diem_b::0116",), ("vehicle_type",)),
    LegalEvidenceProfile("helmet_motorcycle", "helmet_violation", "motorcycle", ("ND-168-2024::dieu_7::khoan_2::diem_h::0142",), ("vehicle_type",)),
    LegalEvidenceProfile("turn_signal_motorcycle", "missing_turn_signal_penalty", "motorcycle", ("ND-168-2024::dieu_7::khoan_3::diem_a::0144",), ("vehicle_type",)),
    LegalEvidenceProfile("over_passenger_motorcycle", "over_passenger_limit", "motorcycle", ("ND-168-2024::dieu_7::khoan_3::diem_b::0145",), ("vehicle_type",)),
    LegalEvidenceProfile("expressway_motorcycle", "enter_expressway", "motorcycle", ("ND-168-2024::dieu_7::khoan_7::diem_b::0163",), ("vehicle_type",)),
    LegalEvidenceProfile("wrong_lane_car", "wrong_lane_change", "car", ("ND-168-2024::dieu_6::khoan_2::diem_a::0066",), ("vehicle_type",)),
    LegalEvidenceProfile("stopping_car", "stopping_parking", "car", ("ND-168-2024::dieu_6::khoan_2::diem_d::0069",), ("vehicle_type",)),
    LegalEvidenceProfile("modification_car", "modification_declaration", "car", ("ND-168-2024::dieu_32::khoan_2::diem_b::0583",), ("vehicle_type",)),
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
    ApplicabilityRule("expired_driver_license", "car", "applicable", "reviewed_car_expired_license"),
    ApplicabilityRule("rental_driver_license", "car", "applicable", "reviewed_rental_license_conditions"),
    ApplicabilityRule("missing_turn_signal_penalty", "motorcycle", "applicable", "reviewed_motorcycle_signal"),
    ApplicabilityRule("enter_expressway", "motorcycle", "applicable", "reviewed_motorcycle_expressway"),
    ApplicabilityRule("wrong_lane_change", "car", "applicable", "reviewed_car_lane_change"),
    ApplicabilityRule("stopping_parking", "car", "applicable", "reviewed_car_stopping"),
    ApplicabilityRule("modification_declaration", "car", "applicable", "reviewed_car_modification"),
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
    if any(term in folded for term in ("cho thue xe tu lai", "don vi cho thue xe", "nguoi thue")):
        return "rental_driver_license"
    if any(term in folded for term in ("den do", "den tin hieu", "khong chap hanh hieu lenh")):
        return "traffic_light_violation"
    if "cho qua so nguoi" in folded:
        return "over_passenger_limit"
    if "mu bao hiem" in folded:
        return "helmet_violation"
    if any(term in folded for term in ("xi nhan", "bao re", "bao hieu khi chuyen huong")):
        return "missing_turn_signal_penalty"
    if any(term in folded for term in ("giay phep lai xe", "gplx", "bang lai")):
        if "het han" in folded:
            return "expired_driver_license"
        return "no_driver_license"
    if any(term in folded for term in ("vuot toc do", "qua toc do")):
        return "speeding"
    if "cai tao" in folded:
        return "modification_declaration"
    if any(term in folded for term in ("nong do con", "ruou", "bia")):
        return "alcohol_violation"
    if "cao toc" in folded:
        return "enter_expressway"
    if "chuyen lan" in folded:
        return "wrong_lane_change"
    if any(term in folded for term in ("dung xe", "do xe")):
        return "stopping_parking"
    if "cai tao" in folded:
        return "modification_declaration"
    return None


V2_PROFILE_INTENTS: dict[Intent, str | None] = {
    Intent.SPEEDING: "speeding",
    Intent.ALCOHOL: "alcohol_violation",
    Intent.RED_LIGHT: "traffic_light_violation",
    Intent.HELMET: "helmet_violation",
    Intent.PASSENGER_LIMIT: "over_passenger_limit",
    Intent.DRIVER_LICENSE: "no_driver_license",
    Intent.TURN_SIGNAL: "missing_turn_signal_penalty",
    Intent.EXPRESSWAY: "enter_expressway",
    Intent.WRONG_WAY: None,
    Intent.VEHICLE_INSPECTION: None,
    Intent.EMISSIONS_INSPECTION: None,
    Intent.PRIORITY_VEHICLES: None,
    Intent.PEDESTRIAN: None,
    Intent.OWNERSHIP_TRANSFER: None,
    Intent.LEGAL_RULE: None,
    Intent.UNKNOWN: None,
}


def profile_intent_for_v2_intent(intent: Intent) -> str | None:
    """Map a typed parser intent without reverse-inferencing display text."""
    return V2_PROFILE_INTENTS[intent]


def infer_profile_intent(query: str) -> str | None:
    intent = profile_intent_for_action(query)
    if intent == "no_driver_license":
        # A raw question mentioning a licence is not an admission of driving
        # without one. Keep the canonical action mapping unchanged for leaves.
        folded = strip_vietnamese_accents(query)
        if not any(phrase in folded for phrase in (
            "khong co giay phep lai xe", "khong co gplx", "khong co bang lai",
            "chua co giay phep lai xe", "chua co gplx", "chua co bang lai",
        )):
            return None
    return intent


def _speed_profile_matches(profile: LegalEvidenceProfile, situation: TrafficSituation) -> bool:
    scalar = situation.speed_excess_kmh
    lower = situation.speed_excess_lower_kmh
    upper = situation.speed_excess_upper_kmh
    if profile.requires_speed_interval and (lower is None or upper is None):
        return False
    if profile.minimum_speed_excess_kmh is not None:
        minimum = profile.minimum_speed_excess_kmh
        minimum_ok = (
            scalar is not None and (
                scalar > minimum
                or (scalar == minimum and profile.minimum_speed_excess_inclusive)
            )
        ) or (
            lower is not None and (
                lower > minimum
                or (
                    lower == minimum
                    and (
                        situation.speed_excess_lower_inclusive is False
                        or profile.minimum_speed_excess_inclusive
                    )
                )
            )
        )
        if not minimum_ok:
            return False
    if profile.maximum_speed_excess_kmh is not None:
        maximum = profile.maximum_speed_excess_kmh
        maximum_ok = (
            scalar is not None and scalar <= maximum
        ) or (
            upper is not None and (
                upper < maximum
                or (upper == maximum and situation.speed_excess_upper_inclusive is not False)
            )
        )
        if not maximum_ok:
            return False
    return True


def resolve_evidence_profile(
    intent: str | None,
    vehicle_type: str | None,
    query: str,
    *,
    situation: TrafficSituation | None = None,
) -> LegalEvidenceProfile | None:
    resolved_intent = intent or infer_profile_intent(query)
    folded = strip_vietnamese_accents(query)
    if resolved_intent == "no_driver_license" and "het han" in folded:
        resolved_intent = "expired_driver_license"
    if resolved_intent == "rental_driver_license":
        return profile_by_id("rental_driver_license_conditions")
    if resolved_intent == "alcohol_violation" and vehicle_type == "car":
        comparison = profile_by_id("alcohol_car_low_high_comparison")
        if comparison and all(term in folded for term in comparison.query_terms):
            return comparison
        if re.search(r"(?:khong chap hanh(?:\s+yeu cau)?|tu choi)\s+(?:kiem tra|do)\s+(?:ve\s+)?nong do con", folded):
            return profile_by_id("alcohol_car_test_refusal")
        # Legal-threshold questions use comparative phrases and spelled-out
        # units; preserve strict boundaries rather than guessing a measurement.
        high_band = re.search(
            r"(?:vuot qua|vuot|tren)\s*(80(?:[,.]0+)?\s*(?:mg|miligam)\s*/\s*100\s*(?:ml|mililit)\s*mau|0[,.]4\s*(?:mg|miligam)\s*/\s*1?\s*(?:l|lit)\s*khi tho)\b",
            folded,
        )
        if high_band and not re.search(r"(?:chua|khong)\s*$", folded[:high_band.start()]):
            return profile_by_id("alcohol_car_high")
    if resolved_intent == "expired_driver_license" and vehicle_type == "car":
        if re.search(r"\bduoi\s+(?:0?1|mot)\s+nam\b", folded):
            return profile_by_id("expired_license_car_under_one_year")
        return None
    for profile in PROFILES:
        if profile.intent != resolved_intent or profile.vehicle_type != vehicle_type:
            continue
        if profile.profile_id == "alcohol_car_test_refusal":
            # Never let the absence of a measured value select this offense.
            continue
        if profile.query_terms and not all(term in folded for term in profile.query_terms):
            continue
        if profile.minimum_speed_excess_kmh is not None:
            if situation is not None:
                if not _speed_profile_matches(profile, situation):
                    continue
            else:
                match = re.search(r"(?:vuot|qua)\s+toc do\s+(\d+(?:[,.]\d+)?)", folded)
                if match:
                    if float(match.group(1).replace(",", ".")) <= profile.minimum_speed_excess_kmh:
                        continue
                else:
                    open_lower = re.search(
                        r"(?:vuot|qua)\s+toc do(?:\s+quy dinh)?\s+(?:tren|hon)\s+(\d+(?:[,.]\d+)?)\s*km\s*/?\s*h(?!\s*(?:den|toi|duoi|-))\b",
                        folded,
                    )
                    if (
                        not open_lower
                        or profile.maximum_speed_excess_kmh is not None
                        or float(open_lower.group(1).replace(",", ".")) < profile.minimum_speed_excess_kmh
                    ):
                        continue
        if profile.minimum_alcohol_value is not None:
            if profile.profile_id in {"alcohol_car_low", "alcohol_car_low_points"}:
                breath_val: float | None = None
                if situation is not None and situation.alcohol_unit == "breath_mg_l" and situation.alcohol_value is not None:
                    breath_val = situation.alcohol_value
                else:
                    breath_match = re.search(
                        r"(?P<val>\d+(?:[,.]\d+)?)\s*(?:mg|miligam)\s*/\s*(?:1\s*)?(?:l|lit)\b",
                        folded,
                    )
                    if breath_match and not re.search(
                        r"(?:duoi|chua\s+vuot(?:\s+qua)?|khong\s+vuot(?:\s+qua)?|vuot(?:\s+qua)?|tren|bang)\s*$",
                        folded[:breath_match.start()],
                    ):
                        breath_val = float(breath_match.group("val").replace(",", "."))
                if breath_val is None or breath_val <= 0.0 or breath_val > 0.25:
                    continue
            else:
                match = re.search(r"(?:nong do con|con)\s*(\d+(?:[,.]\d+)?)", folded)
                if not match or float(match.group(1).replace(",", ".")) <= profile.minimum_alcohol_value:
                    continue
        return profile
    return None


def profile_by_id(profile_id: str | None) -> LegalEvidenceProfile | None:
    return next((profile for profile in PROFILES if profile.profile_id == profile_id), None)


def legal_unit_id(chunk_id: str) -> str:
    """Return a chunk-build-independent legal location identifier."""
    parts = str(chunk_id or "").split("::")
    if parts:
        parts[0] = re.sub(r"-P[12]$", "", parts[0], flags=re.IGNORECASE)
    if len(parts) >= 3 and parts[-1].isdigit():
        return "::".join(parts[:-1])
    return str(chunk_id or "")


def target_chunk_ids_for(intent: str | None, vehicle_type: str | None, query: str, *, situation: TrafficSituation | None = None) -> tuple[str, ...]:
    profile = resolve_evidence_profile(intent, vehicle_type, query, situation=situation)
    return profile.target_chunk_ids if profile else ()


def profile_citation_issue(profile_id: str | None, citations: list[str]) -> str | None:
    profile = profile_by_id(profile_id)
    if profile is None:
        return None
    expected_units = {legal_unit_id(item) for item in profile.target_chunk_ids}
    cited_units = {legal_unit_id(citation) for citation in citations}
    if not expected_units.issubset(cited_units):
        return "branch_wrong_evidence_profile"
    return None
