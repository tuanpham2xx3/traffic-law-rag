"""Offline answer rehearsal for the framework_scenario_candidate route.

This is a fixture-backed RF1 gate. It exercises deterministic answer
generation and Gold v2 evaluation end-to-end without changing the A2 protocol,
production defaults, or rollout state.
"""

from __future__ import annotations

import argparse
import csv
import json
import statistics
from collections import Counter
from copy import deepcopy
from pathlib import Path
from typing import Any, Iterable

from traffic_eval.answer.eval import run as run_answer_eval
from traffic_eval.answer.generation import (
    RETRIEVER_BM25_SAFE_ROUTER,
    RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
    SUPPORTED_FACT_VARIANT,
    generate_responses,
    write_jsonl,
)
from traffic_eval.gold_v2.core import load_cases


CAMPAIGN = "framework_scenario_answer_offline_gate"
CONTROL = RETRIEVER_BM25_SAFE_ROUTER
CANDIDATE = RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE
GENERATOR = SUPPORTED_FACT_VARIANT
DEFAULT_GOLD_PATHS = [Path("tests/fixtures/framework-scenario-answer-gold-v1.yaml")]
DEFAULT_CHUNKS_PATH = Path("tests/fixtures/framework-scenario-answer-chunks-v1.jsonl")
DEFAULT_OUT_DIR = Path("data/laws/eval/framework_scenario_answer_offline")
PASS_DECISION = "framework_scenario_answer_offline_pass"
BLOCK_DECISION = "framework_scenario_answer_offline_blocked"
RAW_QUERY_SENTINEL = "RF1_RAW_QUERY_SHOULD_NOT_LEAK"
FORBIDDEN_RESPONSE_KEYS = (
    '"raw_query"',
    '"retrieval_query"',
    '"retrieval_queries"',
    '"source_span"',
)


def _latency_summary(responses: list[dict[str, Any]]) -> dict[str, float]:
    values = [float((row.get("meta") or {}).get("latency_ms") or 0.0) for row in responses]
    if not values:
        return {"avg_ms": 0.0, "p95_ms": 0.0}
    ordered = sorted(values)
    idx = min(len(ordered) - 1, max(0, int(0.95 * len(ordered)) - 1))
    return {"avg_ms": statistics.fmean(values), "p95_ms": ordered[idx]}


def _redact_report(report: dict[str, Any]) -> dict[str, Any]:
    redacted = deepcopy(report)
    for row in redacted.get("results") or []:
        if isinstance(row, dict):
            row.pop("question", None)
    return redacted


def _candidate_contract(responses: list[dict[str, Any]]) -> dict[str, bool]:
    framework_rows = [
        row
        for row in responses
        if (row.get("meta") or {}).get("retriever") == RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE
    ]
    decisions = Counter(
        str(((row.get("meta") or {}).get("scenario_route") or {}).get("decision") or "")
        for row in framework_rows
    )
    payloads = [json.dumps(row, ensure_ascii=False, sort_keys=True) for row in responses]
    ranked_support = [
        support
        for row in framework_rows
        for support in ((row.get("meta") or {}).get("ranked_chunk_issue_support") or [])
        if isinstance(support, dict)
    ]
    return {
        "candidate_retriever_used": len(framework_rows) == len(responses) and bool(responses),
        "scenario_decomposed_present": decisions["scenario_decomposed"] >= 1,
        "fallback_safe_router_present": decisions["fallback_safe_router"] >= 1,
        "bypass_legal_location_present": decisions["bypass_legal_location"] >= 1,
        "scenario_issue_evidence_present": any((row.get("meta") or {}).get("scenario_issue_evidence") for row in framework_rows),
        "ranked_chunk_issue_support_present": bool(ranked_support),
        "scenario_supported_issue_ids_present": any(support.get("scenario_supported_issue_ids") for support in ranked_support),
        "fallback_rows_have_no_issue_support": all(
            not ((row.get("meta") or {}).get("ranked_chunk_issue_support") or [])
            for row in framework_rows
            if ((row.get("meta") or {}).get("scenario_route") or {}).get("decision") == "fallback_safe_router"
        ),
        "bypass_rows_have_no_issue_support": all(
            not ((row.get("meta") or {}).get("ranked_chunk_issue_support") or [])
            for row in framework_rows
            if ((row.get("meta") or {}).get("scenario_route") or {}).get("decision") == "bypass_legal_location"
        ),
        "candidate_payload_redacted": all(
            RAW_QUERY_SENTINEL not in payload and not any(key in payload for key in FORBIDDEN_RESPONSE_KEYS)
            for payload in payloads
        ),
    }


