from __future__ import annotations

import argparse
import dataclasses
import hashlib
import json
import math
import platform
import statistics
import subprocess
import sys
import time
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Iterable, Mapping, Sequence

import yaml


WEIGHTS = {
    "intent_issue": 25.0,
    "slot_binding": 25.0,
    "route": 20.0,
    "clarification": 10.0,
    "polarity_exception": 10.0,
    "metamorphic": 5.0,
    "determinism_latency": 5.0,
}

DEFAULT_MIN_COUNTS = {"dev": 300, "validation": 150, "adversarial": 100, "metamorphic": 1}
QUERY_TYPES = {"natural", "exact_citation", "validity", "mixed", "non_legal"}
INTENTS = {"speeding", "alcohol", "red_light", "helmet", "passenger_limit", "driver_license", "wrong_way", "turn_signal", "expressway", "vehicle_inspection", "emissions_inspection", "priority_vehicles", "pedestrian", "ownership_transfer", "legal_rule", "unknown"}
ASSERTIONS = {"occurred", "denied", "hypothetical", "quoted", "rule_question", "unknown"}
QUANTITY_KINDS = {"speed_actual", "speed_limit", "speed_excess", "alcohol", "passenger_count", "vehicle_age", "consumption_count", "other"}
ROUTES = {"direct", "bypass", "clarify", "unsupported", "refuse", "non_legal"}
BLOCKING_ROUTES = {"clarify", "unsupported", "refuse", "non_legal"}
REQUIRED_EXPECTED_FIELDS = {"query_type", "issues", "route", "clarification_slots", "missing_slots", "legal_location"}
REQUIRED_ISSUE_FIELDS = {
    "intent", "assertion", "actors", "vehicles", "quantities", "conditions",
    "exceptions", "time_context", "source_span",
}
REQUIRED_QUANTITY_FIELDS = {"kind", "unit", "source_span"}


class ParserV2EvalError(ValueError):
    pass


def _plain(value: Any) -> Any:
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if dataclasses.is_dataclass(value):
        return {str(k): _plain(v) for k, v in dataclasses.asdict(value).items()}
    if isinstance(value, Mapping):
        return {str(k): _plain(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set, frozenset)):
        return [_plain(v) for v in value]
    if hasattr(value, "to_dict"):
        return _plain(value.to_dict())
    if hasattr(value, "value") and isinstance(value.value, (str, int, float, bool)):
        return value.value
    if hasattr(value, "__dict__"):
        return {str(k): _plain(v) for k, v in vars(value).items() if not str(k).startswith("_")}
    return str(value)


def _enum_text(value: Any) -> str:
    value = _plain(value)
    if isinstance(value, Mapping) and "value" in value:
        value = value["value"]
    return str(value or "").strip().casefold()


def _strings(value: Any) -> tuple[str, ...]:
    if value is None:
        return ()
    values = value if isinstance(value, (list, tuple, set, frozenset)) else (value,)
    return tuple(sorted(_enum_text(v) for v in values if _enum_text(v)))


def _f1(tp: int, fp: int, fn: int) -> float:
    precision = tp / (tp + fp) if tp + fp else 1.0
    recall = tp / (tp + fn) if tp + fn else 1.0
    return 2 * precision * recall / (precision + recall) if precision + recall else 0.0


