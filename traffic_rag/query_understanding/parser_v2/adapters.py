"""Explicit, lossy compatibility adapters from Parser V2 to legacy models."""

from __future__ import annotations

from dataclasses import dataclass

from traffic_rag.query_understanding.rf15_schema import SlotValue, TrafficSituation
from traffic_rag.query_understanding.scenario_schema import (
    CONFIDENCE_HIGH,
    CONFIDENCE_LOW,
    CONFIDENCE_MEDIUM,
    QUERY_EXACT_CITATION,
    QUERY_MIXED,
    QUERY_NATURAL_SCENARIO,
    QUERY_VALIDITY,
    LegalIssue,
    ScenarioParseResult,
)

from .schema import Assertion, Intent, IssueV2, ParseResultV2, QuantityKind, QueryType


_VEHICLE_TO_LEGACY = {
    "car": "ô tô",
    "motorcycle": "xe mô tô, xe gắn máy",
    "bicycle": "xe đạp",
    "pedestrian": "người đi bộ",
}
_ACTOR_TO_LEGACY = {
    "driver": "người điều khiển",
    "passenger": "người ngồi sau",
    "pedestrian": "người đi bộ",
    "owner": "chủ xe",
}
_ACTION_TO_LEGACY = {
    Intent.SPEEDING: "điều khiển xe chạy quá tốc độ quy định",
    Intent.ALCOHOL: "điều khiển xe có nồng độ cồn",
    Intent.RED_LIGHT: "không chấp hành hiệu lệnh đèn tín hiệu giao thông",
    Intent.HELMET: "không đội mũ bảo hiểm",
    Intent.PASSENGER_LIMIT: "chở quá số người quy định",
    Intent.DRIVER_LICENSE: "không có giấy phép lái xe",
    Intent.WRONG_WAY: "đi ngược chiều",
    Intent.TURN_SIGNAL: "không bật tín hiệu báo rẽ",
    Intent.EXPRESSWAY: "đi vào đường cao tốc",
    Intent.VEHICLE_INSPECTION: "kiểm định xe",
    Intent.EMISSIONS_INSPECTION: "kiểm định khí thải xe",
    Intent.PRIORITY_VEHICLES: "danh sách xe ưu tiên",
    Intent.PEDESTRIAN: "quy tắc người đi bộ qua đường",
    Intent.OWNERSHIP_TRANSFER: "chuyển quyền sở hữu xe",
    Intent.LEGAL_RULE: "quy định pháp luật giao thông",
    Intent.UNKNOWN: "vấn đề giao thông chưa xác định",
}
_QUERY_TYPE_TO_LEGACY = {
    QueryType.NATURAL: QUERY_NATURAL_SCENARIO,
    QueryType.EXACT_CITATION: QUERY_EXACT_CITATION,
    QueryType.VALIDITY: QUERY_VALIDITY,
    QueryType.MIXED: QUERY_MIXED,
    QueryType.NON_LEGAL: QUERY_NATURAL_SCENARIO,
}


@dataclass(frozen=True, slots=True)
class TrafficSituationAdapterResult:
    situation: TrafficSituation
    warnings: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class ScenarioParseAdapterResult:
    parse: ScenarioParseResult
    warnings: tuple[str, ...] = ()


def _primary_issue(result: ParseResultV2, warnings: list[str]) -> IssueV2 | None:
    answerable = [issue for issue in result.issues if issue.assertion in {Assertion.OCCURRED, Assertion.RULE_QUESTION}]
    excluded = [issue for issue in result.issues if issue not in answerable]
    warnings.extend(f"non_committed_assertion:{issue.assertion.value}" for issue in excluded)
    if len(answerable) > 1:
        warnings.append("multiple_issues_not_representable")
    return answerable[0] if answerable else None


def _scalar(issue: IssueV2, kind: QuantityKind, warnings: list[str]) -> float | None:
    values = [quantity for quantity in issue.quantities if quantity.kind == kind]
    if len(values) > 1:
        warnings.append(f"multiple_quantities_not_representable:{kind.value}")
    if not values:
        return None
    quantity = values[0]
    if quantity.value is None:
        warnings.append(f"range_not_representable:{kind.value}")
        return None
    return quantity.value


