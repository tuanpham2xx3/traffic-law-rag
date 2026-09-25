"""Classify public Gold benchmark failures and compare two benchmark runs."""

from __future__ import annotations

import argparse
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

try:
    from .benchmark_public_gold import evaluation_mode, score_result
except ImportError:  # Direct script execution.
    from benchmark_public_gold import evaluation_mode, score_result


ANSWER_TERMINAL_FAILURES = {"refused", "clarification_pending"}
INFRA_STATUSES = {
    "timeout",
    "poll_connection_error",
    "failed",
    "expired",
    "cancelled",
    "rejected",
}


def error_subclass(row: dict[str, Any]) -> str | None:
    error = row.get("error")
    if isinstance(error, dict):
        value = error.get("subclass") or error.get("class")
        return str(value) if value else None
    return None


def classify_row(row: dict[str, Any]) -> dict[str, Any]:
    """Return deterministic, non-semantic failure labels for one public result."""
    mode = str(row.get("evaluation_mode") or evaluation_mode(row))
    status = str(row.get("status") or "")
    has_answer = bool(str(row.get("answer") or "").strip())
    has_citations = bool(row.get("citations"))
    any_hit = bool(row.get("citation_any_hit"))
    all_hit = bool(row.get("citation_all_hit"))
    subclass = error_subclass(row)
    primary = "pass"
    labels: list[str] = []

    if status.startswith("http_") or status in INFRA_STATUSES:
        primary = "infrastructure_failure"
    elif mode == "strict_refusal":
        if status == "completed":
            primary = "over_answer"
        elif status not in ANSWER_TERMINAL_FAILURES:
            primary = "refusal_flow_failure"
    else:
        if status == "refused":
            primary = "false_refusal"
        elif status == "clarification_pending":
            primary = "false_clarification"
        elif status != "completed":
            primary = "answer_flow_failure"
        else:
            if not has_answer:
                primary = "empty_answer"
            elif not has_citations:
                primary = "missing_citations"
            elif not any_hit:
                primary = "citation_miss"
            elif not all_hit:
                primary = "partial_citation"

    labels.append(primary)
    if subclass:
        labels.append(f"verifier:{subclass}")

    return {
        "primary_failure": primary,
        "failure_labels": labels,
        "error_subclass": subclass,
        "needs_review": primary != "pass",
    }


def enrich_report(report: dict[str, Any], cases: dict[str, dict[str, Any]] | None = None) -> dict[str, Any]:
    rows: list[dict[str, Any]] = []
    primary = Counter()
    labels = Counter()
    by_group: dict[str, Counter[str]] = defaultdict(Counter)
    for original in report.get("rows") or []:
        row = dict(original)
        case = (cases or {}).get(str(row.get("case_id")))
        if case:
            row.update(score_result(case, row))
        classification = classify_row(row)
        row.update(classification)
        rows.append(row)
        primary[classification["primary_failure"]] += 1
        for label in classification["failure_labels"]:
            labels[label] += 1
        by_group[str(row.get("query_group") or "unknown")][classification["primary_failure"]] += 1
    answer_rows = [row for row in rows if row.get("evaluation_mode") != "strict_refusal"]
    strict_refusal_rows = [row for row in rows if row.get("evaluation_mode") == "strict_refusal"]
    return {
        "source_report": report.get("fixture"),
        "base_url": report.get("base_url"),
        "case_count": len(rows),
        "metrics": {
            "outcome_pass": sum(bool(row.get("outcome_pass")) for row in rows),
            "answer_case_count": len(answer_rows),
            "citation_any_hit": sum(bool(row.get("citation_any_hit")) for row in answer_rows),
            "citation_all_hit": sum(bool(row.get("citation_all_hit")) for row in answer_rows),
            "strict_refusal_case_count": len(strict_refusal_rows),
            "strict_refusal_pass": sum(bool(row.get("outcome_pass")) for row in strict_refusal_rows),
        },
        "primary_failure_counts": dict(primary),
        "failure_label_counts": dict(labels),
        "primary_failures_by_group": {key: dict(value) for key, value in sorted(by_group.items())},
        "rows": rows,
    }


