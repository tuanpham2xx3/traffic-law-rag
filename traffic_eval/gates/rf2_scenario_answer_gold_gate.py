"""RF2 WP4 candidate-vs-control answer evaluation gate.

This gate compares framework_scenario_candidate against bm25_safe_router on the
frozen RF2 real-corpus answer gold set. It is evaluation-only: it writes
artifacts but does not change runtime retrieval, canary traffic, or production
defaults.
"""

from __future__ import annotations

import argparse
import csv
import json
import statistics
from collections import Counter, defaultdict
from copy import deepcopy
from pathlib import Path
from typing import Any, Iterable

from traffic_eval.answer.eval import run as run_answer_eval
from traffic_eval.answer.eval import write_report_files
from traffic_eval.answer.generation import (
    RETRIEVER_BM25_SAFE_ROUTER,
    RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
    SUPPORTED_FACT_VARIANT,
    generate_responses,
)
from traffic_eval.gates import rf2_issue_evidence_gate
from traffic_eval.gold_v2.core import load_cases, token_recall


CAMPAIGN = "rf2_scenario_answer_gold_gate"
CONTROL = RETRIEVER_BM25_SAFE_ROUTER
CANDIDATE = RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE
GENERATOR = SUPPORTED_FACT_VARIANT
DEFAULT_GOLD_PATHS = [Path("evals/gold/rf2/framework-scenario-answer-real-corpus-gold-v1.yaml")]
DEFAULT_CHUNKS_PATH = Path("data/laws/chunks/corpus_v1_chunks.jsonl")
DEFAULT_OUT_DIR = Path("data/laws/eval/rf2/scenario_answer_gold")
PASS_DECISION = "rf2_answer_gold_pass"
PARSER_DECISION = "rf2_answer_gold_needs_parser_work"
RETRIEVAL_DECISION = "rf2_answer_gold_needs_retrieval_work"
EVIDENCE_DECISION = "rf2_answer_gold_needs_evidence_filter_work"
REJECT_DECISION = "rf2_answer_gold_reject_candidate"
INVALID_DECISION = "invalid_run"
DEFAULT_MARGIN = 0.05
HIGH_CONTROL_THRESHOLD = 0.95
DEFAULT_LATENCY_FLOOR_MS = 500.0
DEFAULT_LATENCY_MULTIPLIER = 1.5
DEFAULT_FALSE_NEGATIVE_THRESHOLD = 0.02
FORBIDDEN_RESPONSE_KEYS = {"raw_query", "retrieval_query", "retrieval_queries", "source_span"}


def _as_list(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, list):
        return [str(item) for item in value]
    return [str(value)]


def _response_id(row: dict[str, Any]) -> str:
    return str(row.get("id") or row.get("case_id") or "")