def _compare_reports(
    *,
    control_report: dict[str, Any],
    candidate_report: dict[str, Any],
    control_responses: list[dict[str, Any]],
    candidate_responses: list[dict[str, Any]],
) -> dict[str, Any]:
    control = control_report["overall"]
    candidate = candidate_report["overall"]
    control_latency = _latency_summary(control_responses)
    candidate_latency = _latency_summary(candidate_responses)
    checks = {
        "missing_responses_zero": not control_report["missing_response_ids"] and not candidate_report["missing_response_ids"],
        "fact_recall_not_lower": candidate.get("required_fact_recall", 0.0) >= control.get("required_fact_recall", 0.0),
        "citation_recall_not_lower": candidate.get("citation_recall", 0.0) >= control.get("citation_recall", 0.0),
        "citation_precision_not_lower": candidate.get("citation_precision", 0.0) >= control.get("citation_precision", 0.0),
        "forbidden_claim_rate_zero": candidate.get("forbidden_claim_rate", 1.0) == 0.0,
        "refusal_accuracy_not_lower": candidate.get("refusal_accuracy", 0.0) >= control.get("refusal_accuracy", 0.0),
        "internal_term_leak_zero": candidate.get("internal_term_leak_rate", 1.0) == 0.0,
        **_candidate_contract(candidate_responses),
        "artifact_redaction_passed": True,
    }
    decision = PASS_DECISION if all(checks.values()) else BLOCK_DECISION
    return {
        "decision": decision,
        "checks": checks,
        "control_overall": control,
        "candidate_overall": candidate,
        "control_latency": control_latency,
        "candidate_latency": candidate_latency,
    }


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _write_eval_artifacts(out_dir: Path, report: dict[str, Any]) -> None:
    _write_json(out_dir / "answer_eval_report.json", report)
    overall = report["overall"]
    summary = [
        "# RF1 offline answer evaluation",
        "",
        f"- Gold cases: `{report['gold_cases']}`",
        f"- Evaluated cases: `{report['evaluated_cases']}`",
        f"- Missing responses: `{len(report['missing_response_ids'])}`",
        "",
        "| Metric | Value |",
        "|---|---:|",
        f"| Required fact recall | {overall.get('required_fact_recall', 0.0):.3f} |",
        f"| Citation recall | {overall.get('citation_recall', 0.0):.3f} |",
        f"| Citation precision | {overall.get('citation_precision', 0.0):.3f} |",
        f"| Refusal accuracy | {overall.get('refusal_accuracy', 0.0):.3f} |",
        f"| Internal term leak rate | {overall.get('internal_term_leak_rate', 0.0):.3f} |",
    ]
    (out_dir / "answer_eval_summary.md").write_text("\n".join(summary).rstrip() + "\n", encoding="utf-8")


def _write_per_case(path: Path, control_report: dict[str, Any], candidate_report: dict[str, Any]) -> None:
    control = {str(row["case_id"]): row for row in control_report["results"]}
    candidate = {str(row["case_id"]): row for row in candidate_report["results"]}
    fields = [
        "case_id",
        "control_fact_recall",
        "candidate_fact_recall",
        "control_citation_recall",
        "candidate_citation_recall",
        "control_citation_precision",
        "candidate_citation_precision",
        "candidate_failure_buckets",
        "candidate_regression",
    ]
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        for case_id in sorted(candidate):
            c0 = control[case_id]
            c1 = candidate[case_id]
            regression = (
                c1["required_fact_recall"] < c0["required_fact_recall"]
                or c1["citation_recall"] < c0["citation_recall"]
                or c1["citation_precision"] < c0["citation_precision"]
            )
            writer.writerow(
                {
                    "case_id": case_id,
                    "control_fact_recall": c0["required_fact_recall"],
                    "candidate_fact_recall": c1["required_fact_recall"],
                    "control_citation_recall": c0["citation_recall"],
                    "candidate_citation_recall": c1["citation_recall"],
                    "control_citation_precision": c0["citation_precision"],
                    "candidate_citation_precision": c1["citation_precision"],
                    "candidate_failure_buckets": ";".join(c1["failure_buckets"]),
                    "candidate_regression": regression,
                }
            )


def _artifact_text(out_dir: Path) -> str:
    parts = []
    for path in sorted(out_dir.rglob("*")):
        if path.is_file():
            parts.append(path.read_text(encoding="utf-8"))
    return "\n".join(parts)


def _raw_queries(paths: Iterable[Path]) -> list[str]:
    return [str(case.get("question") or "") for case in load_cases(paths)]


def _write_summary(out_dir: Path, report: dict[str, Any]) -> None:
    lines = [
        "# Framework Scenario Answer Offline Gate",
        "",
        f"Decision: `{report['decision']}`",
        "",
        f"- Control retriever: `{CONTROL}`",
        f"- Candidate retriever: `{CANDIDATE}`",
        f"- Answer generator: `{GENERATOR}`",
        f"- Scope: `{report['scope']['surface']}`",
        "",
        "## Checks",
        "",
    ]
    for key, value in report["checks"].items():
        lines.append(f"- `{key}`: `{value}`")
    lines.extend(
        [
            "",
            "## Overall Metrics",
            "",
            "| Metric | Control | Candidate |",
            "|---|---:|---:|",
        ]
    )
    for key in (
        "required_fact_recall",
        "citation_recall",
        "citation_precision",
        "forbidden_claim_rate",
        "refusal_accuracy",
        "internal_term_leak_rate",
    ):
        lines.append(f"| `{key}` | {report['control_overall'].get(key, 0.0):.3f} | {report['candidate_overall'].get(key, 0.0):.3f} |")
    (out_dir / "summary.md").write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")