def compare_reports(
    baseline: dict[str, Any],
    candidate: dict[str, Any],
    cases: dict[str, dict[str, Any]] | None = None,
) -> dict[str, Any]:
    def normalized_rows(report: dict[str, Any]) -> dict[str, dict[str, Any]]:
        result: dict[str, dict[str, Any]] = {}
        for original in report.get("rows") or []:
            row = dict(original)
            case_id = str(row["case_id"])
            if case_id in (cases or {}):
                row.update(score_result(cases[case_id], row))
            result[case_id] = row
        return result

    before = normalized_rows(baseline)
    after = normalized_rows(candidate)
    shared = sorted(before.keys() & after.keys())
    transitions = Counter()
    changed: list[dict[str, Any]] = []
    for case_id in shared:
        old = classify_row(before[case_id])["primary_failure"]
        new = classify_row(after[case_id])["primary_failure"]
        transitions[f"{old} -> {new}"] += 1
        if old != new:
            changed.append({"case_id": case_id, "before": old, "after": new})
    if cases:
        outcome_delta = sum(bool(row.get("outcome_pass")) for row in after.values()) - sum(bool(row.get("outcome_pass")) for row in before.values())
        citation_any_delta = sum(bool(row.get("citation_any_hit")) for row in after.values()) - sum(bool(row.get("citation_any_hit")) for row in before.values())
        citation_all_delta = sum(bool(row.get("citation_all_hit")) for row in after.values()) - sum(bool(row.get("citation_all_hit")) for row in before.values())
    else:
        outcome_delta = int(candidate.get("outcome_pass") or 0) - int(baseline.get("outcome_pass") or 0)
        citation_any_delta = int(candidate.get("citation_any_hit") or 0) - int(baseline.get("citation_any_hit") or 0)
        citation_all_delta = int(candidate.get("citation_all_hit") or 0) - int(baseline.get("citation_all_hit") or 0)
    return {
        "shared_case_count": len(shared),
        "missing_from_candidate": sorted(before.keys() - after.keys()),
        "new_in_candidate": sorted(after.keys() - before.keys()),
        "outcome_pass_delta": outcome_delta,
        "citation_any_hit_delta": citation_any_delta,
        "citation_all_hit_delta": citation_all_delta,
        "p95_latency_ms_delta": float(candidate.get("p95_latency_ms") or 0) - float(baseline.get("p95_latency_ms") or 0),
        "transition_counts": dict(transitions),
        "changed_cases": changed,
    }


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    fields = [
        "case_id", "query_group", "status", "primary_failure", "failure_labels",
        "error_subclass", "outcome_pass", "citation_any_hit", "citation_all_hit",
        "latency_ms", "query",
    ]
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({
                field: ";".join(row.get(field) or []) if field == "failure_labels" else row.get(field)
                for field in fields
            })


def write_markdown(path: Path, analysis: dict[str, Any], comparison: dict[str, Any] | None) -> None:
    lines = [
        "# Public Gold benchmark failure triage",
        "",
        f"- Cases: `{analysis['case_count']}`",
        f"- Endpoint: `{analysis.get('base_url')}`",
        "",
        "## Primary classification",
        "",
        "| Class | Cases |",
        "| --- | ---: |",
    ]
    for label, count in sorted(analysis["primary_failure_counts"].items(), key=lambda item: (-item[1], item[0])):
        lines.append(f"| `{label}` | {count} |")
    lines.extend(["", "## Verifier reasons", "", "| Reason | Cases |", "| --- | ---: |"])
    verifier = {k: v for k, v in analysis["failure_label_counts"].items() if k.startswith("verifier:")}
    if verifier:
        for label, count in sorted(verifier.items(), key=lambda item: (-item[1], item[0])):
            lines.append(f"| `{label.removeprefix('verifier:')}` | {count} |")
    else:
        lines.append("| No verifier reason exposed | 0 |")
    if comparison:
        lines.extend([
            "",
            "## Baseline comparison",
            "",
            f"- Shared cases: `{comparison['shared_case_count']}`",
            f"- Outcome delta: `{comparison['outcome_pass_delta']:+d}`",
            f"- Citation-any delta: `{comparison['citation_any_hit_delta']:+d}`",
            f"- Citation-all delta: `{comparison['citation_all_hit_delta']:+d}`",
            f"- P95 delta: `{comparison['p95_latency_ms_delta']:+.1f} ms`",
        ])
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--baseline", type=Path)
    parser.add_argument("--fixture", type=Path, help="Gold fixture used to repair legacy expected_refusal semantics.")
    args = parser.parse_args()

    report = json.loads(args.report.read_text(encoding="utf-8"))
    fixture_path = args.fixture or (Path(str(report["fixture"])) if report.get("fixture") else None)
    cases = None
    if fixture_path and fixture_path.is_file():
        cases = {str(case["case_id"]): case for case in json.loads(fixture_path.read_text(encoding="utf-8"))}
    analysis = enrich_report(report, cases)
    comparison = None
    if args.baseline:
        comparison = compare_reports(json.loads(args.baseline.read_text(encoding="utf-8")), report, cases)
    args.out_dir.mkdir(parents=True, exist_ok=True)
    (args.out_dir / "triage.json").write_text(json.dumps(analysis, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    write_csv(args.out_dir / "triage.csv", analysis["rows"])
    write_markdown(args.out_dir / "summary.md", analysis, comparison)
    if comparison:
        (args.out_dir / "comparison.json").write_text(json.dumps(comparison, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: value for key, value in analysis.items() if key != "rows"}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
