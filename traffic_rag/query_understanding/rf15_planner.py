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
    "cho qua so nguoi", "di vao cao toc", "bien so", "cai tao", "guong chieu hau", "khong guong", "k guong",
)
UNREVIEWED_SUBTYPE_TERMS = (
    "xe may dien", "xe dap dien", "xe dien", "xe tai", "xe khach", "xe buyt", "may keo",
)
RED_LIGHT_TERMS = (
    "vuot den do", "den do", "den tin hieu do", "khong chap hanh hieu lenh den tin hieu",
    "vuot tin hieu do", "tin hieu do", "di qua khi den tin hieu", "di qua khi tin hieu",
)
FOREIGN_JURISDICTION_TERMS = ("nuoc khac", "nuoc ngoai", "quoc gia khac", "tai my", "tai trung quoc")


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
    return has_location and not has_document

def _number_after(text: str, markers: tuple[str, ...]) -> float | None:
    for marker in markers:
        match = re.search(marker + r"\s*(\d+(?:[,.]\d+)?)", text)
        if match:
            return float(match.group(1).replace(",", "."))
    return None


def _speed_excess(text: str) -> float | None:
    """Extract an explicitly stated excess, including ``vượt đúng 20 km/h``."""
    band = re.search(
        r"(?:qua\s+toc\s+do(?:\s+quy\s+dinh)?|vuot\s+toc\s+do(?:\s+quy\s+dinh)?|toc\s+do\s+quy\s+dinh)\s+"
        r"(?:tren|tu)?\s*(\d+(?:[,.]\d+)?)\s*km\s*/?\s*h\s+(?:den|toi)",
        text,
    )
    if band:
        # A legal band phrased "trên X đến Y" belongs to the band immediately
        # above X.  A tiny deterministic offset preserves the strict boundary.
        return float(band.group(1).replace(",", ".")) + 0.001
    match = re.search(
        r"\b(?:vuot|qua\s+toc\s+do(?:\s+quy\s+dinh)?)\s+(?:dung\s+)?"
        r"(\d+(?:[,.]\d+)?)\s*km\s*/?\s*h\b",
        text,
    )
    if match:
        return float(match.group(1).replace(",", "."))
    return _number_after(text, (r"vuot(?:\s+qua)?\s+toc do", r"qua toc do"))


def _speed_excess_band(text: str) -> tuple[float | None, float | None, bool | None, bool | None]:
    match = re.search(
        r"(?:qua\s+toc\s+do(?:\s+quy\s+dinh)?|vuot\s+toc\s+do(?:\s+quy\s+dinh)?|toc\s+do\s+quy\s+dinh)\s+"
        r"(?P<lower_word>tu)\s*(?P<lower>\d+(?:[,.]\d+)?)\s*km\s*/?\s*h\s+"
        r"(?P<upper_word>den|toi|duoi)\s*(?P<upper>\d+(?:[,.]\d+)?)\s*km\s*/?\s*h",
        text,
    )
    if match:
        return (
            float(match.group("lower").replace(",", ".")),
            float(match.group("upper").replace(",", ".")),
            match.group("lower_word") != "tren",
            match.group("upper_word") != "duoi",
        )
    open_lower = re.search(
        r"(?:qua\s+toc\s+do(?:\s+quy\s+dinh)?|vuot\s+toc\s+do(?:\s+quy\s+dinh)?|toc\s+do\s+quy\s+dinh)\s+"
        r"(?:tren|hon)\s*(\d+(?:[,.]\d+)?)\s*km\s*/?\s*h(?!\s*(?:den|toi|duoi|-))\b",
        text,
    )
    if open_lower:
        return float(open_lower.group(1).replace(",", ".")), None, False, None
    return None, None, None, None


def _alcohol_measurement(text: str) -> tuple[float | None, str | None]:
    """Extract a real alcohol measurement, never a document number.

    Legal questions commonly spell the units out (``miligam/100 mililít``)
    and may contain a decree number before the measurement.  Requiring a
    recognised unit keeps ``168/2024`` out of the alcohol slot.
    """
    pattern = re.compile(
        r"(?P<value>\d+(?:[,.]\d+)?)\s*(?:mg|miligam)\s*/\s*"
        r"(?:(?P<blood>100)\s*(?:ml|mililit)(?:\s+mau)?|"
        r"(?:(?:1)\s*)?(?:l|lit)(?:\s+khi\s+tho)?)"
    )
    match = pattern.search(text)
    if not match:
        return None, None
    value = float(match.group("value").replace(",", "."))
    unit = "blood_mg_100ml" if match.group("blood") else "breath_mg_l"
    return value, unit


