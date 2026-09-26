"""Deterministic extraction, missing-slot policy and bounded RF15 branching."""
from __future__ import annotations
import re
from traffic_corpus.chunking.bm25 import strip_vietnamese_accents
from .legal_evidence_profiles import resolve_evidence_profile
from .rf15_schema import Scenario, SituationPlan, SlotValue, TrafficSituation

CAR_LABEL = "\u0110\u1ed1i v\u1edbi \u00f4 t\u00f4"
MOTORCYCLE_LABEL = "\u0110\u1ed1i v\u1edbi xe m\u00e1y"
VEHICLE_LAW_TERMS = (
    "xi nhan", "bao hieu", "nguoc chieu", "chuyen lan", "lan duong",
    "mu bao hiem", "giay phep lai xe", "bang lai", "dang ky xe", "dang kiem",
    "cho qua so nguoi", "di vao cao toc", "bien so", "cai tao",
)
UNREVIEWED_SUBTYPE_TERMS = (
    "xe may dien", "xe dap dien", "xe dien", "xe tai", "xe khach", "xe buyt", "may keo",
)
RED_LIGHT_TERMS = (
    "vuot den do", "den do", "den tin hieu do", "khong chap hanh hieu lenh den tin hieu",
    "vuot tin hieu do", "tin hieu do", "di qua khi den tin hieu", "di qua khi tin hieu",
)
FOREIGN_JURISDICTION_TERMS = (
    "luat my", "luat thai lan", "luat lao", "luat campuchia",
    "tai my", "tai trung quoc", "tai thai lan", "tai lao", "tai campuchia",
)


def _unreviewed_subtype(query: str, folded: str) -> bool:
    """Recognise a vehicle subtype without confusing ``xe tại đường`` with truck."""
    raw = query.casefold()
    if any(term in raw for term in ("xe máy điện", "xe đạp điện", "xe điện", "xe tải", "xe khách", "xe buýt", "máy kéo")):
        return True
    if any(term in folded for term in ("xe may dien", "xe dap dien", "xe dien", "xe khach", "xe buyt", "may keo")):
        return True
    return re.search(r"\bxe\s+tai\s+(?=(?:vuot|cho|di|dang|bi|khong)\b)", folded) is not None


def _bare_legal_reference(text: str) -> bool:
    """A clause/article without a document cannot be safely location-locked."""
    has_location = re.search(r"\bdieu\s+\d+", text) is not None
    has_document = any(term in text for term in ("nghi dinh", "thong tu", "luat ", "bo luat"))
    has_substantive_action = any(term in text for term in ("bi phat", "muc phat", "xu phat", "vi pham", "khong chap hanh"))
    return has_location and not has_document and not has_substantive_action

def _number_after(text: str, markers: tuple[str, ...]) -> float | None:
    for marker in markers:
        match = re.search(marker + r"\s*(\d+(?:[,.]\d+)?)", text)
        if match:
            return float(match.group(1).replace(",", "."))
    return None


def _speed_excess(text: str) -> float | None:
    """Extract an explicitly stated excess, including ``vượt đúng 20 km/h``."""
    match = re.search(r"\bvuot\s+(?:dung\s+)?(\d+(?:[,.]\d+)?)\s*km\s*/?\s*h\b", text)
    if match:
        return float(match.group(1).replace(",", "."))
    return _number_after(text, (r"vuot(?:\s+qua)?(?:\s+toc do)?", r"qua toc do"))


def _over_passenger_limit(text: str) -> bool:
    """Recognise numeric and written passenger counts without treating any count as a sanction."""
    return re.search(r"\bcho\s+(?:xe\s+may\s+)?(?:tu\s+)?(?:[3-9]|ba|bon|nam|sau|bay|tam|chin)\b", text) is not None or "cho qua so nguoi" in text