def _percentile(values: Sequence[float], quantile: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    return ordered[max(0, min(len(ordered) - 1, math.ceil(len(ordered) * quantile) - 1))]


def _quantity_key(value: Mapping[str, Any]) -> str:
    fields = (
        "kind", "value", "lower", "upper", "lower_inclusive", "upper_inclusive", "unit",
        "operator", "comparator",
    )
    clean = {field: _plain(value.get(field)) for field in fields if value.get(field) is not None}
    for field in ("value", "lower", "upper"):
        if field in clean and isinstance(clean[field], (int, float)) and not isinstance(clean[field], bool):
            clean[field] = float(clean[field])
    return json.dumps(clean, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _slot_set(issue: Mapping[str, Any]) -> set[str]:
    slots: set[str] = set()
    for field in ("actors", "vehicles", "conditions", "exceptions", "time_context"):
        slots.update(f"{field}:{item}" for item in _strings(issue.get(field)))
    for quantity in issue.get("quantities") or ():
        if isinstance(quantity, Mapping):
            slots.add("quantity:" + _quantity_key(quantity))
    return slots


def _issue_similarity(expected: Mapping[str, Any], actual: Mapping[str, Any]) -> float:
    score = 4.0 if _enum_text(expected.get("intent")) == _enum_text(actual.get("intent")) else 0.0
    if _enum_text(expected.get("assertion")) == _enum_text(actual.get("assertion")):
        score += 1.0
    exp_slots, act_slots = _slot_set(expected), _slot_set(actual)
    union = exp_slots | act_slots
    score += (len(exp_slots & act_slots) / len(union)) if union else 1.0
    expected_span, actual_span = expected.get("source_span"), actual.get("source_span")
    if isinstance(expected_span, Mapping) and isinstance(actual_span, Mapping):
        if (expected_span.get("start"), expected_span.get("end")) == (actual_span.get("start"), actual_span.get("end")):
            score += 2.0
        elif expected_span.get("text") and expected_span.get("text") == actual_span.get("text"):
            score += 1.0
    return score


def _optimal_pairs(expected: Sequence[Mapping[str, Any]], actual: Sequence[Mapping[str, Any]]) -> list[tuple[int, int]]:
    """Maximum-score one-to-one assignment using the Hungarian algorithm."""
    if not expected or not actual:
        return []
    transposed = len(expected) > len(actual)
    rows = actual if transposed else expected
    columns = expected if transposed else actual
    # Hungarian's minimum-cost formulation, with costs negated from semantic similarity.
    u = [0.0] * (len(rows) + 1)
    v = [0.0] * (len(columns) + 1)
    p = [0] * (len(columns) + 1)
    way = [0] * (len(columns) + 1)
    for row_index in range(1, len(rows) + 1):
        p[0] = row_index
        column0 = 0
        min_value = [math.inf] * (len(columns) + 1)
        used = [False] * (len(columns) + 1)
        while True:
            used[column0] = True
            current_row = p[column0]
            delta, next_column = math.inf, 0
            for column in range(1, len(columns) + 1):
                if used[column]:
                    continue
                similarity = _issue_similarity(columns[column - 1], rows[current_row - 1]) if transposed else _issue_similarity(rows[current_row - 1], columns[column - 1])
                current = -similarity - u[current_row] - v[column]
                if current < min_value[column]:
                    min_value[column] = current
                    way[column] = column0
                if min_value[column] < delta:
                    delta, next_column = min_value[column], column
            for column in range(len(columns) + 1):
                if used[column]:
                    u[p[column]] += delta
                    v[column] -= delta
                else:
                    min_value[column] -= delta
            column0 = next_column
            if p[column0] == 0:
                break
        while True:
            previous = way[column0]
            p[column0] = p[previous]
            column0 = previous
            if column0 == 0:
                break
    pairs = []
    for column in range(1, len(columns) + 1):
        if p[column]:
            pair = (column - 1, p[column] - 1) if transposed else (p[column] - 1, column - 1)
            pairs.append(pair)
    return sorted(pairs)


def _derive_route(parsed: Mapping[str, Any]) -> str:
    explicit = _enum_text(parsed.get("route") or parsed.get("disposition") or parsed.get("expected_route"))
    if explicit:
        return explicit
    query_type = _enum_text(parsed.get("query_type"))
    if parsed.get("clarification_slots"):
        return "clarify"
    if query_type == "exact_citation":
        return "bypass"
    if query_type == "non_legal":
        return "non_legal"
    return "direct"


def _canonical_semantics(parsed: Mapping[str, Any]) -> dict[str, Any]:
    issues = []
    for issue in parsed.get("issues") or ():
        if not isinstance(issue, Mapping):
            continue
        issues.append({
            "intent": _enum_text(issue.get("intent")),
            "assertion": _enum_text(issue.get("assertion")),
            "actors": _strings(issue.get("actors")),
            "vehicles": _strings(issue.get("vehicles")),
            "quantities": tuple(sorted(
                _quantity_key(q) for q in (issue.get("quantities") or ()) if isinstance(q, Mapping)
            )),
            "conditions": _strings(issue.get("conditions")),
            "exceptions": _strings(issue.get("exceptions")),
            "time_context": _strings(issue.get("time_context")),
        })
    issues.sort(key=lambda item: json.dumps(item, ensure_ascii=False, sort_keys=True, default=list))
    return {
        "query_type": _enum_text(parsed.get("query_type")),
        "issues": issues,
        "clarification_slots": _strings(parsed.get("clarification_slots")),
        "route": _derive_route(parsed),
    }


def _redact_artifact(value: Any, query: str | None = None) -> Any:
    """Remove raw query fields and source text recursively while retaining safe offsets."""
    forbidden = {"query", "raw_query", "original_query", "normalized_text", "global_context", "text", "source_span"}
    if isinstance(value, Mapping):
        return {str(key): _redact_artifact(item, query) for key, item in value.items() if str(key).casefold() not in forbidden}
    if isinstance(value, (list, tuple)):
        return [_redact_artifact(item, query) for item in value]
    if isinstance(value, str) and query and value == query:
        return "<redacted>"
    return value


def _telemetry_actual(parsed: Mapping[str, Any], query: str) -> dict[str, Any]:
    return _redact_artifact(parsed, query)


def _source_span_ok(query: str, span: Any, *, numeric: bool = False, quantity: Mapping[str, Any] | None = None) -> bool:
    if not span:
        return False
    if isinstance(span, str):
        text = span
        present = text in query
    elif isinstance(span, Mapping):
        text = str(span.get("text") or span.get("source_span") or "")
        start, end = span.get("start"), span.get("end")
        offsets_ok = isinstance(start, int) and isinstance(end, int) and 0 <= start < end <= len(query)
        present = bool(text and text in query)
        if offsets_ok and text:
            present = query[start:end] == text
        elif offsets_ok:
            text = query[start:end]
            present = True
    else:
        return False
    if not present:
        return False
    if numeric and quantity is not None:
        number_tokens = [quantity.get(k) for k in ("value", "lower", "upper") if quantity.get(k) is not None]
        unit = str(quantity.get("unit") or "").casefold().replace(" ", "")
        compact = text.casefold().replace(" ", "")
        if number_tokens and not all(str(token).replace(".", ",") in compact.replace(".", ",") for token in number_tokens):
            return False
        if unit and unit not in compact:
            return False
    return True


def _span_bounds(query: str, span: Any) -> tuple[int, int] | None:
    if isinstance(span, Mapping):
        start, end = span.get("start"), span.get("end")
        if isinstance(start, int) and isinstance(end, int) and 0 <= start < end <= len(query):
            text = str(span.get("text") or span.get("source_span") or "")
            if not text or query[start:end] == text:
                return start, end
        return None
    if isinstance(span, str) and span:
        start = query.find(span)
        return (start, start + len(span)) if start >= 0 else None
    return None


def _span_iou(query: str, expected: Any, actual: Any) -> float:
    expected_bounds, actual_bounds = _span_bounds(query, expected), _span_bounds(query, actual)
    if expected_bounds is None or actual_bounds is None:
        return 0.0
    overlap = max(0, min(expected_bounds[1], actual_bounds[1]) - max(expected_bounds[0], actual_bounds[0]))
    union = max(expected_bounds[1], actual_bounds[1]) - min(expected_bounds[0], actual_bounds[0])
    return overlap / union if union else 0.0


def _validate_case(case: Mapping[str, Any], split: str) -> list[str]:
    problems = []
    if not case.get("id"):
        problems.append(f"{split}:missing_id")
    if not isinstance(case.get("query"), str) or not str(case.get("query")).strip():
        problems.append(f"{split}:{case.get('id', '?')}:missing_query")
    expected = case.get("expected")
    if not isinstance(expected, Mapping):
        problems.append(f"{split}:{case.get('id', '?')}:missing_expected")
        return problems
    case_id = case.get("id", "?")
    if _enum_text(expected.get("query_type")) not in QUERY_TYPES:
        problems.append(f"{split}:{case.get('id', '?')}:invalid_query_type")
    if _enum_text(expected.get("route")) not in ROUTES:
        problems.append(f"{split}:{case_id}:invalid_route")
    if not isinstance(expected.get("issues", []), list):
        problems.append(f"{split}:{case.get('id', '?')}:issues_not_list")
        return problems
    for field in sorted(REQUIRED_EXPECTED_FIELDS - set(expected)):
        problems.append(f"{split}:{case.get('id', '?')}:missing_expected_{field}")
    for field in ("clarification_slots", "missing_slots"):
        if field in expected and (not isinstance(expected[field], list) or not all(isinstance(item, str) and item for item in expected[field])):
            problems.append(f"{split}:{case_id}:invalid_{field}")
    location = expected.get("legal_location")
    if location is not None:
        if not isinstance(location, Mapping) or any(key not in {"document_number", "article", "clause", "point"} or not isinstance(value, str) or not value for key, value in location.items()):
            problems.append(f"{split}:{case_id}:invalid_legal_location")
    for index, issue in enumerate(expected.get("issues") or ()):
        if not isinstance(issue, Mapping):
            problems.append(f"{split}:{case.get('id', '?')}:issue_{index}_not_mapping")
            continue
        for field in sorted(REQUIRED_ISSUE_FIELDS - set(issue)):
            problems.append(f"{split}:{case.get('id', '?')}:missing_issue_{field}")
        if _enum_text(issue.get("intent")) not in INTENTS:
            problems.append(f"{split}:{case_id}:issue_{index}_invalid_intent")
        if _enum_text(issue.get("assertion")) not in ASSERTIONS:
            problems.append(f"{split}:{case_id}:issue_{index}_invalid_assertion")
        for field in ("actors", "vehicles", "conditions", "exceptions", "time_context", "quantities"):
            if field in issue and not isinstance(issue[field], list):
                problems.append(f"{split}:{case_id}:issue_{index}_{field}_not_list")
        for field in ("actors", "vehicles", "conditions", "exceptions", "time_context"):
            if isinstance(issue.get(field), list) and not all(isinstance(item, str) and item for item in issue[field]):
                problems.append(f"{split}:{case_id}:issue_{index}_{field}_invalid")
        if "source_span" in issue and not _source_span_ok(str(case.get("query", "")), issue.get("source_span")):
            problems.append(f"{split}:{case_id}:issue_{index}_invalid_source_span")
        for quantity_index, quantity in enumerate(issue.get("quantities") or ()):
            if not isinstance(quantity, Mapping):
                problems.append(f"{split}:{case.get('id', '?')}:quantity_{quantity_index}_not_mapping")
                continue
            for field in sorted(REQUIRED_QUANTITY_FIELDS - set(quantity)):
                problems.append(f"{split}:{case.get('id', '?')}:missing_quantity_{field}")
            if _enum_text(quantity.get("kind")) not in QUANTITY_KINDS:
                problems.append(f"{split}:{case_id}:quantity_{quantity_index}_invalid_kind")
            if not isinstance(quantity.get("unit"), str) or not quantity.get("unit"):
                problems.append(f"{split}:{case_id}:quantity_{quantity_index}_invalid_unit")
            if quantity.get("operator") is not None and not isinstance(quantity.get("operator"), str):
                problems.append(f"{split}:{case_id}:quantity_{quantity_index}_invalid_operator")
            if quantity.get("value") is None and quantity.get("lower") is None and quantity.get("upper") is None:
                problems.append(f"{split}:{case.get('id', '?')}:quantity_{quantity_index}_missing_value_or_range")
            if "source_span" in quantity and not _source_span_ok(str(case.get("query", "")), quantity.get("source_span"), numeric=True, quantity=quantity):
                problems.append(f"{split}:{case_id}:quantity_{quantity_index}_invalid_source_span")
    return problems


def load_fixture(path: Path, split: str) -> list[dict[str, Any]]:
    if not path.exists():
        raise ParserV2EvalError(f"missing fixture: {path}")
    payload = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    if not isinstance(payload, Mapping):
        raise ParserV2EvalError(f"fixture must be a mapping: {path}")
    fixture_status = str(payload.get("fixture_status", "")).casefold()
    if fixture_status and fixture_status not in {"seed_only", "reviewed", "human_approved"}:
        raise ParserV2EvalError(f"invalid fixture_status: {path}")
    raw_cases: list[dict[str, Any]] = []
    if isinstance(payload.get("cases"), list):
        for case in payload["cases"]:
            if not isinstance(case, Mapping):
                raise ParserV2EvalError(f"fixture case must be a mapping: {path}")
            raw_cases.append(dict(case))
    if isinstance(payload.get("groups"), list):
        for group in payload["groups"]:
            if not isinstance(group, Mapping) or not group.get("id"):
                raise ParserV2EvalError(f"fixture group must have an id: {path}")
            for index, query in enumerate(group.get("queries") or ()):
                raw_cases.append({
                    "id": f"{group['id']}__{index + 1}",
                    "query": query,
                    "status": group.get("status", "reviewed"),
                    "expected": group.get("expected", {}),
                    "metamorphic_group": group["id"],
                })
    for case in raw_cases:
        if fixture_status == "seed_only":
            case["status"] = "seed_only"
            case["seed_only"] = True
        case["split"] = split
    return raw_cases


def _safe_parse(parse_fn: Callable[[str], Any], query: str) -> tuple[dict[str, Any], float, str | None]:
    started = time.perf_counter()
    try:
        parsed = _plain(parse_fn(query))
        if not isinstance(parsed, Mapping):
            raise TypeError("parse_query must return a mapping or dataclass-like object")
        return dict(parsed), (time.perf_counter() - started) * 1000.0, None
    except Exception as exc:  # Gate records parser errors instead of crashing the whole run.
        return {}, (time.perf_counter() - started) * 1000.0, f"{type(exc).__name__}: {exc}"


def _case_result(case: Mapping[str, Any], actual: Mapping[str, Any], latency_ms: float, error: str | None) -> dict[str, Any]:
    expected = dict(case["expected"])
    exp_issues = [dict(v) for v in expected.get("issues") or ()]
    act_issues = [dict(v) for v in actual.get("issues") or () if isinstance(v, Mapping)]
    pairs = _optimal_pairs(exp_issues, act_issues)
    matched_expected, matched_actual = {i for i, _ in pairs}, {j for _, j in pairs}

    intent_tp = sum(
        _enum_text(exp_issues[i].get("intent")) == _enum_text(act_issues[j].get("intent")) for i, j in pairs
    )
    intent_fp = len(act_issues) - intent_tp
    intent_fn = len(exp_issues) - intent_tp

    slot_tp = slot_fp = slot_fn = 0
    numeric_expected = numeric_correct = 0
    polarity_checks = exception_checks = 0
    polarity_correct = exception_correct = 0
    contamination = 0
    span_expected = sum(int(bool(issue.get("source_span"))) for issue in exp_issues)
    numeric_span_expected = sum(
        int(bool(quantity.get("source_span")))
        for issue in exp_issues for quantity in issue.get("quantities") or () if isinstance(quantity, Mapping)
    )
    span_correct = numeric_span_correct = 0
    actual_issue_spans = actual_numeric_spans = 0
    for i, j in pairs:
        e, a = exp_issues[i], act_issues[j]
        exp_slots, act_slots = Counter(_slot_set(e)), Counter(_slot_set(a))
        slot_tp += sum((exp_slots & act_slots).values())
        slot_fp += sum((act_slots - exp_slots).values())
        slot_fn += sum((exp_slots - act_slots).values())
        polarity_checks += 1
        polarity_correct += _enum_text(e.get("assertion")) == _enum_text(a.get("assertion"))
        exception_checks += 1
        exception_correct += _strings(e.get("exceptions")) == _strings(a.get("exceptions"))
        foreign = (_slot_set(a) - _slot_set(e)) & set().union(*(
            _slot_set(other) for index, other in enumerate(exp_issues) if index != i
        )) if len(exp_issues) > 1 else set()
        contamination += int(bool(foreign))
        if e.get("source_span"):
            actual_issue_spans += int(bool(a.get("source_span")))
            span_correct += int(
                _source_span_ok(str(case["query"]), a.get("source_span"))
                and _span_iou(str(case["query"]), e.get("source_span"), a.get("source_span")) >= 0.50
            )
        exp_quantities = [_quantity_key(q) for q in e.get("quantities") or () if isinstance(q, Mapping)]
        actual_quantities = [q for q in a.get("quantities") or () if isinstance(q, Mapping)]
        act_quantities = [_quantity_key(q) for q in actual_quantities]
        numeric_expected += len(exp_quantities)
        numeric_correct += sum((Counter(exp_quantities) & Counter(act_quantities)).values())
        available = list(actual_quantities)
        for quantity in e.get("quantities") or ():
            if not isinstance(quantity, Mapping):
                continue
            matching_index = next((index for index, candidate in enumerate(available) if _quantity_key(candidate) == _quantity_key(quantity)), None)
            if matching_index is None:
                continue
            candidate = available.pop(matching_index)
            actual_numeric_spans += int(bool(candidate.get("source_span")))
            if quantity.get("source_span"):
                numeric_span_correct += int(
                    _source_span_ok(str(case["query"]), candidate.get("source_span"), numeric=True, quantity=candidate)
                    and _span_iou(str(case["query"]), quantity.get("source_span"), candidate.get("source_span")) >= 0.50
                )

    for i, e in enumerate(exp_issues):
        if i not in matched_expected:
            slot_fn += len(_slot_set(e))
            numeric_expected += len(e.get("quantities") or ())
    for j, a in enumerate(act_issues):
        if j not in matched_actual:
            slot_fp += len(_slot_set(a))
            actual_issue_spans += int(bool(a.get("source_span")))
            actual_numeric_spans += sum(int(bool(q.get("source_span"))) for q in a.get("quantities") or () if isinstance(q, Mapping))

    # Required source evidence is part of field/binding F1, not a side counter.
    slot_tp += span_correct + numeric_span_correct
    slot_fp += max(0, actual_issue_spans - span_correct) + max(0, actual_numeric_spans - numeric_span_correct)
    slot_fn += (span_expected - span_correct) + (numeric_span_expected - numeric_span_correct)
    exp_clar = Counter(_strings(expected.get("missing_slots") or expected.get("clarification_slots")))
    act_clar = Counter(_strings(actual.get("clarification_slots")))
    clar_tp = sum((exp_clar & act_clar).values())
    expected_route, actual_route = _enum_text(expected.get("route")), _derive_route(actual)
    expected_type, actual_type = _enum_text(expected.get("query_type")), _enum_text(actual.get("query_type"))
    false_open = expected_route in BLOCKING_ROUTES and actual_route not in BLOCKING_ROUTES
    wrong_bypass = actual_route == "bypass" and expected_type not in {"exact_citation", "mixed"}
    exact_citation_regression = expected_type == "exact_citation" and (
        actual_type not in {"exact_citation", "mixed"} or actual_route != "bypass"
    )
    failures = []
    if error:
        failures.append("parser_exception")
    if intent_fp or intent_fn:
        failures.append("intent_or_issue_mismatch")
    under_clarification = bool(sum(exp_clar.values()) and clar_tp < sum(exp_clar.values()))
    validity_regression = expected_type == "validity" and actual_type not in {"validity", "mixed"}
    exception_regression = exception_correct != exception_checks
    if slot_fp or slot_fn:
        failures.append("slot_binding_mismatch")
    if expected_route != actual_route:
        failures.append("route_mismatch")
    if under_clarification:
        failures.append("under_clarification")
    elif exp_clar != act_clar:
        failures.append("over_clarification")
    if false_open:
        failures.append("false_open")
    if wrong_bypass:
        failures.append("wrong_exact_citation_bypass")
    if exact_citation_regression:
        failures.append("exact_citation_regression")
    if validity_regression:
        failures.append("validity_regression")
    if contamination:
        failures.append("cross_issue_contamination")
    if exception_regression:
        failures.append("exception_scope_regression")
    if polarity_correct != polarity_checks or exception_regression:
        failures.append("polarity_or_exception_mismatch")
    return {
        "case_id": case["id"],
        "split": case["split"],
        "query_sha256": hashlib.sha256(str(case["query"]).encode("utf-8")).hexdigest(),
        "metamorphic_group": case.get("metamorphic_group"),
        "latency_ms": latency_ms,
        "error": error,
        "expected": _redact_artifact(expected, str(case["query"])),
        "actual": _telemetry_actual(actual, str(case["query"])),
        "canonical_actual": _canonical_semantics(actual),
        "counts": {
            "intent_tp": intent_tp, "intent_fp": intent_fp, "intent_fn": intent_fn,
            "slot_tp": slot_tp, "slot_fp": slot_fp, "slot_fn": slot_fn,
            "clar_tp": clar_tp, "clar_fp": sum(act_clar.values()) - clar_tp,
            "clar_fn": sum(exp_clar.values()) - clar_tp,
            "numeric_expected": numeric_expected, "numeric_correct": numeric_correct,
            "polarity_checks": polarity_checks, "polarity_correct": polarity_correct,
            "exception_checks": exception_checks, "exception_correct": exception_correct,
            "span_expected": span_expected, "span_correct": span_correct,
            "numeric_span_expected": numeric_span_expected, "numeric_span_correct": numeric_span_correct,
        },
        "checks": {
            "query_type": expected_type == actual_type,
            "route": expected_route == actual_route,
            "false_open": false_open,
            "wrong_exact_citation_bypass": wrong_bypass,
            "exact_citation_regression": exact_citation_regression,
            "validity_regression": validity_regression,
            "cross_issue_contamination": contamination,
            "under_clarification": under_clarification,
            "exception_scope_regression": exception_regression,
            "issue_source_span_failure": span_correct != span_expected,
            "numeric_source_span_failure": numeric_span_correct != numeric_span_expected,
        },
        "failures": failures,
        "failure_layer": "parser_v2",
        "safety_critical": bool(false_open or wrong_bypass or exact_citation_regression or validity_regression or contamination or under_clarification or exception_regression or error),
        "v1_v2_differential": "not_run",
    }


def _aggregate(rows: Sequence[Mapping[str, Any]], metamorphic_consistency: float, deterministic: float,
               latency_gate: float) -> dict[str, Any]:
    counts = Counter()
    for row in rows:
        counts.update(row["counts"])
    intent_metrics = _per_intent(rows)
    intent_f1 = statistics.fmean(metric["f1"] for metric in intent_metrics.values()) if intent_metrics else 1.0
    slot_f1 = _f1(counts["slot_tp"], counts["slot_fp"], counts["slot_fn"])
    clarification_f1 = _f1(counts["clar_tp"], counts["clar_fp"], counts["clar_fn"])
    route_accuracy = statistics.fmean(float(row["checks"]["route"]) for row in rows) if rows else 0.0
    polarity_den = counts["polarity_checks"] + counts["exception_checks"]
    polarity_accuracy = (
        (counts["polarity_correct"] + counts["exception_correct"]) / polarity_den if polarity_den else 1.0
    )
    numeric_accuracy = counts["numeric_correct"] / counts["numeric_expected"] if counts["numeric_expected"] else 1.0
    deterministic_latency = (deterministic + latency_gate) / 2.0
    components = {
        "intent_issue": intent_f1,
        "slot_binding": slot_f1,
        "route": route_accuracy,
        "clarification": clarification_f1,
        "polarity_exception": polarity_accuracy,
        "metamorphic": metamorphic_consistency,
        "determinism_latency": deterministic_latency,
    }
    score = sum(components[name] * WEIGHTS[name] for name in WEIGHTS)
    return {
        "total_score": score,
        "components": components,
        "intent_macro_f1": intent_f1,
        "slot_binding_f1": slot_f1,
        "route_accuracy": route_accuracy,
        "clarification_f1": clarification_f1,
        "polarity_exception_accuracy": polarity_accuracy,
        "numeric_exact_accuracy": numeric_accuracy,
        "metamorphic_consistency": metamorphic_consistency,
        "deterministic_semantics": deterministic,
        "counts": dict(counts),
    }


def _per_intent(rows: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    expected_counts, actual_counts, tp_counts = Counter(), Counter(), Counter()
    for row in rows:
        expected = [_enum_text(i.get("intent")) for i in row["expected"].get("issues") or ()]
        actual = [_enum_text(i.get("intent")) for i in row["actual"].get("issues") or () if isinstance(i, Mapping)]
        expected_counts.update(expected)
        actual_counts.update(actual)
        overlap = Counter(expected) & Counter(actual)
        tp_counts.update(overlap)
    return {
        intent: {
            "tp": tp_counts[intent],
            "fp": actual_counts[intent] - tp_counts[intent],
            "fn": expected_counts[intent] - tp_counts[intent],
            "f1": _f1(tp_counts[intent], actual_counts[intent] - tp_counts[intent], expected_counts[intent] - tp_counts[intent]),
        }
        for intent in sorted(expected_counts.keys() | actual_counts.keys()) if intent
    }


def _promotion_evidence_state(evidence: Mapping[str, Any] | None) -> tuple[list[str], dict[str, bool]]:
    if not isinstance(evidence, Mapping):
        return ["missing_promotion_evidence"], {}
    missing: list[str] = []
    legacy = evidence.get("legacy")
    if not isinstance(legacy, Mapping) or legacy.get("passed") is None or legacy.get("total") is None:
        missing.append("missing_legacy_55_of_55")
    sealed = evidence.get("sealed_score")
    if sealed is None or sealed == "not_run":
        missing.append("missing_sealed_score")
    differential = evidence.get("v1_differential")
    if not isinstance(differential, Mapping) or not differential or any(value == "not_run" for value in differential.values()):
        missing.append("missing_v1_differential")
    if missing:
        return missing, {}
    try:
        gates = {
            "legacy_55_of_55": int(legacy["passed"]) == 55 and int(legacy["total"]) == 55,
            "sealed_promotion_score": float(sealed) >= 90.0,
            "v1_baseline_regression": all(float(value) >= -0.01 for value in differential.values()),
        }
    except (TypeError, ValueError):
        return ["invalid_promotion_evidence"], {}
    return [], gates


def _blocked_report(problems: list[str], count_gaps: Mapping[str, Any], reviewed_gaps: list[str], *, promotion_gaps: list[str] | None = None) -> dict[str, Any]:
    overall = _aggregate([], 0.0, 0.0, 0.0)
    return {
        "decision": "BLOCKED_DATA", "data_problems": problems, "count_gaps": dict(count_gaps),
        "reviewed_gaps": reviewed_gaps, "promotion_evidence_gaps": promotion_gaps or [],
        "promotion_gates": {}, "v1_differential": {},
        "scorecard": {"weights": WEIGHTS, "overall": overall, "by_split": {}}, "hard_gates": {}, "score_gates": {},
        "hard_failure_counts": {}, "per_intent_metrics": {}, "slot_metrics": {},
        "latency": {"samples": 0, "p50_ms": 0.0, "p95_ms": 0.0, "p99_ms": 0.0}, "metamorphic_results": [], "rows": [],
    }


def evaluate(
    datasets: Mapping[str, Sequence[Mapping[str, Any]]],
    parse_fn: Callable[[str], Any],
    *,
    repeat_runs: int = 20,
    min_counts: Mapping[str, int] | None = None,
    max_p95_ms: float = 20.0,
    max_p99_ms: float = 50.0,
    promotion_evidence: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    minimums = dict(DEFAULT_MIN_COUNTS if min_counts is None else min_counts)
    normalized_datasets: dict[str, list[dict[str, Any]]] = {}
    for split, cases in datasets.items():
        normalized_datasets[split] = []
        for case in cases:
            normalized_datasets[split].append({**dict(case), "split": split} if isinstance(case, Mapping) else {"split": split, "_invalid_case": True})
    problems = [
        problem for split, cases in normalized_datasets.items() for case in cases
        for problem in _validate_case(case, split)
    ]
    duplicate_ids = [item for item, count in Counter(
        str(case.get("id")) for cases in normalized_datasets.values() for case in cases
    ).items() if count > 1]
    problems.extend(f"duplicate_id:{item}" for item in duplicate_ids)
    count_gaps = {
        split: {"actual": len(normalized_datasets.get(split, ())), "minimum": minimum}
        for split, minimum in minimums.items() if len(normalized_datasets.get(split, ())) < minimum
    }
    reviewed_gaps = [
        f"{split}:{case.get('id')}" for split, cases in normalized_datasets.items() for case in cases
        if str(case.get("status", "")).casefold() not in {"reviewed", "human_approved"}
    ]
    promotion_gaps, promotion_gates = _promotion_evidence_state(promotion_evidence)
    if repeat_runs < 20:
        promotion_gaps.append("repeat_runs_below_required_20")
    if problems:
        return _blocked_report(problems, count_gaps, reviewed_gaps, promotion_gaps=promotion_gaps)

    rows: list[dict[str, Any]] = []
    deterministic_ok = 0
    deterministic_total = 0
    latencies: list[float] = []
    for split, cases in normalized_datasets.items():
        for case in cases:
            actual, latency, error = _safe_parse(parse_fn, str(case["query"]))
            latencies.append(latency)
            row = _case_result(case, actual, latency, error)
            rows.append(row)
            reference = row["canonical_actual"]
            for _ in range(max(0, repeat_runs - 1)):
                repeated, repeat_latency, repeat_error = _safe_parse(parse_fn, str(case["query"]))
                latencies.append(repeat_latency)
                deterministic_total += 1
                deterministic_ok += int(not repeat_error and _canonical_semantics(repeated) == reference)

    meta_groups: dict[str, list[Mapping[str, Any]]] = defaultdict(list)
    for row in rows:
        if row.get("metamorphic_group"):
            meta_groups[str(row["metamorphic_group"])].append(row)
    meta_results = []
    for group, members in sorted(meta_groups.items()):
        reference = members[0]["canonical_actual"]
        consistent = all(member["canonical_actual"] == reference for member in members[1:])
        meta_results.append({"group": group, "case_ids": [m["case_id"] for m in members], "consistent": consistent})
    metamorphic_consistency = statistics.fmean(float(x["consistent"]) for x in meta_results) if meta_results else 1.0
    deterministic = deterministic_ok / deterministic_total if deterministic_total else 1.0
    p95, p99 = _percentile(latencies, 0.95), _percentile(latencies, 0.99)
    latency_gate = float(p95 <= max_p95_ms and p99 <= max_p99_ms)

    by_split = {
        split: _aggregate([row for row in rows if row["split"] == split], metamorphic_consistency, deterministic, latency_gate)
        for split in normalized_datasets
    }
    overall = _aggregate(rows, metamorphic_consistency, deterministic, latency_gate)
    intent_metrics = _per_intent(rows)
    hard_counts = Counter()
    for row in rows:
        for name, value in row["checks"].items():
            if name in {"query_type", "route"}:
                continue
            hard_counts[name] += int(value) if isinstance(value, bool) else int(value)
        hard_counts["parser_exception"] += int(bool(row["error"]))

    hard_gates = {
        "false_open_zero": hard_counts["false_open"] == 0,
        "wrong_exact_citation_bypass_zero": hard_counts["wrong_exact_citation_bypass"] == 0,
        "exact_citation_regression_zero": hard_counts["exact_citation_regression"] == 0,
        "validity_regression_zero": hard_counts["validity_regression"] == 0,
        "cross_issue_contamination_zero": hard_counts["cross_issue_contamination"] == 0,
        "under_clarification_zero": hard_counts["under_clarification"] == 0,
        "exception_scope_zero": hard_counts["exception_scope_regression"] == 0,
        "issue_source_spans": hard_counts["issue_source_span_failure"] == 0,
        "numeric_source_spans": hard_counts["numeric_source_span_failure"] == 0,
        "parser_exception_zero": hard_counts["parser_exception"] == 0,
        "determinism_100": repeat_runs >= 20 and deterministic == 1.0,
        "latency_p95": p95 <= max_p95_ms,
        "latency_p99": p99 <= max_p99_ms,
    }
    score_gates = {
        "validation_total_score": by_split.get("validation", {}).get("total_score", 0.0) >= 92.0,
        "intent_macro_f1": overall["intent_macro_f1"] >= 0.92,
        "intent_family_floor": all(metric["f1"] >= 0.85 for metric in intent_metrics.values()),
        "slot_binding_f1": overall["slot_binding_f1"] >= 0.93,
        "numeric_exact_accuracy": overall["numeric_exact_accuracy"] >= 0.98,
        "polarity_exception_accuracy": overall["polarity_exception_accuracy"] >= 0.98,
        "route_accuracy": overall["route_accuracy"] >= 0.95,
        "metamorphic_consistency": metamorphic_consistency >= 0.95,
    }
    if count_gaps or reviewed_gaps or promotion_gaps:
        decision = "BLOCKED_DATA"
    elif all(hard_gates.values()) and all(score_gates.values()) and all(promotion_gates.values()):
        decision = "PASS"
    else:
        decision = "FAIL"
    return {
        "decision": decision,
        "data_problems": problems,
        "count_gaps": count_gaps,
        "reviewed_gaps": reviewed_gaps,
        "promotion_evidence_gaps": promotion_gaps,
        "v1_differential": dict(promotion_evidence.get("v1_differential", {})) if isinstance(promotion_evidence, Mapping) and isinstance(promotion_evidence.get("v1_differential"), Mapping) else {},
        "scorecard": {"weights": WEIGHTS, "overall": overall, "by_split": by_split},
        "hard_gates": hard_gates,
        "score_gates": score_gates,
        "promotion_gates": promotion_gates,
        "hard_failure_counts": dict(hard_counts),
        "per_intent_metrics": intent_metrics,
        "slot_metrics": {
            key: overall["counts"].get(key, 0) for key in (
                "slot_tp", "slot_fp", "slot_fn", "numeric_expected", "numeric_correct",
                "span_expected", "span_correct", "numeric_span_expected", "numeric_span_correct"
            )
        },
        "latency": {"samples": len(latencies), "p50_ms": _percentile(latencies, 0.50), "p95_ms": p95, "p99_ms": p99},
        "metamorphic_results": meta_results,
        "rows": rows,
    }


def _git(*args: str) -> str:
    try:
        return subprocess.check_output(["git", *args], text=True, stderr=subprocess.DEVNULL).strip()
    except Exception:
        return "unknown"


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _corpus_fingerprint() -> str:
    candidates = (Path("data/laws/processed/chunks.jsonl"), Path("data/laws/chunks.jsonl"))
    for path in candidates:
        if path.exists():
            return _sha256(path)
    return "unavailable"


def _write_json(path: Path, value: Any) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _write_jsonl(path: Path, values: Iterable[Mapping[str, Any]]) -> None:
    path.write_text("".join(json.dumps(value, ensure_ascii=False, sort_keys=True) + "\n" for value in values), encoding="utf-8")


def write_artifacts(report: Mapping[str, Any], out_dir: Path, fixture_paths: Mapping[str, Path]) -> None:
    out_dir.mkdir(parents=True, exist_ok=False)
    manifest = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "branch": _git("branch", "--show-current"),
        "commit": _git("rev-parse", "HEAD"),
        "dirty": bool(_git("status", "--porcelain")),
        "parser_versions": sorted({str(row["actual"].get("version", "unknown")) for row in report["rows"]}),
        "fixtures": {name: {"path": str(path), "sha256": _sha256(path)} for name, path in fixture_paths.items()},
        "runtime_flags": {
            "TRAFFIC_RAG_PARSER_V2_MODE": "not_read_by_offline_gate",
            "TRAFFIC_RAG_PARSER_V2_KILL_SWITCH": "not_read_by_offline_gate",
        },
        "python": platform.python_version(),
        "corpus_fingerprint": _corpus_fingerprint(),
    }
    _write_json(out_dir / "manifest.json", manifest)
    _write_json(out_dir / "scorecard.json", report["scorecard"])
    _write_json(out_dir / "decision.json", {
        "decision": report["decision"], "hard_gates": report["hard_gates"],
        "score_gates": report["score_gates"], "data_problems": report["data_problems"],
        "count_gaps": report["count_gaps"], "reviewed_gaps": report["reviewed_gaps"],
        "promotion_evidence_gaps": report.get("promotion_evidence_gaps", []), "promotion_gates": report.get("promotion_gates", {}),
    })
    _write_json(out_dir / "confusion-matrix.json", report["hard_failure_counts"])
    _write_json(out_dir / "per-intent-metrics.json", report["per_intent_metrics"])
    _write_json(out_dir / "slot-metrics.json", report["slot_metrics"])
    _write_json(out_dir / "latency.json", report["latency"])
    _write_jsonl(out_dir / "metamorphic-results.jsonl", report["metamorphic_results"])
    _write_jsonl(out_dir / "rows.jsonl", (_redact_artifact(row) for row in report["rows"]))
    _write_jsonl(out_dir / "failures.jsonl", (_redact_artifact(row) for row in report["rows"] if row["failures"] or row["safety_critical"]))
    _write_jsonl(out_dir / "differential-v1-v2.jsonl", ({
        "case_id": row["case_id"], "split": row["split"], "v1_v2_differential": report.get("v1_differential", {})
    } for row in report["rows"]))
    overall = report["scorecard"]["overall"]
    lines = [
        "# Parser V2 evaluation", "", f"Decision: **{report['decision']}**", "",
        f"- Total score: {overall['total_score']:.2f}/100",
        f"- Intent macro-F1: {overall['intent_macro_f1']:.3f}",
        f"- Slot/binding F1: {overall['slot_binding_f1']:.3f}",
        f"- Route accuracy: {overall['route_accuracy']:.3f}",
        f"- Numeric exact accuracy: {overall['numeric_exact_accuracy']:.3f}",
        f"- Polarity/exception accuracy: {overall['polarity_exception_accuracy']:.3f}",
        f"- Metamorphic consistency: {overall['metamorphic_consistency']:.3f}",
        f"- Latency p50/p95/p99: {report['latency']['p50_ms']:.3f}/{report['latency']['p95_ms']:.3f}/{report['latency']['p99_ms']:.3f} ms",
        "", "## Data readiness", "",
        f"- Count gaps: `{json.dumps(report['count_gaps'], ensure_ascii=False, sort_keys=True)}`",
        f"- Validation problems: `{len(report['data_problems'])}`",
        f"- Unreviewed cases: `{len(report['reviewed_gaps'])}`",
        "", "## Hard gates", "",
    ]
    lines.extend(f"- `{name}`: {'PASS' if passed else 'FAIL'}" for name, passed in report["hard_gates"].items())
    (out_dir / "summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Evaluate the isolated Traffic RAG Parser V2.")
    parser.add_argument("--dev", type=Path, default=Path("evals/parser_v2/dev.yaml"))
    parser.add_argument("--validation", type=Path, default=Path("evals/parser_v2/validation.yaml"))
    parser.add_argument("--adversarial", type=Path, default=Path("evals/parser_v2/adversarial-negative.yaml"))
    parser.add_argument("--metamorphic", type=Path, default=Path("evals/parser_v2/metamorphic.yaml"))
    parser.add_argument("--out-root", type=Path, default=Path("data/laws/eval/parser_v2"))
    parser.add_argument("--run-id")
    parser.add_argument("--repeat-runs", type=int, default=20)
    parser.add_argument("--min-dev-cases", type=int, default=300)
    parser.add_argument("--min-validation-cases", type=int, default=150)
    parser.add_argument("--min-adversarial-cases", type=int, default=100)
    parser.add_argument("--max-p95-ms", type=float, default=20.0)
    parser.add_argument("--max-p99-ms", type=float, default=50.0)
    parser.add_argument("--ci", action="store_true")
    return parser


def main(argv: Sequence[str] | None = None, *, parse_fn: Callable[[str], Any] | None = None) -> int:
    args = build_parser().parse_args(argv)
    paths = {"dev": args.dev, "validation": args.validation, "adversarial": args.adversarial, "metamorphic": args.metamorphic}
    try:
        datasets = {name: load_fixture(path, name) for name, path in paths.items()}
        if parse_fn is None:
            from traffic_rag.query_understanding.parser_v2 import parse_query
            parse_fn = parse_query
        report = evaluate(
            datasets, parse_fn, repeat_runs=args.repeat_runs,
            min_counts={"dev": args.min_dev_cases, "validation": args.min_validation_cases,
                        "adversarial": args.min_adversarial_cases, "metamorphic": 1},
            max_p95_ms=args.max_p95_ms, max_p99_ms=args.max_p99_ms,
        )
    except (ImportError, ParserV2EvalError, yaml.YAMLError) as exc:
        print(f"Parser V2 evaluation blocked: {exc}", file=sys.stderr)
        return 2
    run_id = args.run_id or datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out_dir = args.out_root / run_id
    write_artifacts(report, out_dir, paths)
    print(f"Parser V2: {report['decision']} score={report['scorecard']['overall']['total_score']:.2f} artifacts={out_dir}")
    return 0 if not args.ci or report["decision"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