def _over_passenger_limit(text: str) -> bool:
    """Recognise numeric and written passenger counts without treating any count as a sanction."""
    return re.search(r"\bcho\s+(?:xe\s+may\s+)?(?:tu\s+)?(?:[3-9]|ba|bon|nam|sau|bay|tam|chin)\b", text) is not None or "cho qua so nguoi" in text

def extract_situation(query: str) -> TrafficSituation:
    folded = strip_vietnamese_accents(query)
    lower, upper, lower_inclusive, upper_inclusive = _speed_excess_band(folded)
    stated_excess = None if lower is not None else _speed_excess(folded)
    stated_actual_and_limit = bool(
        re.search(r"\bchay\s+\d+(?:[,.]\d+)?\s*km\s*/?\s*h\b", folded)
        and re.search(r"\bgioi\s+han\s+\d+(?:[,.]\d+)?\s*km\s*/?\s*h\b", folded)
    )
    # Alcohol comparisons may mention numeric thresholds and the word
    # "vượt"; classify the legal domain before speed extraction so 50/80
    # mg/100 ml is never mistaken for a speed violation.
    violation = "alcohol" if any(x in folded for x in ("nong do con", "ruou", "bia", "con bi phat")) else "speeding" if stated_excess is not None or stated_actual_and_limit or any(x in folded for x in ("vuot toc", "qua toc", "toc do")) else "red_light" if any(x in folded for x in RED_LIGHT_TERMS) else "vehicle_law" if (_over_passenger_limit(folded) or any(x in folded for x in VEHICLE_LAW_TERMS)) else None
    # Do not silently collapse e-bikes/e-motorbikes, buses or trucks into the
    # reviewed car/motorcycle branch axis; their legal treatment can differ.
    vehicle = "unsupported" if _unreviewed_subtype(query, folded) else "specialized" if "xe chuyen dung" in folded else "bicycle" if "xe dap" in folded else "motorcycle" if any(x in folded for x in ("xe may", "mo to", "moto")) else "car" if any(x in folded for x in ("o to", "oto", "xe hoi", "xe con")) else None
    actual = _number_after(folded, (r"chay",)) if violation == "speeding" else None
    limit = _number_after(folded, (r"gioi han", r"toc do cho phep")) if violation == "speeding" else None
    excess = stated_excess if violation == "speeding" else None
    conflicts: list[str] = []
    if actual is not None and limit is not None:
        derived = actual - limit
        if derived < 0: conflicts.append("negative_speed_excess")
        elif excess is None: excess = derived
        elif abs(excess - derived) > .001: conflicts.append("speed_excess_conflict")
    alcohol, unit = _alcohol_measurement(folded) if violation == "alcohol" else (None, None)
    slots = tuple(SlotValue(name, value) for name, value in (("vehicle_type", vehicle), ("speed_excess_kmh", excess), ("alcohol", alcohol), ("alcohol_unit", unit)) if value is not None)
    return TrafficSituation(
        violation, vehicle, excess, actual, limit, alcohol, unit,
        speed_excess_lower_kmh=lower,
        speed_excess_upper_kmh=upper,
        speed_excess_lower_inclusive=lower_inclusive,
        speed_excess_upper_inclusive=upper_inclusive,
        conflicting_slots=tuple(conflicts),
        slots=slots,
    )