def extract_situation(query: str) -> TrafficSituation:
    folded = strip_vietnamese_accents(query)
    stated_excess = _speed_excess(folded)
    design_speed_expressway = "cao toc" in folded and any(term in folded for term in ("toc do thiet ke", "toc do toi thieu"))
    owner_liability_query = "chu phuong tien" in folded and any(
        term in folded for term in ("nguoi lam cong", "nguoi dieu khien", "giao phuong tien")
    )
    violation = "speeding" if not design_speed_expressway and (stated_excess is not None or any(x in folded for x in ("vuot toc", "qua toc", "toc do", "gioi han"))) else "alcohol" if any(x in folded for x in ("nong do con", "say", "ruou", "bia", "con bi phat")) else "red_light" if any(x in folded for x in RED_LIGHT_TERMS) else "vehicle_law" if (not owner_liability_query and (design_speed_expressway or _over_passenger_limit(folded) or any(x in folded for x in VEHICLE_LAW_TERMS) or any(x in folded for x in ("boc dau", "chay mot banh", "di mot banh", "kep ba", "kep bon", "lang lach", "danh vong")))) else None
    # Do not silently collapse e-bikes/e-motorbikes, buses or trucks into the
    # reviewed car/motorcycle branch axis; their legal treatment can differ.
    vehicle = "unsupported" if _unreviewed_subtype(query, folded) else "specialized" if any(term in folded for term in ("xe chuyen dung", "xe may chuyen dung")) else "bicycle" if "xe dap" in folded else "motorcycle" if any(x in folded for x in ("xe may", "mo to", "moto")) else "car" if re.search(r"\b(?:o\s+to|oto|xe\s+hoi|xe\s+con)\b", folded) else None
    actual = _number_after(folded, (r"chay",)) if violation == "speeding" else None
    limit = _number_after(folded, (r"gioi han", r"toc do cho phep")) if violation == "speeding" else None
    excess = stated_excess if violation == "speeding" else None
    conflicts: list[str] = []
    if actual is not None and limit is not None:
        derived = actual - limit
        if derived < 0: conflicts.append("negative_speed_excess")
        elif excess is None: excess = derived
        elif abs(excess - derived) > .001: conflicts.append("speed_excess_conflict")
    alcohol = (_number_after(folded, (r"(?:nong do con|con)",)) or (float(match.group(1).replace(",", ".")) if (match := re.search(r"(\d+(?:[,.]\d+)?)", folded)) else None)) if violation == "alcohol" else None
    unit = "breath_mg_l" if "mg/l" in folded else "blood_mg_100ml" if "mg/100" in folded else None
    slots = tuple(SlotValue(name, value) for name, value in (("vehicle_type", vehicle), ("speed_excess_kmh", excess), ("alcohol", alcohol), ("alcohol_unit", unit)) if value is not None)
    return TrafficSituation(violation, vehicle, excess, actual, limit, alcohol, unit, conflicting_slots=tuple(conflicts), slots=slots)

def _vehicle_scenarios(situation: TrafficSituation, query: str) -> tuple[Scenario, ...]:
    variants = (("car", CAR_LABEL, 1), ("motorcycle", MOTORCYCLE_LABEL, 2))
    if situation.violation_type == "speeding":
        return tuple(
            Scenario(
                f"speeding_{kind}_{situation.speed_excess_kmh:g}", label, order,
                TrafficSituation(**{**situation.__dict__, "vehicle_type": kind}),
                f"{label.lower()} vuot toc do {situation.speed_excess_kmh:g} km/h muc phat",
                profile.profile_id if (profile := resolve_evidence_profile("speeding", kind, f"{label.lower()} vuot toc do {situation.speed_excess_kmh:g} km/h muc phat")) else None,
            )
            for kind, label, order in variants
        )
    if situation.violation_type == "alcohol":
        unit = "mg/L khi tho" if situation.alcohol_unit == "breath_mg_l" else "mg/100mL mau"
        return tuple(
            Scenario(
                f"alcohol_{kind}_{situation.alcohol_value:g}_{situation.alcohol_unit}", label, order,
                TrafficSituation(**{**situation.__dict__, "vehicle_type": kind}),
                f"{label.lower()} nong do con {situation.alcohol_value:g} {unit} muc phat",
                profile.profile_id if (profile := resolve_evidence_profile("alcohol_violation", kind, f"{label.lower()} nong do con {situation.alcohol_value:g} {unit} muc phat")) else None,
            )
            for kind, label, order in variants
        )
    if situation.violation_type == "red_light":
        # Keep the vehicle token machine-readable.  A presentation label such as
        # "Doi voi o to" is not a sufficiently strong retrieval contract for a
        # vehicle-specific sanction: it can otherwise fall into the specialised
        # vehicle article during ranking.
        vehicle_query_name = {"car": "o to", "motorcycle": "xe may"}
        return tuple(
            Scenario(
                f"red_light_{kind}", label, order,
                TrafficSituation(**{**situation.__dict__, "vehicle_type": kind}),
                f"{vehicle_query_name[kind]} khong chap hanh hieu lenh den tin hieu giao thong vuot den do muc phat Nghi dinh 168 2024",
                resolve_evidence_profile("traffic_light_violation", kind, f"{vehicle_query_name[kind]} khong chap hanh hieu lenh den tin hieu giao thong vuot den do muc phat Nghi dinh 168 2024").profile_id,
            )
            for kind, label, order in variants
        )
    return tuple(
        Scenario(
            f"vehicle_law_{kind}", label, order,
            TrafficSituation(**{**situation.__dict__, "vehicle_type": kind}),
            f"{label.lower()} {query}",
            profile.profile_id if (profile := resolve_evidence_profile(None, kind, f"{label.lower()} {query}")) else None,
        )
        for kind, label, order in variants
    )

