"""RF2 strict issue-level evidence shadow gate.

This gate checks that each answer unit is supported by citations assigned to
the same issue. It is shadow-only: it writes evaluation artifacts but does not
change retrieval, ranking, answer generation, canary, or production defaults.
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path
from typing import Any, Iterable

from traffic_eval.gold_v2.core import load_cases


CAMPAIGN = "rf2_issue_evidence_gate"
DEFAULT_GOLD_PATHS = [Path("evals/gold/rf2/framework-scenario-answer-real-corpus-gold-v1.yaml")]
DEFAULT_OUT_DIR = Path("data/laws/eval/rf2/issue_evidence")
PASS_DECISION = "rf2_issue_evidence_shadow_pass"
BLOCK_DECISION = "rf2_issue_evidence_shadow_blocked"
DEFAULT_FALSE_NEGATIVE_THRESHOLD = 0.02


def _as_list(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, list):
        return [str(item) for item in value]
    return [str(value)]


def _load_responses(path: Path | None) -> tuple[dict[str, dict[str, Any]], list[dict[str, Any]], Counter[str]]:
    if path is None or not path.is_file():
        return {}, [], Counter()
    rows: dict[str, dict[str, Any]] = {}
    issues: list[dict[str, Any]] = []
    counts: Counter[str] = Counter()
    with path.open(encoding="utf-8") as stream:
        for line_number, line in enumerate(stream, start=1):
            if not line.strip():
                continue
            row = json.loads(line)
            case_id = str(row.get("id") or row.get("case_id") or "")
            if not case_id:
                _add_issue(
                    issues,
                    case_id=f"<missing:{line_number}>",
                    code="response_id_missing",
                    message="candidate response row has no id or case_id",
                )
                continue
            counts[case_id] += 1
            if counts[case_id] > 1:
                _add_issue(
                    issues,
                    case_id=case_id,
                    code="response_duplicate",
                    message="candidate response id appears more than once",
                )
                continue
            rows[case_id] = row
    return rows, issues, counts


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _write_jsonl(path: Path, rows: Iterable[dict[str, Any]]) -> None:
    with path.open("w", encoding="utf-8", newline="\n") as stream:
        for row in rows:
            stream.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")


def _add_issue(
    issues: list[dict[str, Any]],
    *,
    case_id: str,
    code: str,
    message: str,
    severity: str = "critical",
    issue_id: str | None = None,
    unit_id: str | None = None,
    citation: str | None = None,
) -> None:
    issues.append(
        {
            "case_id": case_id,
            "issue_id": issue_id,
            "unit_id": unit_id,
            "citation": citation,
            "code": code,
            "severity": severity,
            "message": message,
        }
    )


def _issue_expected_citations(case: dict[str, Any]) -> dict[str, set[str]]:
    raw = case.get("issue_expected_citations") or {}
    if not isinstance(raw, dict):
        return {}
    return {str(issue_id): set(_as_list(citations)) for issue_id, citations in raw.items()}


def _citation_to_issues(issue_expected: dict[str, set[str]]) -> dict[str, set[str]]:
    by_citation: dict[str, set[str]] = {}
    for issue_id, citations in issue_expected.items():
        for citation in citations:
            by_citation.setdefault(citation, set()).add(issue_id)
    return by_citation


def _support_rows_by_chunk(response: dict[str, Any] | None) -> dict[str, dict[str, Any]]:
    rows = _support_rows(response)
    by_chunk: dict[str, dict[str, Any]] = {}
    for row in rows:
        if isinstance(row, dict) and row.get("chunk_id"):
            by_chunk[str(row["chunk_id"])] = row
    return by_chunk


def _response_meta(response: dict[str, Any] | None) -> dict[str, Any]:
    meta = (response or {}).get("meta") or {}
    return meta if isinstance(meta, dict) else {}


def _support_rows(response: dict[str, Any] | None) -> list[dict[str, Any]]:
    rows = _response_meta(response).get("ranked_chunk_issue_support") or []
    if not isinstance(rows, list):
        return []
    return [row for row in rows if isinstance(row, dict)]


def _scenario_decision(response: dict[str, Any] | None) -> str:
    meta = _response_meta(response)
    route = meta.get("scenario_route") if isinstance(meta.get("scenario_route"), dict) else {}
    return str(route.get("decision") or "")


def _expected_routes(case: dict[str, Any]) -> set[str]:
    return {
        str(issue.get("expected_route_decision"))
        for issue in case.get("issues") or []
        if issue.get("expected_route_decision")
    }


def _evaluate_case(
    case: dict[str, Any],
    response: dict[str, Any] | None,
    *,
    responses_supplied: bool,
    enforce_route_match: bool = True,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    case_id = str(case.get("id") or "<missing>")
    issues: list[dict[str, Any]] = []
    rows: list[dict[str, Any]] = []
    support_audit_rows: list[dict[str, Any]] = []
    answerable = bool(case.get("answerable"))
    expected_citations = set(_as_list(case.get("expected_citations") or []))
    forbidden_citations = set(_as_list(case.get("forbidden_citations") or []))
    issue_expected = _issue_expected_citations(case)
    citation_issues = _citation_to_issues(issue_expected)
    issue_ids = {str(issue.get("issue_id")) for issue in case.get("issues") or [] if issue.get("issue_id")}
    answer_units = case.get("answer_units") or []
    expected_routes = _expected_routes(case)
    response_citations = set(_as_list((response or {}).get("citations") or []))
    response_refused = bool((response or {}).get("refused"))
    actual_route = _scenario_decision(response)
    scenario_decomposed = actual_route == "scenario_decomposed"
    support_by_chunk = _support_rows_by_chunk(response)

    if responses_supplied and response is not None:
        raw_meta = response.get("meta") or {}
        if raw_meta and not isinstance(raw_meta, dict):
            _add_issue(
                issues,
                case_id=case_id,
                code="malformed_response_metadata",
                message="candidate response meta must be an object",
            )
        raw_support_rows = _response_meta(response).get("ranked_chunk_issue_support") or []
        if raw_support_rows and not isinstance(raw_support_rows, list):
            _add_issue(
                issues,
                case_id=case_id,
                code="malformed_response_metadata",
                message="ranked_chunk_issue_support must be a list",
            )
        if enforce_route_match and expected_routes and actual_route not in expected_routes:
            _add_issue(
                issues,
                case_id=case_id,
                code="route_mismatch",
                message="candidate route decision does not match gold issue route",
            )
        for citation in sorted(response_citations):
            if citation in forbidden_citations:
                _add_issue(
                    issues,
                    case_id=case_id,
                    code="forbidden_citation_hit",
                    message="candidate emitted a forbidden citation",
                    citation=citation,
                )

        for index, support_row in enumerate(_support_rows(response)):
            chunk_id = str(support_row.get("chunk_id") or "")
            supported_issue_ids = set(_as_list(support_row.get("scenario_supported_issue_ids") or []))
            scenario_issue_ids = set(_as_list(support_row.get("scenario_issue_ids") or []))
            expected_issue_ids = citation_issues.get(chunk_id, set())
            unknown_issue_ids = (supported_issue_ids | scenario_issue_ids) - issue_ids
            for unknown_issue_id in sorted(unknown_issue_ids):
                _add_issue(
                    issues,
                    case_id=case_id,
                    issue_id=unknown_issue_id,
                    citation=chunk_id,
                    code="metadata_unknown_issue_id",
                    message="candidate metadata references an unknown issue_id",
                )
            for supported_issue_id in sorted(supported_issue_ids & issue_ids):
                if supported_issue_id not in expected_issue_ids:
                    code = "cross_issue_citation" if chunk_id in citation_issues else "citation_outside_source_verified_context"
                    _add_issue(
                        issues,
                        case_id=case_id,
                        issue_id=supported_issue_id,
                        citation=chunk_id,
                        code=code,
                        message="candidate metadata marks a chunk as supporting the wrong issue",
                    )
            if chunk_id in forbidden_citations:
                _add_issue(
                    issues,
                    case_id=case_id,
                    citation=chunk_id,
                    code="forbidden_citation_hit",
                    message="candidate metadata used a forbidden citation as issue support",
                )
            if chunk_id and supported_issue_ids and chunk_id not in expected_citations:
                _add_issue(
                    issues,
                    case_id=case_id,
                    citation=chunk_id,
                    code="citation_outside_source_verified_context",
                    message="candidate metadata used support outside case expected_citations",
                )
            support_audit_rows.append(
                {
                    "case_id": case_id,
                    "rank": support_row.get("rank", support_row.get("rank_index", index)),
                    "chunk_id": chunk_id,
                    "scenario_issue_ids": sorted(scenario_issue_ids),
                    "scenario_supported_issue_ids": sorted(supported_issue_ids),
                    "expected_issue_ids_for_chunk": sorted(expected_issue_ids),
                    "emitted_citation": chunk_id in response_citations,
                    "leakage": bool((supported_issue_ids & issue_ids) - expected_issue_ids),
                }
            )

    if not answerable:
        if answer_units:
            _add_issue(
                issues,
                case_id=case_id,
                code="unsupported_issue_answer",
                message="unanswerable case must not contain answer_units",
            )
        if expected_citations or issue_expected:
            _add_issue(
                issues,
                case_id=case_id,
                code="citation_outside_source_verified_context",
                message="unanswerable case must not contain expected citations",
            )
        if responses_supplied and response:
            if not response_refused:
                _add_issue(
                    issues,
                    case_id=case_id,
                    code="unsupported_issue_answer",
                    message="candidate answered an unanswerable/refusal case",
                )
            for citation in sorted(response_citations):
                _add_issue(
                    issues,
                    case_id=case_id,
                    citation=citation,
                    code="refusal_violation",
                    message="candidate refusal case emitted citations",
                )
            if _support_rows(response):
                _add_issue(
                    issues,
                    case_id=case_id,
                    code="refusal_violation",
                    message="candidate refusal case emitted issue support metadata",
                )
        rows.append(
            {
                "case_id": case_id,
                "answerable": answerable,
                "status": case.get("status"),
                "issue_id": None,
                "unit_id": None,
                "supported_by": [],
                "issue_expected_citations": {},
                "response_citations": sorted(response_citations),
                "aligned": not issues,
            }
        )
        return rows, issues, support_audit_rows

    if not answer_units:
        _add_issue(
            issues,
            case_id=case_id,
            code="unsupported_issue_answer",
            message="answerable case has no answer_units",
        )
    if not issue_expected:
        _add_issue(
            issues,
            case_id=case_id,
            code="citation_outside_source_verified_context",
            message="answerable case has no issue_expected_citations",
        )

    if responses_supplied:
        if response is None:
            _add_issue(
                issues,
                case_id=case_id,
                code="strict_filter_false_negative",
                message="missing candidate response for answerable case",
                severity="high",
            )
        elif response_refused:
            _add_issue(
                issues,
                case_id=case_id,
                code="strict_filter_false_negative",
                message="candidate refused an answerable case",
                severity="high",
            )
        for citation in sorted(response_citations):
            if citation not in expected_citations or citation not in citation_issues:
                _add_issue(
                    issues,
                    case_id=case_id,
                    code="citation_outside_source_verified_context",
                    message="candidate citation is not source-verified for any issue",
                    citation=citation,
                )

    if responses_supplied and scenario_decomposed and response:
        for citation, expected_issue_ids in sorted(citation_issues.items()):
            if citation not in response_citations or len(expected_issue_ids) < 2:
                continue
            support_row = support_by_chunk.get(citation)
            supported_issue_ids = set(_as_list((support_row or {}).get("scenario_supported_issue_ids") or []))
            missing_issue_ids = expected_issue_ids - supported_issue_ids
            for missing_issue_id in sorted(missing_issue_ids):
                _add_issue(
                    issues,
                    case_id=case_id,
                    issue_id=missing_issue_id,
                    citation=citation,
                    code="shared_chunk_policy_violation",
                    message="shared citation is not explicitly marked as supporting every expected issue",
                )

    for unit in answer_units:
        unit_id = str(unit.get("unit_id") or "")
        issue_id = str(unit.get("issue_id") or "")
        support = set(_as_list(unit.get("supported_by") or []))
        expected_for_issue = issue_expected.get(issue_id, set())
        aligned = True

        if issue_id not in issue_ids:
            aligned = False
            _add_issue(
                issues,
                case_id=case_id,
                issue_id=issue_id,
                unit_id=unit_id,
                code="unsupported_issue_answer",
                message="answer_unit references an unknown issue_id",
            )
        elif issue_id not in issue_expected:
            aligned = False
            _add_issue(
                issues,
                case_id=case_id,
                issue_id=issue_id,
                unit_id=unit_id,
                code="unsupported_issue_answer",
                message="answer_unit issue_id has no issue_expected_citations",
            )
        if not support:
            aligned = False
            _add_issue(
                issues,
                case_id=case_id,
                issue_id=issue_id,
                unit_id=unit_id,
                code="unsupported_issue_answer",
                message="answer_unit has no supported_by citations",
            )

        if responses_supplied and response and not response_refused and expected_for_issue:
            response_citations_for_issue = response_citations & expected_for_issue
            if not response_citations_for_issue:
                other_issue_citations = response_citations & (expected_citations - expected_for_issue)
                if other_issue_citations:
                    _add_issue(
                        issues,
                        case_id=case_id,
                        issue_id=issue_id,
                        unit_id=unit_id,
                        citation=sorted(other_issue_citations)[0],
                        code="cross_issue_citation",
                        message="candidate emitted citations for another issue but none for this issue",
                    )

        for citation in sorted(support):
            if citation in forbidden_citations:
                aligned = False
                _add_issue(
                    issues,
                    case_id=case_id,
                    issue_id=issue_id,
                    unit_id=unit_id,
                    citation=citation,
                    code="forbidden_citation_hit",
                    message="answer_unit uses a forbidden citation",
                )
            if citation not in expected_for_issue:
                aligned = False
                code = "cross_issue_citation" if citation in citation_issues else "citation_outside_source_verified_context"
                _add_issue(
                    issues,
                    case_id=case_id,
                    issue_id=issue_id,
                    unit_id=unit_id,
                    citation=citation,
                    code=code,
                    message="answer_unit citation is not expected for its issue_id",
                )
            if citation not in expected_citations:
                aligned = False
                _add_issue(
                    issues,
                    case_id=case_id,
                    issue_id=issue_id,
                    unit_id=unit_id,
                    citation=citation,
                    code="citation_outside_source_verified_context",
                    message="answer_unit citation is outside case expected_citations",
                )
            if responses_supplied and response and not response_refused and citation not in response_citations:
                _add_issue(
                    issues,
                    case_id=case_id,
                    issue_id=issue_id,
                    unit_id=unit_id,
                    citation=citation,
                    code="strict_filter_false_negative",
                    message="candidate response omitted a source-verified issue citation",
                    severity="high",
                )
            if responses_supplied and scenario_decomposed and citation in response_citations:
                support_row = support_by_chunk.get(citation)
                supported_issue_ids = set(_as_list((support_row or {}).get("scenario_supported_issue_ids") or []))
                if support_row is None or issue_id not in supported_issue_ids:
                    _add_issue(
                        issues,
                        case_id=case_id,
                        issue_id=issue_id,
                        unit_id=unit_id,
                        citation=citation,
                        code="strict_filter_false_negative",
                        message="scenario metadata did not mark the citation as supporting this issue",
                        severity="high",
                    )

        rows.append(
            {
                "case_id": case_id,
                "answerable": answerable,
                "status": case.get("status"),
                "issue_id": issue_id,
                "unit_id": unit_id,
                "supported_by": sorted(support),
                "issue_expected_citations": sorted(expected_for_issue),
                "response_citations": sorted(response_citations),
                "aligned": aligned,
            }
        )

    return rows, issues, support_audit_rows


def evaluate_issue_evidence(
    *,
    gold_paths: Iterable[Path],
    responses_path: Path | None = None,
    min_frozen_cases: int = 50,
    false_negative_threshold: float = DEFAULT_FALSE_NEGATIVE_THRESHOLD,
    enforce_route_match: bool = True,
) -> dict[str, Any]:
    gold_paths = list(gold_paths)
    cases = load_cases(gold_paths)
    responses, response_load_issues, response_counts = _load_responses(responses_path)
    responses_supplied = bool(responses_path)
    rows: list[dict[str, Any]] = []
    issues: list[dict[str, Any]] = list(response_load_issues)
    support_rows: list[dict[str, Any]] = []
    frozen_cases = [case for case in cases if case.get("status") == "frozen"]
    case_ids = {str(case.get("id") or "") for case in cases}

    if responses_supplied:
        for case_id in sorted(case_ids):
            if case_id and response_counts.get(case_id, 0) == 0:
                _add_issue(
                    issues,
                    case_id=case_id,
                    code="response_missing",
                    message="candidate response file does not contain this gold case",
                )
        for response_id in sorted(set(responses) - case_ids):
            _add_issue(
                issues,
                case_id=response_id,
                code="response_extra",
                message="candidate response id does not exist in the gold set",
            )

    for case in cases:
        case_id = str(case.get("id") or "")
        if case.get("status") != "frozen":
            _add_issue(
                issues,
                case_id=case_id,
                code="not_frozen",
                message="RF2 WP3 only evaluates frozen owner-reviewed cases",
            )
        case_rows, case_issues, case_support_rows = _evaluate_case(
            case,
            responses.get(case_id),
            responses_supplied=responses_supplied,
            enforce_route_match=enforce_route_match,
        )
        rows.extend(case_rows)
        issues.extend(case_issues)
        support_rows.extend(case_support_rows)

    issue_counts = Counter(issue["code"] for issue in issues)
    answer_units = [row for row in rows if row["answerable"] and row.get("unit_id")]
    aligned_units = [row for row in answer_units if row.get("aligned")]
    issue_citation_total = sum(len(set(row.get("issue_expected_citations") or [])) for row in answer_units)
    source_verified_issue_citations = sum(
        len(set(row.get("supported_by") or []) & set(row.get("issue_expected_citations") or []))
        for row in answer_units
    )
    false_negative_count = issue_counts.get("strict_filter_false_negative", 0)
    false_negative_denominator = len(answer_units) if answer_units else 1
    false_negative_rate = false_negative_count / false_negative_denominator
    hard_counts = {
        "cross_issue_citation_count": issue_counts.get("cross_issue_citation", 0),
        "unsupported_issue_answer_count": issue_counts.get("unsupported_issue_answer", 0),
        "shared_chunk_policy_violation_count": issue_counts.get("shared_chunk_policy_violation", 0),
        "citation_outside_source_verified_context": issue_counts.get("citation_outside_source_verified_context", 0),
        "forbidden_citation_count": issue_counts.get("forbidden_citation_hit", 0),
        "route_mismatch_count": issue_counts.get("route_mismatch", 0),
        "refusal_violation_count": issue_counts.get("refusal_violation", 0),
        "metadata_unknown_issue_id_count": issue_counts.get("metadata_unknown_issue_id", 0),
        "malformed_response_metadata_count": issue_counts.get("malformed_response_metadata", 0),
        "response_cardinality_issue_count": sum(
            issue_counts.get(code, 0)
            for code in {"response_missing", "response_duplicate", "response_extra", "response_id_missing"}
        ),
    }
    checks = {
        "gold_paths_exist": all(path.is_file() for path in gold_paths),
        "frozen_case_count_min": len(frozen_cases) >= min_frozen_cases,
        "all_cases_frozen": len(frozen_cases) == len(cases),
        "issue_answer_unit_alignment": len(aligned_units) == len(answer_units),
        "issue_citation_alignment": hard_counts["cross_issue_citation_count"] == 0
        and hard_counts["citation_outside_source_verified_context"] == 0
        and hard_counts["forbidden_citation_count"] == 0,
        "cross_issue_citation_zero": hard_counts["cross_issue_citation_count"] == 0,
        "unsupported_issue_answer_zero": hard_counts["unsupported_issue_answer_count"] == 0,
        "shared_chunk_policy_violation_zero": hard_counts["shared_chunk_policy_violation_count"] == 0,
        "citation_outside_source_verified_context_zero": hard_counts["citation_outside_source_verified_context"] == 0,
        "forbidden_citation_zero": hard_counts["forbidden_citation_count"] == 0,
        "route_matches_expected": (not enforce_route_match) or hard_counts["route_mismatch_count"] == 0,
        "refusal_policy_passed": hard_counts["refusal_violation_count"] == 0,
        "metadata_issue_ids_valid": hard_counts["metadata_unknown_issue_id_count"] == 0,
        "metadata_shape_valid": hard_counts["malformed_response_metadata_count"] == 0,
        "response_cardinality_passed": hard_counts["response_cardinality_issue_count"] == 0,
        "strict_filter_false_negative_within_threshold": false_negative_rate <= false_negative_threshold,
        "artifact_redaction_passed": True,
    }
    decision = PASS_DECISION if all(checks.values()) else BLOCK_DECISION
    return {
        "campaign": CAMPAIGN,
        "decision": decision,
        "checks": checks,
        "metrics": {
            "gold_cases": len(cases),
            "frozen_cases": len(frozen_cases),
            "answerable_cases": sum(1 for case in cases if case.get("answerable")),
            "answer_units": len(answer_units),
            "issue_answer_unit_alignment": len(aligned_units) / len(answer_units) if answer_units else 1.0,
            "issue_citation_alignment": 1.0 if checks["issue_citation_alignment"] else 0.0,
            **hard_counts,
            "strict_filter_false_negative_count": false_negative_count,
            "strict_filter_false_negative_rate": false_negative_rate,
            "source_verified_issue_citation_rate": source_verified_issue_citations / issue_citation_total
            if issue_citation_total
            else 1.0,
        },
        "config": {
            "gold": [str(path) for path in gold_paths],
            "responses": str(responses_path) if responses_path else None,
            "min_frozen_cases": min_frozen_cases,
            "false_negative_threshold": false_negative_threshold,
            "enforce_route_match": enforce_route_match,
            "scope": "gold_contract_shadow" if not responses_supplied else "candidate_response_shadow",
            "production_default_changed": False,
            "runtime_filtering_enabled": False,
        },
        "rows": rows,
        "issues": issues,
        "support_rows": support_rows,
    }


def write_artifacts(out_dir: Path, report: dict[str, Any]) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    public_report = {key: value for key, value in report.items() if key not in {"rows", "issues", "support_rows"}}
    _write_json(out_dir / "report.json", public_report)
    _write_json(out_dir / "metrics.json", report["metrics"])
    _write_jsonl(out_dir / "issue_alignment.jsonl", report["rows"])
    _write_jsonl(out_dir / "rows.jsonl", report["rows"])
    _write_jsonl(out_dir / "issue_rows.jsonl", report["rows"])
    _write_jsonl(out_dir / "support_rows.jsonl", report["support_rows"])
    _write_jsonl(out_dir / "failures.jsonl", report["issues"])
    _write_jsonl(out_dir / "dropped_evidence.jsonl", [i for i in report["issues"] if i["code"] == "strict_filter_false_negative"])
    _write_jsonl(out_dir / "wrong_issue_blocked.jsonl", [i for i in report["issues"] if i["code"] == "cross_issue_citation"])
    _write_jsonl(out_dir / "false_negative_triage.jsonl", [i for i in report["issues"] if i["code"] == "strict_filter_false_negative"])
    _write_jsonl(
        out_dir / "source_verification_failures.jsonl",
        [i for i in report["issues"] if i["code"] in {"citation_outside_source_verified_context", "unsupported_issue_answer"}],
    )
    lines = [
        "# RF2 Issue Evidence Gate",
        "",
        f"Decision: `{report['decision']}`",
        "",
        "## Checks",
        "",
    ]
    for key, value in report["checks"].items():
        lines.append(f"- `{key}`: `{value}`")
    lines.extend(
        [
            "",
            "## Metrics",
            "",
            f"- `gold_cases`: `{report['metrics']['gold_cases']}`",
            f"- `frozen_cases`: `{report['metrics']['frozen_cases']}`",
            f"- `answer_units`: `{report['metrics']['answer_units']}`",
            f"- `cross_issue_citation_count`: `{report['metrics']['cross_issue_citation_count']}`",
            f"- `unsupported_issue_answer_count`: `{report['metrics']['unsupported_issue_answer_count']}`",
            f"- `shared_chunk_policy_violation_count`: `{report['metrics']['shared_chunk_policy_violation_count']}`",
            f"- `forbidden_citation_count`: `{report['metrics']['forbidden_citation_count']}`",
            f"- `route_mismatch_count`: `{report['metrics']['route_mismatch_count']}`",
            f"- `strict_filter_false_negative_rate`: `{report['metrics']['strict_filter_false_negative_rate']}`",
        ]
    )
    (out_dir / "summary.md").write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")
    (out_dir / "decision.md").write_text(
        "\n".join(
            [
                "# RF2 Issue Evidence Decision",
                "",
                f"Decision: `{report['decision']}`",
                "",
                "This is a shadow-only issue evidence gate. It does not enable runtime filtering or production promotion.",
            ]
        )
        + "\n",
        encoding="utf-8",
    )


def _artifact_text(out_dir: Path) -> str:
    parts = []
    for path in sorted(out_dir.rglob("*")):
        if path.is_file():
            parts.append(path.read_text(encoding="utf-8"))
    return "\n".join(parts)


def _raw_queries(paths: Iterable[Path]) -> list[str]:
    return [str(case.get("question") or "") for case in load_cases(paths)]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gold", type=Path, nargs="+", default=DEFAULT_GOLD_PATHS)
    parser.add_argument("--responses", type=Path, default=None)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--min-frozen-cases", type=int, default=50)
    parser.add_argument("--false-negative-threshold", type=float, default=DEFAULT_FALSE_NEGATIVE_THRESHOLD)
    parser.add_argument("--no-enforce-route-match", action="store_true")
    parser.add_argument("--ci", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    report = evaluate_issue_evidence(
        gold_paths=args.gold,
        responses_path=args.responses,
        min_frozen_cases=args.min_frozen_cases,
        false_negative_threshold=args.false_negative_threshold,
        enforce_route_match=not args.no_enforce_route_match,
    )
    write_artifacts(args.out_dir, report)
    artifact_text = _artifact_text(args.out_dir)
    if any(query and query in artifact_text for query in _raw_queries(args.gold)):
        report["checks"]["artifact_redaction_passed"] = False
        report["decision"] = BLOCK_DECISION
        write_artifacts(args.out_dir, report)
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
    return 1 if args.ci and report["decision"] == BLOCK_DECISION else 0


if __name__ == "__main__":
    raise SystemExit(main())
