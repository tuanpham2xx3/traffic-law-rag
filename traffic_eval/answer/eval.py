"""Evaluate answer, citation and refusal outputs against Gold Question v2."""

from __future__ import annotations

import argparse
import csv
import json
import statistics
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

from traffic_eval.gold_v2.core import evaluate_answer, load_cases, normalize_text


INTERNAL_TERMS = ("chunk", "indexed", "corpus_v1")


def load_responses(path: Path) -> dict[str, dict[str, Any]]:
    rows: dict[str, dict[str, Any]] = {}
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                row = json.loads(line)
                rows[str(row["id"])] = row
    return rows


def summarize(rows: list[dict[str, Any]]) -> dict[str, Any]:
    if not rows:
        return {"cases": 0}
    return {
        "cases": len(rows),
        "required_fact_recall": statistics.fmean(row["required_fact_recall"] for row in rows),
        "forbidden_claim_rate": statistics.fmean(row["forbidden_claim_rate"] for row in rows),
        "citation_recall": statistics.fmean(row["citation_recall"] for row in rows),
        "citation_precision": statistics.fmean(row["citation_precision"] for row in rows),
        "refusal_accuracy": statistics.fmean(1.0 if row["refusal_correct"] else 0.0 for row in rows),
        "internal_term_leak_rate": statistics.fmean(1.0 if row["internal_term_leak"] else 0.0 for row in rows),
    }


def failure_buckets(row: dict[str, Any]) -> list[str]:
    buckets: list[str] = []
    if any(not fact["passed"] for fact in row["facts"]):
        buckets.append("missing_fact")
    if row["forbidden_claim_rate"] > 0:
        buckets.append("forbidden_claim")
    if row["citation_recall"] < 1.0:
        buckets.append("missing_citation")
    expected = set(map(str, row.get("expected_citations") or []))
    actual = set(map(str, row.get("actual_citations") or []))
    if actual and not actual <= expected:
        buckets.append("wrong_citation")
    if not row["refusal_correct"]:
        buckets.append("over_refusal" if row["answerable"] else "refusal_miss")
    if row["internal_term_leak"]:
        buckets.append("internal_term_leak")
    return buckets


def suggested_next_action(row: dict[str, Any]) -> str:
    buckets = set(row.get("failure_buckets") or [])
    expected = set(map(str, row.get("expected_citations") or []))
    retrieved = set(map(str, (row.get("meta") or {}).get("retrieved_chunk_ids") or []))
    reasoning = str(row.get("reasoning_type") or "")
    domain = str(row.get("domain") or "")

    if buckets == {"forbidden_claim"}:
        return "gold_case_or_evaluator_review"
    if "internal_term_leak" in buckets:
        return "fix_prompt_or_output_filter"
    if "refusal_miss" in buckets:
        return "fix_refusal_policy"
    if "wrong_citation" in buckets and expected <= retrieved:
        return "fix_citation_sanitation"
    if buckets & {"missing_fact", "missing_citation", "over_refusal"}:
        if reasoning in {"multi_hop", "temporal"} or domain.startswith("validity_"):
            return "phase5_graph_validity_candidate"
        if expected and not expected <= retrieved:
            return "phase4_rerank_candidate"
        return "fix_context_formatting_or_prompt"
    if buckets:
        return "manual_triage"
    return "none"


def detect_internal_term_leak(answer: str) -> bool:
    folded = normalize_text(answer)
    return any(normalize_text(term) in folded for term in INTERNAL_TERMS)


def run(gold_paths: list[Path], response_path: Path) -> dict[str, Any]:
    cases = load_cases(gold_paths)
    responses = load_responses(response_path)
    results: list[dict[str, Any]] = []
    missing: list[str] = []
    by_domain: dict[str, list[dict[str, Any]]] = defaultdict(list)
    by_reasoning: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for case in cases:
        response = responses.get(str(case["id"]))
        if response is None:
            missing.append(str(case["id"]))
            continue
        row = evaluate_answer(
            case,
            str(response.get("answer") or ""),
            citations=response.get("citations") or [],
            refused=response.get("refused"),
        )
        answer = str(response.get("answer") or "")
        row["domain"] = case["domain"]
        row["reasoning_type"] = case["reasoning_type"]
        row["split"] = case["split"]
        row["question"] = case.get("question")
        row["answerable"] = bool(case.get("answerable"))
        row["expected_citations"] = list(map(str, case.get("expected_citations") or []))
        row["actual_citations"] = list(map(str, response.get("citations") or []))
        row["refused"] = bool(response.get("refused"))
        row["expected_refusal"] = not bool(case.get("answerable"))
        row["internal_term_leak"] = detect_internal_term_leak(answer)
        row["meta"] = response.get("meta") or {}
        row["failure_buckets"] = failure_buckets(row)
        row["suggested_next_action"] = suggested_next_action(row)
        results.append(row)
        by_domain[case["domain"]].append(row)
        by_reasoning[case["reasoning_type"]].append(row)
    return {
        "gold_cases": len(cases),
        "evaluated_cases": len(results),
        "missing_response_ids": missing,
        "overall": summarize(results),
        "by_domain": {key: summarize(value) for key, value in sorted(by_domain.items())},
        "by_reasoning_type": {key: summarize(value) for key, value in sorted(by_reasoning.items())},
        "results": results,
    }


def fmt(value: float) -> str:
    return f"{value:.3f}"