def plan_situation(query: str, *, max_scenarios: int = 2, situation_override: TrafficSituation | None = None) -> SituationPlan:
    situation = situation_override or extract_situation(query)
    folded = strip_vietnamese_accents(query)
    if any(term in folded for term in FOREIGN_JURISDICTION_TERMS):
        return SituationPlan("unsupported_scope", situation, ("foreign_jurisdiction_unsupported",))
    if _bare_legal_reference(folded):
        return SituationPlan("ask_clarification", situation, ("legal_document_missing",), clarification_question="Bạn vui lòng cho biết tên hoặc số hiệu văn bản (ví dụ Nghị định/Thông tư) cần tra.")
    if any(term in folded for term in ("truoc nam", "sau nam", "nam 20", "truoc day", "thoi diem truoc day", "chuyen tiep", "thay the", "bai bo", "tu nam nao", "tu khi nao", "ap dung tu")):
        return SituationPlan("refuse_insufficient_source", situation, ("date_or_transition_requires_validity_evidence",))
    if situation.vehicle_type == "unsupported":
        return SituationPlan("unsupported_scope", situation, ("unreviewed_vehicle_subtype",))
    if not situation.violation_type: return SituationPlan("proceed_with_caveat", situation, ("unsupported_intent",))
    if situation.violation_type == "alcohol" and (
        situation.vehicle_type is None or situation.alcohol_value is None or not situation.alcohol_unit
    ):
        # Broad questions should receive reviewed penalty bands first. Missing
        # measurement details limit precision but must not cause a hard refusal;
        # a follow-up can select the exact vehicle/value/unit profile.
        return SituationPlan("proceed_with_caveat", situation, ("alcohol_details_missing_general_answer",))
    if situation.conflicting_slots: return SituationPlan("ask_clarification", situation, situation.conflicting_slots, clarification_question="Ban vui long kiem tra lai thong so toc do.")
    if situation.violation_type == "alcohol" and (
        situation.vehicle_type is None or situation.alcohol_value is None or not situation.alcohol_unit
    ):
        missing: list[str] = []
        if situation.vehicle_type is None:
            missing.append("vehicle_type_missing")
        if situation.alcohol_value is None:
            missing.append("alcohol_value_missing")
        if not situation.alcohol_unit:
            missing.append("alcohol_unit_missing")
        return SituationPlan(
            "ask_clarification", situation, tuple(missing),
            clarification_question="Bạn điều khiển ô tô hay xe máy? Vui lòng cho biết nồng độ cồn đo được và đơn vị đo (mg/L khí thở hoặc mg/100mL máu).",
        )
    if situation.violation_type == "speeding" and situation.speed_excess_kmh is None:
        return SituationPlan("ask_clarification", situation, ("speed_excess_missing",), clarification_question="Ban vuot qua toc do cho phep bao nhieu km/h?")
    if situation.vehicle_type is None and situation.violation_type in {"speeding", "red_light", "alcohol", "vehicle_law"}:
        if max_scenarios < 2: return SituationPlan("ask_clarification", situation, ("branch_budget_exceeded",), clarification_question="Ban dieu khien o to hay xe may?")
        return SituationPlan("branch_scenarios", situation, ("vehicle_type_branchable",), scenarios=_vehicle_scenarios(situation, query))
    return SituationPlan("proceed_with_caveat", situation, ("sufficient_slots",))