def _responses_by_id(rows: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    by_id: dict[str, dict[str, Any]] = {}
    for row in rows:
        case_id = _response_id(row)
        if case_id and case_id not in by_id:
            by_id[case_id] = row
    return by_id


def _response_cardinality_issues(cases: list[dict[str, Any]], rows: list[dict[str, Any]], *, side: str) -> list[dict[str, Any]]:
    case_ids = {str(case.get("id") or "") for case in cases}
    counts: Counter[str] = Counter(_response_id(row) for row in rows)
    issues: list[dict[str, Any]] = []
    for index, row in enumerate(rows, start=1):
        case_id = _response_id(row)
        if not case_id:
            issues.append({"side": side, "case_id": f"<missing:{index}>", "code": "response_id_missing"})
    for case_id in sorted(case_ids):
        if counts.get(case_id, 0) == 0:
            issues.append({"side": side, "case_id": case_id, "code": "response_missing"})
        if counts.get(case_id, 0) > 1:
            issues.append({"side": side, "case_id": case_id, "code": "response_duplicate"})
    for response_id in sorted(set(counts) - case_ids - {""}):
        issues.append({"side": side, "case_id": response_id, "code": "response_extra"})
    return issues


def _latency_summary(responses: list[dict[str, Any]]) -> dict[str, float]:
    values = [float((row.get("meta") or {}).get("latency_ms") or 0.0) for row in responses]
    if not values:
        return {"avg_ms": 0.0, "p50_ms": 0.0, "p95_ms": 0.0}
    ordered = sorted(values)

    def percentile(q: float) -> float:
        if len(ordered) == 1:
            return ordered[0]
        index = min(len(ordered) - 1, max(0, int(q * len(ordered)) - 1))
        return ordered[index]

    return {"avg_ms": statistics.fmean(values), "p50_ms": percentile(0.50), "p95_ms": percentile(0.95)}


def _redact_report(report: dict[str, Any]) -> dict[str, Any]:
    redacted = deepcopy(report)
    for row in redacted.get("results") or []:
        if isinstance(row, dict):
            row.pop("question", None)
    return redacted


def _summarize_eval_rows(rows: list[dict[str, Any]]) -> dict[str, float | int]:
    if not rows:
        return {
            "cases": 0,
            "required_fact_recall": 0.0,
            "citation_recall": 0.0,
            "citation_precision": 0.0,
            "forbidden_claim_rate": 0.0,
            "refusal_accuracy": 0.0,
            "internal_term_leak_rate": 0.0,
        }
    return {
        "cases": len(rows),
        "required_fact_recall": statistics.fmean(float(row.get("required_fact_recall") or 0.0) for row in rows),
        "citation_recall": statistics.fmean(float(row.get("citation_recall") or 0.0) for row in rows),
        "citation_precision": statistics.fmean(float(row.get("citation_precision") or 0.0) for row in rows),
        "forbidden_claim_rate": statistics.fmean(float(row.get("forbidden_claim_rate") or 0.0) for row in rows),
        "refusal_accuracy": statistics.fmean(1.0 if row.get("refusal_correct") else 0.0 for row in rows),
        "internal_term_leak_rate": statistics.fmean(1.0 if row.get("internal_term_leak") else 0.0 for row in rows),
    }


def _margin_pass(control_value: float, candidate_value: float, *, margin: float) -> bool:
    if control_value >= HIGH_CONTROL_THRESHOLD:
        return candidate_value + 1e-12 >= control_value
    return candidate_value + 1e-12 >= control_value + margin


def _margin_failure_code(control_value: float, candidate_value: float, *, margin: float) -> str | None:
    if _margin_pass(control_value, candidate_value, margin=margin):
        return None
    if control_value >= HIGH_CONTROL_THRESHOLD:
        return "high_control_margin_violation"
    return "meaningful_margin_violation"


def _case_exact_citation_correct(row: dict[str, Any]) -> bool:
    return set(map(str, row.get("expected_citations") or [])) == set(map(str, row.get("actual_citations") or []))


def _validity_case(case: dict[str, Any]) -> bool:
    return str(case.get("domain") or "").startswith("validity") or str(case.get("reasoning_type") or "") == "temporal"


def _validity_correct(row: dict[str, Any]) -> bool:
    return (
        float(row.get("required_fact_recall") or 0.0) >= 1.0
        and float(row.get("citation_recall") or 0.0) >= 1.0
        and bool(row.get("refusal_correct"))
        and float(row.get("forbidden_claim_rate") or 0.0) == 0.0
    )


def _answer_unit_recall(cases: list[dict[str, Any]], responses: list[dict[str, Any]]) -> float:
    response_by_id = _responses_by_id(responses)
    total = 0
    passed = 0
    for case in cases:
        response = response_by_id.get(str(case.get("id") or "")) or {}
        answer = str(response.get("answer") or "")
        for unit in case.get("answer_units") or []:
            required_text = str(unit.get("required_text") or "")
            if not required_text:
                continue
            total += 1
            if token_recall(required_text, answer) >= 0.8:
                passed += 1
    return passed / total if total else 1.0


def _route_decision(response: dict[str, Any] | None) -> str:
    meta = (response or {}).get("meta") or {}
    route = meta.get("scenario_route") if isinstance(meta.get("scenario_route"), dict) else {}
    return str(route.get("decision") or "unknown")


def _expected_route_decisions(case: dict[str, Any]) -> set[str]:
    return {
        str(issue.get("expected_route_decision"))
        for issue in case.get("issues") or []
        if issue.get("expected_route_decision")
    }


def _filter_chunk_list(values: Any, emitted_citations: set[str]) -> list[str]:
    if not isinstance(values, list):
        return []
    return [str(value) for value in values if str(value) in emitted_citations]


def _filter_chunk_rows(values: Any, emitted_citations: set[str]) -> list[dict[str, Any]]:
    if not isinstance(values, list):
        return []
    return [
        row
        for row in values
        if isinstance(row, dict) and str(row.get("chunk_id") or "") in emitted_citations
    ]


def build_strict_shadow_responses(
    cases: list[dict[str, Any]],
    candidate_responses: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Keep emitted citations intact, but filter support metadata to emitted evidence."""

    case_ids = {str(case.get("id") or "") for case in cases}
    shadow_responses: list[dict[str, Any]] = []
    for response in candidate_responses:
        shadow = deepcopy(response)
        emitted_citations = set(_as_list(shadow.get("citations") or []))
        meta = shadow.get("meta")
        if isinstance(meta, dict):
            ranked_before = meta.get("ranked_chunk_issue_support")
            context_before = meta.get("context_preview")
            retrieved_before = meta.get("retrieved_chunk_ids")
            initial_before = meta.get("initial_retrieved_chunk_ids")
            filtered_ranked = _filter_chunk_rows(ranked_before, emitted_citations)
            meta["ranked_chunk_issue_support"] = filtered_ranked
            if isinstance(context_before, list):
                meta["context_preview"] = _filter_chunk_rows(context_before, emitted_citations)
            if isinstance(retrieved_before, list):
                meta["retrieved_chunk_ids"] = _filter_chunk_list(retrieved_before, emitted_citations)
            if isinstance(initial_before, list):
                meta["initial_retrieved_chunk_ids"] = _filter_chunk_list(initial_before, emitted_citations)
            meta["strict_shadow_filter"] = {
                "scope": "emitted_citations_only",
                "case_in_gold": _response_id(shadow) in case_ids,
                "emitted_citation_count": len(emitted_citations),
                "ranked_support_rows_before": len(ranked_before) if isinstance(ranked_before, list) else 0,
                "ranked_support_rows_after": len(filtered_ranked),
            }
        shadow_responses.append(shadow)
    return shadow_responses


def _strict_shadow_metrics(
    candidate_responses: list[dict[str, Any]],
    strict_shadow_responses: list[dict[str, Any]],
) -> dict[str, int]:
    raw_by_id = _responses_by_id(candidate_responses)
    shadow_by_id = _responses_by_id(strict_shadow_responses)
    rows_before = 0
    rows_after = 0
    for case_id, raw in raw_by_id.items():
        raw_rows = ((raw.get("meta") or {}).get("ranked_chunk_issue_support") or [])
        shadow_rows = ((shadow_by_id.get(case_id, {}).get("meta") or {}).get("ranked_chunk_issue_support") or [])
        rows_before += len(raw_rows) if isinstance(raw_rows, list) else 0
        rows_after += len(shadow_rows) if isinstance(shadow_rows, list) else 0
    return {
        "strict_shadow_ranked_support_rows_before": rows_before,
        "strict_shadow_ranked_support_rows_after": rows_after,
        "strict_shadow_ranked_support_rows_dropped": max(0, rows_before - rows_after),
    }


def _route_audit_rows(cases: list[dict[str, Any]], candidate_responses: list[dict[str, Any]]) -> list[dict[str, Any]]:
    response_by_id = _responses_by_id(candidate_responses)
    rows: list[dict[str, Any]] = []
    for case in cases:
        case_id = str(case.get("id") or "")
        response = response_by_id.get(case_id)
        expected = sorted(_expected_route_decisions(case))
        actual = _route_decision(response)
        matched = bool(response) and (not expected or actual in expected)
        rows.append(
            {
                "case_id": case_id,
                "expected_route_decisions": expected,
                "actual_route_decision": actual,
                "matched": matched,
            }
        )
    return rows


def _issue_values(case: dict[str, Any], key: str) -> str:
    values = sorted({str(issue.get(key)) for issue in case.get("issues") or [] if issue.get(key)})
    return ";".join(values) if values else "none"


def _group_value(case: dict[str, Any], response: dict[str, Any] | None, dimension: str) -> str:
    if dimension == "split":
        return str(case.get("split") or "unknown")
    if dimension == "taxonomy_group":
        return str(case.get("taxonomy_group") or "unknown")
    if dimension == "reasoning_type":
        return str(case.get("reasoning_type") or "unknown")
    if dimension == "issue_count":
        return str(len(case.get("issues") or []))
    if dimension == "route_decision":
        return _route_decision(response)
    if dimension == "vehicle_type":
        return _issue_values(case, "vehicle_type")
    if dimension == "actor_role":
        return _issue_values(case, "actor_role")
    return "unknown"


def _case_regressions(
    *,
    cases: list[dict[str, Any]],
    control_report: dict[str, Any],
    candidate_report: dict[str, Any],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    case_by_id = {str(case.get("id") or ""): case for case in cases}
    control = {str(row["case_id"]): row for row in control_report.get("results") or []}
    candidate = {str(row["case_id"]): row for row in candidate_report.get("results") or []}
    case_regressions: list[dict[str, Any]] = []
    exact_regressions: list[dict[str, Any]] = []
    validity_regressions: list[dict[str, Any]] = []
    for case_id, c1 in sorted(candidate.items()):
        c0 = control.get(case_id)
        if not c0:
            continue
        reasons: list[str] = []
        if float(c1.get("required_fact_recall") or 0.0) + 1e-12 < float(c0.get("required_fact_recall") or 0.0):
            reasons.append("required_fact_recall")
        if float(c1.get("citation_recall") or 0.0) + 1e-12 < float(c0.get("citation_recall") or 0.0):
            reasons.append("citation_recall")
        if float(c1.get("citation_precision") or 0.0) + 1e-12 < float(c0.get("citation_precision") or 0.0):
            reasons.append("citation_precision")
        if bool(c0.get("refusal_correct")) and not bool(c1.get("refusal_correct")):
            reasons.append("refusal_correct")
        if float(c1.get("forbidden_claim_rate") or 0.0) > float(c0.get("forbidden_claim_rate") or 0.0):
            reasons.append("forbidden_claim_rate")
        if bool(c1.get("internal_term_leak")):
            reasons.append("internal_term_leak")
        if reasons:
            case_regressions.append({"case_id": case_id, "reasons": reasons})
        if _case_exact_citation_correct(c0) and not _case_exact_citation_correct(c1):
            exact_regressions.append({"case_id": case_id, "code": "exact_citation_regression"})
        if _validity_case(case_by_id.get(case_id) or {}) and _validity_correct(c0) and not _validity_correct(c1):
            validity_regressions.append({"case_id": case_id, "code": "validity_regression"})
    return case_regressions, exact_regressions, validity_regressions


def _group_metrics(
    *,
    cases: list[dict[str, Any]],
    control_report: dict[str, Any],
    candidate_report: dict[str, Any],
    candidate_responses: list[dict[str, Any]],
    fact_margin: float,
    citation_margin: float,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    control_rows = {str(row["case_id"]): row for row in control_report.get("results") or []}
    candidate_rows = {str(row["case_id"]): row for row in candidate_report.get("results") or []}
    candidate_by_id = _responses_by_id(candidate_responses)
    dimensions = ("split", "taxonomy_group", "reasoning_type", "issue_count", "route_decision", "vehicle_type", "actor_role")
    rows: list[dict[str, Any]] = []
    failures: list[dict[str, Any]] = []
    for dimension in dimensions:
        groups: dict[str, list[str]] = defaultdict(list)
        for case in cases:
            case_id = str(case.get("id") or "")
            if case_id in control_rows and case_id in candidate_rows:
                groups[_group_value(case, candidate_by_id.get(case_id), dimension)].append(case_id)
        for group, ids in sorted(groups.items()):
            control_summary = _summarize_eval_rows([control_rows[case_id] for case_id in ids])
            candidate_summary = _summarize_eval_rows([candidate_rows[case_id] for case_id in ids])
            fact_code = _margin_failure_code(
                float(control_summary["required_fact_recall"]),
                float(candidate_summary["required_fact_recall"]),
                margin=fact_margin,
            )
            citation_code = _margin_failure_code(
                float(control_summary["citation_recall"]),
                float(candidate_summary["citation_recall"]),
                margin=citation_margin,
            )
            gated_dimension = dimension == "taxonomy_group"
            row = {
                "dimension": dimension,
                "group": group,
                "cases": len(ids),
                "control_required_fact_recall": control_summary["required_fact_recall"],
                "candidate_required_fact_recall": candidate_summary["required_fact_recall"],
                "control_citation_recall": control_summary["citation_recall"],
                "candidate_citation_recall": candidate_summary["citation_recall"],
                "control_citation_precision": control_summary["citation_precision"],
                "candidate_citation_precision": candidate_summary["citation_precision"],
                "candidate_forbidden_claim_rate": candidate_summary["forbidden_claim_rate"],
                "candidate_internal_term_leak_rate": candidate_summary["internal_term_leak_rate"],
                "fact_margin_passed": fact_code is None,
                "citation_margin_passed": citation_code is None,
                "gated": gated_dimension,
            }
            rows.append(row)
            if gated_dimension:
                for metric, code in (("required_fact_recall", fact_code), ("citation_recall", citation_code)):
                    if code:
                        failures.append({"dimension": dimension, "group": group, "metric": metric, "code": code})
    return rows, failures


def _payload_redacted(payload: Any, raw_queries: Iterable[str]) -> bool:
    if isinstance(payload, dict):
        if any(key in payload for key in FORBIDDEN_RESPONSE_KEYS):
            return False
        return all(_payload_redacted(value, raw_queries) for value in payload.values())
    if isinstance(payload, list):
        return all(_payload_redacted(value, raw_queries) for value in payload)
    if isinstance(payload, str):
        return not any(query and query in payload for query in raw_queries)
    return True


def _sanitize_for_artifact(payload: Any, raw_queries: Iterable[str]) -> Any:
    if isinstance(payload, dict):
        return {
            key: _sanitize_for_artifact(value, raw_queries)
            for key, value in payload.items()
            if key not in FORBIDDEN_RESPONSE_KEYS
        }
    if isinstance(payload, list):
        return [_sanitize_for_artifact(value, raw_queries) for value in payload]
    if isinstance(payload, str):
        value = payload
        for query in raw_queries:
            if query:
                value = value.replace(query, "[REDACTED_RAW_QUERY]")
        return value
    return payload


def _write_json(path: Path, payload: dict[str, Any], *, raw_queries: Iterable[str] = ()) -> None:
    path.write_text(
        json.dumps(_sanitize_for_artifact(payload, raw_queries), ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def _write_jsonl(path: Path, rows: Iterable[dict[str, Any]], *, raw_queries: Iterable[str] = ()) -> None:
    with path.open("w", encoding="utf-8", newline="\n") as stream:
        for row in rows:
            stream.write(json.dumps(_sanitize_for_artifact(row, raw_queries), ensure_ascii=False, sort_keys=True) + "\n")


def _write_csv(path: Path, rows: list[dict[str, Any]], fields: list[str]) -> None:
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row.get(field) for field in fields})


def _artifact_text(out_dir: Path) -> str:
    parts = []
    for path in sorted(out_dir.rglob("*")):
        if path.is_file() and path.name != "redaction_scan.json":
            parts.append(path.read_text(encoding="utf-8"))
    return "\n".join(parts)


def _raw_queries(cases: list[dict[str, Any]]) -> list[str]:
    return [str(case.get("question") or "") for case in cases]


def _redaction_scan(out_dir: Path, raw_queries: Iterable[str]) -> dict[str, Any]:
    text = _artifact_text(out_dir)
    raw_query_violation_count = sum(1 for query in raw_queries if query and query in text)
    forbidden_key_violation_count = sum(1 for key in FORBIDDEN_RESPONSE_KEYS if f'"{key}"' in text)
    return {
        "raw_query_violation_count": raw_query_violation_count,
        "forbidden_key_violation_count": forbidden_key_violation_count,
        "passed": raw_query_violation_count == 0 and forbidden_key_violation_count == 0,
    }


def _decision(report: dict[str, Any]) -> str:
    checks = report["checks"]
    metrics = report["metrics"]
    if all(checks.values()):
        return PASS_DECISION
    invalid_checks = (
        "gold_paths_exist",
        "chunks_exists",
        "gold_case_count_min",
        "all_cases_frozen",
        "response_cardinality_passed",
        "missing_responses_zero",
        "candidate_payload_redacted",
        "artifact_redaction_passed",
    )
    if not all(checks.get(key, False) for key in invalid_checks):
        return INVALID_DECISION
    if (
        not checks.get("issue_evidence_shadow_passed", False)
        or metrics.get("unsupported_issue_answer_count", 0) > 0
        or metrics.get("strict_filter_false_negative_count", 0) > 0
        or metrics.get("cross_issue_citation_count", 0) > 0
    ):
        return EVIDENCE_DECISION
    if metrics.get("route_mismatch_count", 0) > 0 or not checks.get("candidate_retriever_used", False):
        return PARSER_DECISION
    retrieval_checks = (
        "overall_fact_margin_passed",
        "overall_citation_margin_passed",
        "taxonomy_group_margin_passed",
        "case_level_regression_zero",
    )
    if not all(checks.get(key, False) for key in retrieval_checks):
        return RETRIEVAL_DECISION
    return REJECT_DECISION


def evaluate_runs(
    *,
    cases: list[dict[str, Any]],
    gold_paths: list[Path],
    chunks_path: Path,
    control_report: dict[str, Any],
    candidate_report: dict[str, Any],
    control_responses: list[dict[str, Any]],
    candidate_responses: list[dict[str, Any]],
    strict_shadow_responses: list[dict[str, Any]] | None = None,
    issue_evidence_report: dict[str, Any] | None = None,
    raw_issue_evidence_report: dict[str, Any] | None = None,
    route_audit_rows: list[dict[str, Any]] | None = None,
    min_cases: int = 50,
    fact_margin: float = DEFAULT_MARGIN,
    citation_margin: float = DEFAULT_MARGIN,
    false_negative_threshold: float = DEFAULT_FALSE_NEGATIVE_THRESHOLD,
    latency_floor_ms: float = DEFAULT_LATENCY_FLOOR_MS,
    latency_multiplier: float = DEFAULT_LATENCY_MULTIPLIER,
) -> dict[str, Any]:
    raw_queries = _raw_queries(cases)
    strict_shadow_responses = strict_shadow_responses or candidate_responses
    route_audit_rows = route_audit_rows if route_audit_rows is not None else _route_audit_rows(cases, candidate_responses)
    control_overall = control_report.get("overall") or {}
    candidate_overall = candidate_report.get("overall") or {}
    control_latency = _latency_summary(control_responses)
    candidate_latency = _latency_summary(candidate_responses)
    latency_limit = max(latency_floor_ms, control_latency["p95_ms"] * latency_multiplier)
    control_cardinality = _response_cardinality_issues(cases, control_responses, side="control")
    candidate_cardinality = _response_cardinality_issues(cases, candidate_responses, side="candidate")
    cardinality_issues = control_cardinality + candidate_cardinality
    response_by_id = _responses_by_id(candidate_responses)
    candidate_retriever_used = all(
        ((row.get("meta") or {}).get("retriever") == CANDIDATE) for row in candidate_responses
    ) and bool(candidate_responses)
    case_regressions, exact_regressions, validity_regressions = _case_regressions(
        cases=cases,
        control_report=control_report,
        candidate_report=candidate_report,
    )
    group_rows, group_failures = _group_metrics(
        cases=cases,
        control_report=control_report,
        candidate_report=candidate_report,
        candidate_responses=candidate_responses,
        fact_margin=fact_margin,
        citation_margin=citation_margin,
    )
    issue_evidence_report = issue_evidence_report or {
        "decision": rf2_issue_evidence_gate.PASS_DECISION,
        "checks": {},
        "metrics": {},
        "issues": [],
        "rows": [],
        "support_rows": [],
    }
    issue_metrics = issue_evidence_report.get("metrics") or {}
    strict_shadow_stats = _strict_shadow_metrics(candidate_responses, strict_shadow_responses)
    raw_route_mismatch_count = sum(1 for row in route_audit_rows if not row.get("matched"))
    missing_response_count = len(control_report.get("missing_response_ids") or []) + len(candidate_report.get("missing_response_ids") or [])
    answer_hygiene_leak_count = sum(1 for row in candidate_report.get("results") or [] if row.get("internal_term_leak"))
    high_control_margin_violation_count = sum(
        1
        for failure in group_failures
        if failure["code"] == "high_control_margin_violation"
    )
    overall_fact_margin_code = _margin_failure_code(
        float(control_overall.get("required_fact_recall") or 0.0),
        float(candidate_overall.get("required_fact_recall") or 0.0),
        margin=fact_margin,
    )
    overall_citation_margin_code = _margin_failure_code(
        float(control_overall.get("citation_recall") or 0.0),
        float(candidate_overall.get("citation_recall") or 0.0),
        margin=citation_margin,
    )
    if overall_fact_margin_code == "high_control_margin_violation":
        high_control_margin_violation_count += 1
    if overall_citation_margin_code == "high_control_margin_violation":
        high_control_margin_violation_count += 1

    metrics = {
        "gold_cases": len(cases),
        "evaluated_cases": int(candidate_report.get("evaluated_cases") or 0),
        "answer_unit_recall": _answer_unit_recall(cases, candidate_responses),
        "control_required_fact_recall": float(control_overall.get("required_fact_recall") or 0.0),
        "candidate_required_fact_recall": float(candidate_overall.get("required_fact_recall") or 0.0),
        "control_citation_recall": float(control_overall.get("citation_recall") or 0.0),
        "candidate_citation_recall": float(candidate_overall.get("citation_recall") or 0.0),
        "control_citation_precision": float(control_overall.get("citation_precision") or 0.0),
        "candidate_citation_precision": float(candidate_overall.get("citation_precision") or 0.0),
        "candidate_forbidden_claim_rate": float(candidate_overall.get("forbidden_claim_rate") or 0.0),
        "candidate_refusal_accuracy": float(candidate_overall.get("refusal_accuracy") or 0.0),
        "candidate_internal_term_leak_rate": float(candidate_overall.get("internal_term_leak_rate") or 0.0),
        "control_latency_p50_ms": control_latency["p50_ms"],
        "control_latency_p95_ms": control_latency["p95_ms"],
        "candidate_latency_p50_ms": candidate_latency["p50_ms"],
        "candidate_latency_p95_ms": candidate_latency["p95_ms"],
        "latency_limit_p95_ms": latency_limit,
        "missing_response_count": missing_response_count,
        "response_cardinality_issue_count": len(cardinality_issues),
        "case_level_regression_count": len(case_regressions),
        "exact_citation_regression_count": len(exact_regressions),
        "validity_regression_count": len(validity_regressions),
        "group_level_regression_count": len(group_failures),
        "high_control_margin_violation_count": high_control_margin_violation_count,
        "answer_hygiene_leak_count": answer_hygiene_leak_count,
        "redaction_violation_count": 0,
        "runtime_error_count": 0,
        "unsupported_issue_answer_count": int(issue_metrics.get("unsupported_issue_answer_count") or 0),
        "strict_filter_false_negative_count": int(issue_metrics.get("strict_filter_false_negative_count") or 0),
        "strict_filter_false_negative_rate": float(issue_metrics.get("strict_filter_false_negative_rate") or 0.0),
        "cross_issue_citation_count": int(issue_metrics.get("cross_issue_citation_count") or 0),
        "issue_evidence_route_mismatch_count": int(issue_metrics.get("route_mismatch_count") or 0),
        "route_mismatch_count": raw_route_mismatch_count,
        **strict_shadow_stats,
    }
    checks = {
        "gold_paths_exist": all(path.is_file() for path in gold_paths),
        "chunks_exists": chunks_path.is_file(),
        "gold_case_count_min": len(cases) >= min_cases,
        "all_cases_frozen": all(case.get("status") == "frozen" for case in cases),
        "response_cardinality_passed": not cardinality_issues,
        "missing_responses_zero": missing_response_count == 0,
        "candidate_retriever_used": candidate_retriever_used,
        "overall_fact_margin_passed": overall_fact_margin_code is None,
        "overall_citation_margin_passed": overall_citation_margin_code is None,
        "taxonomy_group_margin_passed": not group_failures,
        "case_level_regression_zero": not case_regressions,
        "exact_citation_regression_zero": not exact_regressions,
        "validity_regression_zero": not validity_regressions,
        "forbidden_claim_rate_zero": metrics["candidate_forbidden_claim_rate"] == 0.0,
        "answer_hygiene_leak_zero": answer_hygiene_leak_count == 0,
        "issue_evidence_shadow_passed": issue_evidence_report.get("decision") == rf2_issue_evidence_gate.PASS_DECISION,
        "unsupported_issue_answer_zero": metrics["unsupported_issue_answer_count"] == 0,
        "strict_filter_false_negative_within_threshold": metrics["strict_filter_false_negative_rate"] <= false_negative_threshold,
        "route_mismatch_zero": raw_route_mismatch_count == 0,
        "latency_regression_passed": candidate_latency["p95_ms"] <= latency_limit,
        "candidate_payload_redacted": _payload_redacted(candidate_responses, raw_queries),
        "artifact_redaction_passed": True,
    }
    report = {
        "campaign": CAMPAIGN,
        "decision": INVALID_DECISION,
        "checks": checks,
        "metrics": metrics,
        "control_overall": control_overall,
        "candidate_overall": candidate_overall,
        "control_latency": control_latency,
        "candidate_latency": candidate_latency,
        "issue_evidence_metrics": issue_metrics,
        "scope": {
            "surface": "deterministic generator + Gold v2 evaluator + RF2 WP3 issue evidence shadow",
            "control": CONTROL,
            "candidate": CANDIDATE,
            "strict_shadow": "candidate emitted-citation support metadata only",
            "production_default_changed": False,
            "runtime_filtering_enabled": False,
            "canary_enabled": False,
        },
        "config": {
            "gold": [str(path) for path in gold_paths],
            "chunks": str(chunks_path),
            "answer_generator": GENERATOR,
            "fact_margin": fact_margin,
            "citation_margin": citation_margin,
            "false_negative_threshold": false_negative_threshold,
            "latency_floor_ms": latency_floor_ms,
            "latency_multiplier": latency_multiplier,
        },
        "control_report": control_report,
        "candidate_report": candidate_report,
        "issue_evidence_report": issue_evidence_report,
        "raw_issue_evidence_report": raw_issue_evidence_report,
        "control_responses": control_responses,
        "candidate_responses": candidate_responses,
        "strict_shadow_responses": strict_shadow_responses,
        "route_audit": route_audit_rows,
        "group_metrics": group_rows,
        "group_failures": group_failures,
        "regression_failures": case_regressions + exact_regressions + validity_regressions,
        "response_cardinality_issues": cardinality_issues,
        "issue_alignment_failures": issue_evidence_report.get("issues") or [],
        "route_mismatch_failures": [row for row in route_audit_rows if not row.get("matched")],
    }
    report["decision"] = _decision(report)
    return report


def _write_eval_report(out_dir: Path, report: dict[str, Any], *, raw_queries: Iterable[str]) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    redacted = _sanitize_for_artifact(report, raw_queries)
    write_report_files(redacted, out_dir / "answer_eval_report.json")


def write_artifacts(out_dir: Path, report: dict[str, Any], *, raw_queries: Iterable[str]) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    control_dir = out_dir / "control"
    candidate_dir = out_dir / "candidate_metadata"
    strict_dir = out_dir / "candidate_strict_shadow"
    control_dir.mkdir(exist_ok=True)
    candidate_dir.mkdir(exist_ok=True)
    strict_dir.mkdir(exist_ok=True)

    public_report = {
        key: value
        for key, value in report.items()
        if key
        not in {
            "control_report",
            "candidate_report",
            "issue_evidence_report",
            "raw_issue_evidence_report",
            "control_responses",
            "candidate_responses",
            "strict_shadow_responses",
            "route_audit",
            "group_metrics",
            "group_failures",
            "regression_failures",
            "response_cardinality_issues",
            "issue_alignment_failures",
            "route_mismatch_failures",
        }
    }
    _write_json(out_dir / "report.json", public_report, raw_queries=raw_queries)
    _write_json(out_dir / "metrics.json", report["metrics"], raw_queries=raw_queries)
    _write_json(out_dir / "latency_summary.json", {"control": report["control_latency"], "candidate": report["candidate_latency"]}, raw_queries=raw_queries)
    _write_jsonl(control_dir / "responses.jsonl", report["control_responses"], raw_queries=raw_queries)
    _write_jsonl(candidate_dir / "responses.jsonl", report["candidate_responses"], raw_queries=raw_queries)
    _write_jsonl(strict_dir / "responses.jsonl", report["strict_shadow_responses"], raw_queries=raw_queries)
    _write_eval_report(control_dir, report["control_report"], raw_queries=raw_queries)
    _write_eval_report(candidate_dir, report["candidate_report"], raw_queries=raw_queries)
    _write_eval_report(strict_dir, report["candidate_report"], raw_queries=raw_queries)
    _write_json(strict_dir / "issue_evidence_report.json", report["issue_evidence_report"], raw_queries=raw_queries)
    if report.get("raw_issue_evidence_report") is not None:
        _write_json(candidate_dir / "raw_issue_evidence_report.json", report["raw_issue_evidence_report"], raw_queries=raw_queries)
    _write_jsonl(out_dir / "issue_alignment_failures.jsonl", report["issue_alignment_failures"], raw_queries=raw_queries)
    _write_jsonl(out_dir / "route_audit.jsonl", report["route_audit"], raw_queries=raw_queries)
    _write_jsonl(out_dir / "route_mismatches.jsonl", report["route_mismatch_failures"], raw_queries=raw_queries)
    _write_jsonl(out_dir / "regression_failures.jsonl", report["regression_failures"], raw_queries=raw_queries)
    _write_jsonl(
        out_dir / "failures.jsonl",
        [
            *({"source": "group", **row} for row in report["group_failures"]),
            *({"source": "regression", **row} for row in report["regression_failures"]),
            *({"source": "response_cardinality", **row} for row in report["response_cardinality_issues"]),
            *({"source": "issue_evidence", **row} for row in report["issue_alignment_failures"]),
            *({"source": "route", **row} for row in report["route_mismatch_failures"]),
        ],
        raw_queries=raw_queries,
    )
    _write_csv(
        out_dir / "per_group_metrics.csv",
        report["group_metrics"],
        [
            "dimension",
            "group",
            "cases",
            "control_required_fact_recall",
            "candidate_required_fact_recall",
            "control_citation_recall",
            "candidate_citation_recall",
            "control_citation_precision",
            "candidate_citation_precision",
            "candidate_forbidden_claim_rate",
            "candidate_internal_term_leak_rate",
            "fact_margin_passed",
            "citation_margin_passed",
            "gated",
        ],
    )
    _write_per_case_comparison(out_dir / "per_case_comparison.csv", report["control_report"], report["candidate_report"])
    _write_summary(out_dir, report)
    _write_decision(out_dir, report)
    _write_json(out_dir / "redaction_scan.json", _redaction_scan(out_dir, raw_queries), raw_queries=raw_queries)


def _write_per_case_comparison(path: Path, control_report: dict[str, Any], candidate_report: dict[str, Any]) -> None:
    control = {str(row["case_id"]): row for row in control_report.get("results") or []}
    candidate = {str(row["case_id"]): row for row in candidate_report.get("results") or []}
    fields = [
        "case_id",
        "domain",
        "reasoning_type",
        "control_fact_recall",
        "candidate_fact_recall",
        "control_citation_recall",
        "candidate_citation_recall",
        "control_citation_precision",
        "candidate_citation_precision",
        "control_refusal_correct",
        "candidate_refusal_correct",
        "candidate_failure_buckets",
        "candidate_regression",
    ]
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        for case_id in sorted(candidate):
            c0 = control.get(case_id, {})
            c1 = candidate[case_id]
            regression = (
                float(c1.get("required_fact_recall") or 0.0) < float(c0.get("required_fact_recall") or 0.0)
                or float(c1.get("citation_recall") or 0.0) < float(c0.get("citation_recall") or 0.0)
                or float(c1.get("citation_precision") or 0.0) < float(c0.get("citation_precision") or 0.0)
                or (bool(c0.get("refusal_correct")) and not bool(c1.get("refusal_correct")))
            )
            writer.writerow(
                {
                    "case_id": case_id,
                    "domain": c1.get("domain"),
                    "reasoning_type": c1.get("reasoning_type"),
                    "control_fact_recall": c0.get("required_fact_recall"),
                    "candidate_fact_recall": c1.get("required_fact_recall"),
                    "control_citation_recall": c0.get("citation_recall"),
                    "candidate_citation_recall": c1.get("citation_recall"),
                    "control_citation_precision": c0.get("citation_precision"),
                    "candidate_citation_precision": c1.get("citation_precision"),
                    "control_refusal_correct": c0.get("refusal_correct"),
                    "candidate_refusal_correct": c1.get("refusal_correct"),
                    "candidate_failure_buckets": ";".join(c1.get("failure_buckets") or []),
                    "candidate_regression": regression,
                }
            )


def _write_summary(out_dir: Path, report: dict[str, Any]) -> None:
    lines = [
        "# RF2 Scenario Answer Gold Gate",
        "",
        f"Decision: `{report['decision']}`",
        "",
        f"- Control retriever: `{CONTROL}`",
        f"- Candidate retriever: `{CANDIDATE}`",
        f"- Answer generator: `{GENERATOR}`",
        "",
        "## Checks",
        "",
    ]
    for key, value in report["checks"].items():
        lines.append(f"- `{key}`: `{value}`")
    lines.extend(["", "## Overall Metrics", "", "| Metric | Control | Candidate |", "|---|---:|---:|"])
    for key in (
        "required_fact_recall",
        "citation_recall",
        "citation_precision",
        "forbidden_claim_rate",
        "refusal_accuracy",
        "internal_term_leak_rate",
    ):
        lines.append(
            f"| `{key}` | {float(report['control_overall'].get(key) or 0.0):.3f} | {float(report['candidate_overall'].get(key) or 0.0):.3f} |"
        )
    lines.append(f"| `p95_latency_ms` | {report['control_latency']['p95_ms']:.3f} | {report['candidate_latency']['p95_ms']:.3f} |")
    (out_dir / "summary.md").write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")


def _write_decision(out_dir: Path, report: dict[str, Any]) -> None:
    lines = [
        "# RF2 Scenario Answer Gold Decision",
        "",
        f"Decision: `{report['decision']}`",
        "",
        "This is an evaluation gate only. It does not enable runtime filtering, canary traffic, or production promotion.",
    ]
    (out_dir / "decision.md").write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")


def run_gate(args: argparse.Namespace) -> dict[str, Any]:
    cases = load_cases(args.gold)
    control_responses = generate_responses(
        gold_paths=args.gold,
        chunks_path=args.chunks,
        top_k=args.top_k,
        rank_depth=args.rank_depth,
        max_context_chunks=args.max_context_chunks,
        variant=GENERATOR,
        retriever=CONTROL,
        candidate_k=args.candidate_k,
    )
    candidate_responses = generate_responses(
        gold_paths=args.gold,
        chunks_path=args.chunks,
        top_k=args.top_k,
        rank_depth=args.rank_depth,
        max_context_chunks=args.max_context_chunks,
        variant=GENERATOR,
        retriever=CANDIDATE,
        candidate_k=args.candidate_k,
    )
    args.out_dir.mkdir(parents=True, exist_ok=True)
    raw_queries = _raw_queries(cases)
    control_responses_path = args.out_dir / "control" / "responses.jsonl"
    candidate_responses_path = args.out_dir / "candidate_metadata" / "responses.jsonl"
    strict_shadow_responses = build_strict_shadow_responses(cases, candidate_responses)
    strict_shadow_responses_path = args.out_dir / "candidate_strict_shadow" / "responses.jsonl"
    control_responses_path.parent.mkdir(exist_ok=True)
    candidate_responses_path.parent.mkdir(exist_ok=True)
    strict_shadow_responses_path.parent.mkdir(exist_ok=True)
    _write_jsonl(control_responses_path, control_responses, raw_queries=raw_queries)
    _write_jsonl(candidate_responses_path, candidate_responses, raw_queries=raw_queries)
    _write_jsonl(strict_shadow_responses_path, strict_shadow_responses, raw_queries=raw_queries)
    control_report = _redact_report(run_answer_eval(args.gold, control_responses_path))
    candidate_report = _redact_report(run_answer_eval(args.gold, candidate_responses_path))
    issue_report = rf2_issue_evidence_gate.evaluate_issue_evidence(
        gold_paths=args.gold,
        responses_path=strict_shadow_responses_path,
        min_frozen_cases=args.min_cases,
        false_negative_threshold=args.false_negative_threshold,
        enforce_route_match=False,
    )
    raw_issue_report = rf2_issue_evidence_gate.evaluate_issue_evidence(
        gold_paths=args.gold,
        responses_path=candidate_responses_path,
        min_frozen_cases=args.min_cases,
        false_negative_threshold=args.false_negative_threshold,
        enforce_route_match=True,
    )
    return evaluate_runs(
        cases=cases,
        gold_paths=args.gold,
        chunks_path=args.chunks,
        control_report=control_report,
        candidate_report=candidate_report,
        control_responses=control_responses,
        candidate_responses=candidate_responses,
        strict_shadow_responses=strict_shadow_responses,
        issue_evidence_report=issue_report,
        raw_issue_evidence_report=raw_issue_report,
        route_audit_rows=_route_audit_rows(cases, candidate_responses),
        min_cases=args.min_cases,
        fact_margin=args.fact_margin,
        citation_margin=args.citation_margin,
        false_negative_threshold=args.false_negative_threshold,
        latency_floor_ms=args.latency_floor_ms,
        latency_multiplier=args.latency_multiplier,
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gold", type=Path, nargs="+", default=DEFAULT_GOLD_PATHS)
    parser.add_argument("--chunks", type=Path, default=DEFAULT_CHUNKS_PATH)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--top-k", type=int, default=10)
    parser.add_argument("--rank-depth", type=int, default=50)
    parser.add_argument("--max-context-chunks", type=int, default=16)
    parser.add_argument("--candidate-k", type=int, default=50)
    parser.add_argument("--min-cases", type=int, default=50)
    parser.add_argument("--fact-margin", type=float, default=DEFAULT_MARGIN)
    parser.add_argument("--citation-margin", type=float, default=DEFAULT_MARGIN)
    parser.add_argument("--false-negative-threshold", type=float, default=DEFAULT_FALSE_NEGATIVE_THRESHOLD)
    parser.add_argument("--latency-floor-ms", type=float, default=DEFAULT_LATENCY_FLOOR_MS)
    parser.add_argument("--latency-multiplier", type=float, default=DEFAULT_LATENCY_MULTIPLIER)
    parser.add_argument("--ci", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    cases = load_cases(args.gold)
    raw_queries = _raw_queries(cases)
    report = run_gate(args)
    write_artifacts(args.out_dir, report, raw_queries=raw_queries)
    artifact_text = _artifact_text(args.out_dir)
    if any(query and query in artifact_text for query in raw_queries):
        report["checks"]["artifact_redaction_passed"] = False
        report["metrics"]["redaction_violation_count"] = 1
        report["decision"] = INVALID_DECISION
        write_artifacts(args.out_dir, report, raw_queries=raw_queries)
    print(
        json.dumps(
            {
                "decision": report["decision"],
                "checks": report["checks"],
                "metrics": report["metrics"],
                "out_dir": str(args.out_dir),
            },
            ensure_ascii=False,
            indent=2,
            sort_keys=True,
        )
    )
    return 1 if args.ci and report["decision"] != PASS_DECISION else 0


if __name__ == "__main__":
    raise SystemExit(main())