def to_traffic_situation(result: ParseResultV2) -> TrafficSituationAdapterResult:
    warnings = list(result.warnings)
    issue = _primary_issue(result, warnings)
    if issue is None:
        return TrafficSituationAdapterResult(TrafficSituation(), tuple(dict.fromkeys(warnings)))

    if len(issue.vehicles) > 1:
        warnings.append("multiple_vehicles_not_representable")
    vehicle = issue.vehicles[0] if len(issue.vehicles) == 1 else None
    violation = issue.intent.value if issue.intent in {Intent.SPEEDING, Intent.ALCOHOL, Intent.RED_LIGHT} else "vehicle_law"
    actual = _scalar(issue, QuantityKind.SPEED_ACTUAL, warnings)
    limit = _scalar(issue, QuantityKind.SPEED_LIMIT, warnings)
    excess = _scalar(issue, QuantityKind.SPEED_EXCESS, warnings)
    excess_quantities = [q for q in issue.quantities if q.kind == QuantityKind.SPEED_EXCESS]
    excess_range = next((q for q in excess_quantities if q.value is None), None)
    if excess_range is not None:
        # TrafficSituation now carries interval boundaries explicitly. Remove
        # the compatibility warning emitted by _scalar: this is no longer a
        # lossy conversion.
        warnings = [warning for warning in warnings if warning != "range_not_representable:speed_excess"]
    alcohol = _scalar(issue, QuantityKind.ALCOHOL, warnings)
    alcohol_quantities = [q for q in issue.quantities if q.kind == QuantityKind.ALCOHOL]
    alcohol_unit = None
    if alcohol_quantities:
        alcohol_unit = {
            "mg/L_breath": "breath_mg_l",
            "mg/100mL_blood": "blood_mg_100ml",
        }.get(alcohol_quantities[0].unit)
        if alcohol_quantities[0].unit and alcohol_unit is None:
            warnings.append("alcohol_unit_not_representable")

    missing = []
    for slot in result.clarification_slots:
        suffix = slot.rsplit(".", 1)[-1]
        missing.append({"vehicle": "vehicle_type", "alcohol": "alcohol_value"}.get(suffix, suffix))
    slot_values = tuple(
        SlotValue(name=name, value=value, unit=unit)
        for name, value, unit in (
            ("vehicle_type", vehicle, None),
            ("actual_speed_kmh", actual, "km/h"),
            ("speed_limit_kmh", limit, "km/h"),
            ("speed_excess_kmh", excess, "km/h"),
            ("alcohol", alcohol, alcohol_unit),
        )
        if value is not None
    )
    situation = TrafficSituation(
        violation_type=violation,
        vehicle_type=vehicle,
        speed_excess_kmh=excess,
        actual_speed_kmh=actual,
        speed_limit_kmh=limit,
        alcohol_value=alcohol,
        alcohol_unit=alcohol_unit,
        speed_excess_lower_kmh=excess_range.lower if excess_range else None,
        speed_excess_upper_kmh=excess_range.upper if excess_range else None,
        speed_excess_lower_inclusive=excess_range.lower_inclusive if excess_range else None,
        speed_excess_upper_inclusive=excess_range.upper_inclusive if excess_range else None,
        missing_slots=tuple(dict.fromkeys(missing)),
        slots=slot_values,
    )
    return TrafficSituationAdapterResult(situation, tuple(dict.fromkeys(warnings)))


def _confidence(value: float) -> str:
    if value >= 0.85:
        return CONFIDENCE_HIGH
    if value >= 0.60:
        return CONFIDENCE_MEDIUM
    return CONFIDENCE_LOW


def _retrieval_query(issue: IssueV2) -> str:
    """Build a deterministic leaf query exclusively from typed V2 facts."""
    parts = (
        *(_VEHICLE_TO_LEGACY.get(value, value) for value in issue.vehicles),
        *(_ACTOR_TO_LEGACY.get(value, value) for value in issue.actors),
        _ACTION_TO_LEGACY[issue.intent],
        *issue.conditions,
        *issue.exceptions,
        *issue.time_context,
        "quy định giao thông",
    )
    return " ".join(dict.fromkeys(value.strip() for value in parts if value and value.strip()))


def to_scenario_parse_result(result: ParseResultV2) -> ScenarioParseAdapterResult:
    warnings = list(result.warnings)
    if result.legal_location is not None:
        warnings.append("legal_location_detail_not_representable")
    if result.query_type == QueryType.NON_LEGAL:
        warnings.append("non_legal_query_type_not_representable")

    issues = []
    for issue in result.issues:
        if issue.assertion not in {Assertion.OCCURRED, Assertion.RULE_QUESTION}:
            warnings.append(f"non_committed_assertion:{issue.assertion.value}")
            continue
        action = _ACTION_TO_LEGACY[issue.intent]
        issues.append(
            LegalIssue(
                issue_id=issue.issue_id,
                action=action,
                vehicle_type=tuple(_VEHICLE_TO_LEGACY.get(value, value) for value in issue.vehicles),
                actor=tuple(_ACTOR_TO_LEGACY.get(value, value) for value in issue.actors),
                conditions=issue.conditions,
                exceptions=issue.exceptions,
                retrieval_query=_retrieval_query(issue),
                source_span=issue.source_span.text,
            )
        )

    actions = tuple(dict.fromkeys(issue.action for issue in issues))
    vehicles = tuple(dict.fromkeys(vehicle for issue in issues for vehicle in issue.vehicle_type))
    actors = tuple(dict.fromkeys(actor for issue in issues for actor in issue.actor))
    committed = tuple(
        issue for issue in result.issues
        if issue.assertion in {Assertion.OCCURRED, Assertion.RULE_QUESTION}
    )
    conditions = tuple(dict.fromkeys(value for issue in committed for value in issue.conditions))
    exceptions = tuple(dict.fromkeys(value for issue in committed for value in issue.exceptions))
    time_context = tuple(dict.fromkeys(value for issue in committed for value in issue.time_context))
    missing = tuple(result.clarification_slots)
    parse = ScenarioParseResult(
        query_type=_QUERY_TYPE_TO_LEGACY[result.query_type],
        vehicle_type=vehicles,
        actor=actors,
        actions=actions,
        conditions=conditions,
        exceptions=exceptions,
        time_context=time_context,
        legal_issues=actions,
        issues=tuple(issues),
        retrieval_queries=tuple(issue.retrieval_query for issue in issues),
        confidence=_confidence(result.confidence),
        needs_clarification=bool(missing),
        missing_fields=missing,
        parser_warnings=tuple(dict.fromkeys(warnings)),
    )
    return ScenarioParseAdapterResult(parse, tuple(dict.fromkeys(warnings)))