def _vehicle_scenarios(situation: TrafficSituation, query: str) -> tuple[Scenario, ...]:
    variants = (("car", CAR_LABEL, 1), ("motorcycle", MOTORCYCLE_LABEL, 2))
    if situation.violation_type == "speeding":
        if situation.speed_excess_kmh is not None:
            speed_key = f"{situation.speed_excess_kmh:g}"
            speed_query = f"vuot toc do {speed_key} km/h"
        else:
            lower = situation.speed_excess_lower_kmh
            upper = situation.speed_excess_upper_kmh
            lower_word = "tu" if situation.speed_excess_lower_inclusive else "tren"
            if lower is not None and upper is not None:
                speed_key = f"range_{lower:g}_{upper:g}"
                upper_word = "den" if situation.speed_excess_upper_inclusive else "duoi"
                speed_query = f"vuot toc do {lower_word} {lower:g} km/h {upper_word} {upper:g} km/h"
            elif lower is not None:
                speed_key = f"over_{lower:g}"
                speed_query = f"vuot toc do {lower_word} {lower:g} km/h"
            else:
                speed_key = "range"
                speed_query = "vuot toc do"
        return tuple(
            Scenario(
                f"speeding_{kind}_{speed_key}", label, order,
                TrafficSituation(**{**situation.__dict__, "vehicle_type": kind}),
                f"{label.lower()} {speed_query} muc phat",
                profile.profile_id if (profile := resolve_evidence_profile("speeding", kind, f"{label.lower()} {speed_query} muc phat", situation=situation)) else None,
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
    if (
        any(term in folded for term in ("cho thue xe tu lai", "thue xe tu lai"))
        and any(term in folded for term in ("giay phep lai xe", "gplx", "bang lai"))
    ):
        return SituationPlan("proceed_with_caveat", situation, ("rental_license_reference",))
    if any(term in folded for term in ("giay phep lai xe quoc te", "gplx quoc te", "bang lai quoc te", "cong uoc vien")):
        return SituationPlan("proceed_with_caveat", situation, ("international_license_reference",))
    if any(term in folded for term in FOREIGN_JURISDICTION_TERMS):
        return SituationPlan("unsupported_scope", situation, ("foreign_jurisdiction_unsupported",))
    if _bare_legal_reference(folded):
        return SituationPlan("ask_clarification", situation, ("legal_document_missing",), clarification_question="Bạn vui lòng cho biết tên hoặc số hiệu văn bản (ví dụ Nghị định/Thông tư) cần tra.")
    if any(term in folded for term in ("truoc nam", "sau nam", "nam 20", "truoc day", "thoi diem truoc day", "chuyen tiep", "thay the", "bai bo", "tu nam nao", "tu khi nao", "ap dung tu", "con hieu luc", "het hieu luc", "mat hieu luc")):
        # Validity/transition wording is a retrieval hint, not a reason to
        # terminate before the corpus can supply the effective-date evidence.
        return SituationPlan("proceed_with_caveat", situation, ("validity_evidence_required",))
    if situation.vehicle_type == "unsupported":
        return SituationPlan("unsupported_scope", situation, ("unreviewed_vehicle_subtype",))
    if not situation.violation_type: return SituationPlan("proceed_with_caveat", situation, ("unsupported_intent",))
    if situation.conflicting_slots: return SituationPlan("ask_clarification", situation, situation.conflicting_slots, clarification_question="Ban vui long kiem tra lai thong so toc do.")
    if situation.violation_type == "alcohol" and situation.vehicle_type is not None and any(
        phrase in folded
        for phrase in (
            "khong chap hanh yeu cau kiem tra nong do con",
            "tu choi kiem tra nong do con",
        )
    ):
        return SituationPlan("proceed_with_caveat", situation, ("alcohol_test_refusal",))
    if situation.violation_type == "alcohol" and situation.vehicle_type is not None and situation.alcohol_unit and situation.alcohol_value is None:
        # A comparative/general alcohol question may mention legal thresholds
        # without stating the measured value. Let the evidence-backed answer
        # generator explain the bands instead of forcing an unnecessary retry.
        return SituationPlan("proceed_with_caveat", situation, ("alcohol_threshold_comparison",))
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
    has_open_speed_profile = (
        situation.violation_type == "speeding"
        and situation.speed_excess_lower_kmh is not None
        and situation.speed_excess_upper_kmh is None
        and situation.vehicle_type is not None
        and resolve_evidence_profile("speeding", situation.vehicle_type, query, situation=situation) is not None
    )
    if situation.violation_type == "speeding" and situation.speed_excess_kmh is None and not (
        situation.speed_excess_lower_kmh is not None and (situation.speed_excess_upper_kmh is not None or has_open_speed_profile)
    ):
        return SituationPlan("ask_clarification", situation, ("speed_excess_missing",), clarification_question="Ban vuot qua toc do cho phep bao nhieu km/h?")
    if situation.vehicle_type is None and situation.violation_type in {"speeding", "red_light", "alcohol", "vehicle_law"}:
        if max_scenarios < 2: return SituationPlan("ask_clarification", situation, ("branch_budget_exceeded",), clarification_question="Ban dieu khien o to hay xe may?")
        return SituationPlan("branch_scenarios", situation, ("vehicle_type_branchable",), scenarios=_vehicle_scenarios(situation, query))
    return SituationPlan("proceed_with_caveat", situation, ("sufficient_slots",))
