"""Deterministic extraction, missing-slot policy and bounded RF15 branching."""
from __future__ import annotations
import re
from traffic_corpus.chunking.bm25 import strip_vietnamese_accents
from .rf15_schema import Scenario, SituationPlan, SlotValue, TrafficSituation

def _number_after(text: str, markers: tuple[str, ...]) -> float | None:
    for marker in markers:
        m = re.search(marker + r"\s*(\d+(?:[,.]\d+)?)", text)
        if m: return float(m.group(1).replace(",", "."))
    return None

def extract_situation(query: str) -> TrafficSituation:
    folded = strip_vietnamese_accents(query)
    violation = "speeding" if any(x in folded for x in ("vuot toc", "qua toc", "toc do", "gioi han")) else "alcohol" if any(x in folded for x in ("nong do con", "ruou", "bia", "con bi phat")) else "red_light" if "den do" in folded else None
    vehicle = "car" if any(x in folded for x in ("o to", "oto", "xe hoi", "xe con")) else "motorcycle" if any(x in folded for x in ("xe may", "mo to", "moto")) else None
    actual = _number_after(folded, (r"chay",)) if violation == "speeding" else None
    limit = _number_after(folded, (r"gioi han", r"toc do cho phep")) if violation == "speeding" else None
    excess = _number_after(folded, (r"vuot(?:\s+qua)?(?:\s+toc do)?", r"qua toc do")) if violation == "speeding" else None
    conflicts: list[str] = []
    if actual is not None and limit is not None:
        derived = actual - limit
        if derived < 0: conflicts.append("negative_speed_excess")
        elif excess is None: excess = derived
        elif abs(excess-derived) > .001: conflicts.append("speed_excess_conflict")
    alcohol = (_number_after(folded, (r"(?:nong do con|con)",)) or (float(m.group(1).replace(",", ".")) if (m := re.search(r"(\d+(?:[,.]\d+)?)", folded)) else None)) if violation == "alcohol" else None
    unit = "breath_mg_l" if "mg/l" in folded else "blood_mg_100ml" if "mg/100" in folded else None
    slots = tuple(SlotValue(k, v) for k,v in (("vehicle_type",vehicle),("speed_excess_kmh",excess),("alcohol",alcohol),("alcohol_unit",unit)) if v is not None)
    return TrafficSituation(violation, vehicle, excess, actual, limit, alcohol, unit, conflicting_slots=tuple(conflicts), slots=slots)

def plan_situation(query: str, *, max_scenarios: int = 2) -> SituationPlan:
    s = extract_situation(query)
    folded = strip_vietnamese_accents(query)
    if any(term in folded for term in ("truoc nam", "sau nam", "nam 20", "chuyen tiep", "thay the", "bai bo")):
        return SituationPlan("refuse_insufficient_source", s, ("date_or_transition_requires_validity_evidence",))
    if not s.violation_type: return SituationPlan("proceed_with_caveat", s, ("unsupported_intent",))
    if s.conflicting_slots: return SituationPlan("ask_clarification", s, s.conflicting_slots, clarification_question="Bạn cho mình kiểm tra lại các thông số tốc độ bạn đã cung cấp?")
    if s.violation_type == "alcohol" and s.alcohol_value is not None and not s.alcohol_unit:
        return SituationPlan("ask_clarification", s, ("alcohol_unit_missing",), clarification_question="Bạn đang nói mg/L khí thở hay mg/100mL máu?")
    if s.violation_type == "speeding" and s.speed_excess_kmh is None:
        return SituationPlan("ask_clarification", s, ("speed_excess_missing",), clarification_question="Bạn vượt quá tốc độ cho phép bao nhiêu km/h?")
    if s.vehicle_type is None and s.violation_type == "speeding":
        if max_scenarios < 2: return SituationPlan("ask_clarification", s, ("branch_budget_exceeded",), clarification_question="Bạn điều khiển ô tô hay xe máy?")
        scenarios = tuple(Scenario(f"speeding_{kind}_{s.speed_excess_kmh:g}", label, order, TrafficSituation(**{**s.__dict__, "vehicle_type": kind}), f"{label.lower()} vượt quá tốc độ {s.speed_excess_kmh:g} km/h mức phạt") for kind,label,order in (("car","Đối với ô tô",1),("motorcycle","Đối với xe máy",2)))
        return SituationPlan("branch_scenarios", s, ("vehicle_type_branchable",), scenarios=scenarios)
    return SituationPlan("proceed_with_caveat", s, ("sufficient_slots",))