def report_sibling(out: Path, suffix: str) -> Path:
    stem = out.stem
    if stem.endswith("_report"):
        stem = stem[: -len("_report")]
    return out.with_name(f"{stem}_{suffix}")


def write_summary(path: Path, report: dict[str, Any]) -> None:
    overall = report["overall"]
    lines = [
        "# Gold v2 answer evaluation summary",
        "",
        f"- Gold cases: `{report['gold_cases']}`",
        f"- Evaluated cases: `{report['evaluated_cases']}`",
        f"- Missing responses: `{len(report['missing_response_ids'])}`",
        "",
        "## Overall",
        "",
        "| Metric | Value |",
        "|---|---:|",
        f"| Required fact recall | {fmt(overall.get('required_fact_recall', 0.0))} |",
        f"| Forbidden claim rate | {fmt(overall.get('forbidden_claim_rate', 0.0))} |",
        f"| Citation recall | {fmt(overall.get('citation_recall', 0.0))} |",
        f"| Citation precision | {fmt(overall.get('citation_precision', 0.0))} |",
        f"| Refusal accuracy | {fmt(overall.get('refusal_accuracy', 0.0))} |",
        f"| Internal term leak rate | {fmt(overall.get('internal_term_leak_rate', 0.0))} |",
        "",
        "## By Reasoning Type",
        "",
        "| Reasoning type | Cases | Fact recall | Forbidden rate | Citation recall | Citation precision | Refusal accuracy | Leak rate |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for key, metrics in report["by_reasoning_type"].items():
        lines.append(
            "| {key} | {cases} | {fact} | {forbid} | {cit_r} | {cit_p} | {refusal} | {leak} |".format(
                key=f"`{key}`",
                cases=metrics.get("cases", 0),
                fact=fmt(metrics.get("required_fact_recall", 0.0)),
                forbid=fmt(metrics.get("forbidden_claim_rate", 0.0)),
                cit_r=fmt(metrics.get("citation_recall", 0.0)),
                cit_p=fmt(metrics.get("citation_precision", 0.0)),
                refusal=fmt(metrics.get("refusal_accuracy", 0.0)),
                leak=fmt(metrics.get("internal_term_leak_rate", 0.0)),
            )
        )

    bucket_counts: dict[str, int] = defaultdict(int)
    for row in report["results"]:
        for bucket in row["failure_buckets"]:
            bucket_counts[bucket] += 1
    lines.extend(["", "## Failure Buckets", "", "| Bucket | Cases |", "|---|---:|"])
    if bucket_counts:
        for bucket, count in sorted(bucket_counts.items()):
            lines.append(f"| `{bucket}` | {count} |")
    else:
        lines.append("| none | 0 |")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_cases_csv(path: Path, report: dict[str, Any]) -> None:
    fieldnames = [
        "case_id",
        "split",
        "domain",
        "reasoning_type",
        "answerable",
        "refused",
        "required_fact_recall",
        "forbidden_claim_rate",
        "citation_recall",
        "citation_precision",
        "refusal_correct",
        "internal_term_leak",
        "failure_buckets",
        "suggested_next_action",
    ]
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in report["results"]:
            writer.writerow(
                {
                    field: (";".join(row[field]) if field == "failure_buckets" else row.get(field))
                    for field in fieldnames
                }
            )


def write_failures(path: Path, report: dict[str, Any]) -> None:
    rows = [row for row in report["results"] if row["failure_buckets"]]
    lines = ["# Gold v2 answer evaluation failures", ""]
    if not rows:
        lines.append("No failures.")
    for row in rows:
        missing_facts = [fact["text"] for fact in row["facts"] if not fact["passed"]]
        triggered_claims = [claim["text"] for claim in row["forbidden_claims"] if claim["triggered"]]
        retrieved = (row.get("meta") or {}).get("retrieved_chunk_ids") or []
        lines.extend(
            [
                f"## {row['case_id']}",
                "",
                f"- Buckets: `{', '.join(row['failure_buckets'])}`",
                f"- Split: `{row['split']}`",
                f"- Reasoning: `{row['reasoning_type']}`",
                f"- Answerable: `{row['answerable']}`",
                f"- Refused: `{row['refused']}` expected `{row['expected_refusal']}`",
                f"- Question: {row.get('question')}",
                f"- Expected citations: `{', '.join(row['expected_citations'])}`",
                f"- Actual citations: `{', '.join(row['actual_citations'])}`",
                f"- Retrieved chunks: `{', '.join(map(str, retrieved[:10]))}`",
                f"- Missing facts: `{len(missing_facts)}`",
                f"- Triggered forbidden claims: `{len(triggered_claims)}`",
                f"- Suggested next action: `{row['suggested_next_action']}`",
                "",
            ]
        )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_report_files(report: dict[str, Any], out: Path) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")
    write_summary(report_sibling(out, "summary.md"), report)
    write_cases_csv(report_sibling(out, "cases.csv"), report)
    write_failures(report_sibling(out, "failures.md"), report)


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser()
    parser.add_argument("--gold", type=Path, nargs="+", default=[Path("evals/gold/dev.yaml")])
    parser.add_argument("--responses", type=Path, required=True)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    report = run(args.gold, args.responses)
    rendered = json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True)
    print(rendered)
    if args.out:
        write_report_files(report, args.out)
    return 1 if report["missing_response_ids"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