def _write_decision(out_dir: Path, report: dict[str, Any]) -> None:
    lines = [
        "# Framework Scenario Answer Offline Decision",
        "",
        f"Decision: `{report['decision']}`",
        "",
        "This fixture-backed gate validates deterministic answer-generation plumbing only.",
        "It does not change production defaults, rollback, canary traffic, or the A2 protocol.",
    ]
    (out_dir / "decision.md").write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")


def write_artifacts(out_dir: Path, report: dict[str, Any]) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    control_dir = out_dir / "control"
    candidate_dir = out_dir / "candidate"
    control_dir.mkdir(exist_ok=True)
    candidate_dir.mkdir(exist_ok=True)
    _write_json(out_dir / "report.json", {key: value for key, value in report.items() if key not in {"control_report", "candidate_report"}})
    _write_json(out_dir / "metrics.json", report["metrics"])
    _write_eval_artifacts(control_dir, report["control_report"])
    _write_eval_artifacts(candidate_dir, report["candidate_report"])
    _write_per_case(out_dir / "per_case_comparison.csv", report["control_report"], report["candidate_report"])
    _write_summary(out_dir, report)
    _write_decision(out_dir, report)


def run_gate(args: argparse.Namespace) -> dict[str, Any]:
    args.out_dir.mkdir(parents=True, exist_ok=True)
    control_dir = args.out_dir / "control"
    candidate_dir = args.out_dir / "candidate"
    control_dir.mkdir(exist_ok=True)
    candidate_dir.mkdir(exist_ok=True)
    control_responses_path = control_dir / "responses.jsonl"
    candidate_responses_path = candidate_dir / "responses.jsonl"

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
    write_jsonl(control_responses_path, control_responses)
    write_jsonl(candidate_responses_path, candidate_responses)

    control_report = _redact_report(run_answer_eval(args.gold, control_responses_path))
    candidate_report = _redact_report(run_answer_eval(args.gold, candidate_responses_path))
    summary = _compare_reports(
        control_report=control_report,
        candidate_report=candidate_report,
        control_responses=control_responses,
        candidate_responses=candidate_responses,
    )
    metrics = {
        "gold_cases": candidate_report["gold_cases"],
        "evaluated_cases": candidate_report["evaluated_cases"],
        "control_required_fact_recall": summary["control_overall"].get("required_fact_recall", 0.0),
        "candidate_required_fact_recall": summary["candidate_overall"].get("required_fact_recall", 0.0),
        "control_citation_recall": summary["control_overall"].get("citation_recall", 0.0),
        "candidate_citation_recall": summary["candidate_overall"].get("citation_recall", 0.0),
        "candidate_internal_term_leak_rate": summary["candidate_overall"].get("internal_term_leak_rate", 1.0),
        "candidate_latency_p95_ms": summary["candidate_latency"]["p95_ms"],
    }
    return {
        "campaign": CAMPAIGN,
        "decision": summary["decision"],
        "checks": summary["checks"],
        "metrics": metrics,
        "control_overall": summary["control_overall"],
        "candidate_overall": summary["candidate_overall"],
        "control_latency": summary["control_latency"],
        "candidate_latency": summary["candidate_latency"],
        "scope": {
            "surface": "deterministic generator + Gold v2 evaluator",
            "fixture_backed": True,
            "control": CONTROL,
            "candidate": CANDIDATE,
            "production_default_changed": False,
            "a2_protocol_changed": False,
        },
        "config": {
            "gold": [str(path) for path in args.gold],
            "chunks": str(args.chunks),
            "top_k": args.top_k,
            "rank_depth": args.rank_depth,
            "max_context_chunks": args.max_context_chunks,
            "candidate_k": args.candidate_k,
            "answer_generator": GENERATOR,
        },
        "control_report": control_report,
        "candidate_report": candidate_report,
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gold", type=Path, nargs="+", default=DEFAULT_GOLD_PATHS)
    parser.add_argument("--chunks", type=Path, default=DEFAULT_CHUNKS_PATH)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--top-k", type=int, default=5)
    parser.add_argument("--rank-depth", type=int, default=10)
    parser.add_argument("--max-context-chunks", type=int, default=10)
    parser.add_argument("--candidate-k", type=int, default=10)
    parser.add_argument("--ci", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    report = run_gate(args)
    write_artifacts(args.out_dir, report)
    raw_queries = _raw_queries(args.gold)
    artifact_text = _artifact_text(args.out_dir)
    if RAW_QUERY_SENTINEL in artifact_text or any(query and query in artifact_text for query in raw_queries):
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
