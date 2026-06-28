"""A2 answer gate for C3 routed_intent_rerank after H3 pass.

The answer generator is fixed. A2 only swaps the retriever between the frozen
control and the H3-passed C3 candidate, then compares answer metrics.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import platform
import statistics
import subprocess
import sys
from pathlib import Path
from typing import Any

import yaml

from traffic_eval.answer.eval import run as run_answer_eval
from traffic_eval.answer.eval import write_report_files
from traffic_eval.answer.generation import (
    EXPANDED_CONTEXT_VARIANT,
    RETRIEVER_BM25_SAFE_ROUTER,
    RETRIEVER_ROUTED_INTENT_RERANK,
    generate_responses,
    write_jsonl,
)


CAMPAIGN = "A2"
CONTROL = RETRIEVER_BM25_SAFE_ROUTER
CANDIDATE = RETRIEVER_ROUTED_INTENT_RERANK
GENERATOR = EXPANDED_CONTEXT_VARIANT
VALID_DECISIONS = {"answer_gate_pass", "keep_frozen_control", "invalid_run"}
SLA_P95_MS = 250.0


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def git_value(*args: str) -> str | None:
    try:
        return subprocess.run(["git", *args], check=True, capture_output=True, text=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def normalized(path: Path) -> str:
    return path.as_posix().lstrip("./")


def load_h3_decision(path: Path) -> str:
    metrics = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    return str(metrics.get("decision") or "")


def validate_protocol(args: argparse.Namespace) -> dict[str, Any] | None:
    if args.protocol is None:
        return None
    protocol = yaml.safe_load(args.protocol.read_text(encoding="utf-8")) or {}
    if protocol.get("candidate", {}).get("retriever") != CANDIDATE:
        raise ValueError("protocol candidate retriever mismatch")
    if protocol.get("control", {}).get("retriever") != CONTROL:
        raise ValueError("protocol control retriever mismatch")
    if protocol.get("answer_generator", {}).get("variant") != args.variant:
        raise ValueError("protocol generator variant mismatch")
    if set(protocol.get("valid_decisions") or []) != VALID_DECISIONS:
        raise ValueError("protocol valid decisions mismatch")
    run_config = protocol.get("run_config") or {}
    if run_config.get("top_k") != args.top_k:
        raise ValueError("protocol top_k mismatch")
    if run_config.get("rank_depth") != args.rank_depth:
        raise ValueError("protocol rank_depth mismatch")
    if run_config.get("max_context_chunks") != args.max_context_chunks:
        raise ValueError("protocol max_context_chunks mismatch")
    if run_config.get("candidate_k") != args.candidate_k:
        raise ValueError("protocol candidate_k mismatch")
    inputs = protocol.get("inputs") or {}
    corpus = inputs.get("corpus") or {}
    if corpus.get("path") and normalized(args.chunks) != normalized(Path(corpus["path"])):
        raise ValueError("protocol corpus path mismatch")
    if corpus.get("sha256") and sha256_file(args.chunks) != corpus["sha256"]:
        raise ValueError("protocol corpus hash mismatch")
    if args.mode == "official":
        holdout = inputs.get("h3_holdout") or {}
        if len(args.gold) != 1:
            raise ValueError("official A2 must use exactly one holdout")
        if holdout.get("path") and normalized(args.gold[0]) != normalized(Path(holdout["path"])):
            raise ValueError("protocol holdout path mismatch")
        if holdout.get("sha256") and sha256_file(args.gold[0]) != holdout["sha256"]:
            raise ValueError("protocol holdout hash mismatch")
    thresholds = protocol.get("thresholds") or {}
    if float(thresholds.get("sla_p95_ms", SLA_P95_MS)) != SLA_P95_MS:
        raise ValueError("protocol SLA mismatch")
    return protocol


def latency_summary(responses: list[dict[str, Any]]) -> dict[str, float]:
    values = [float((row.get("meta") or {}).get("latency_ms") or 0.0) for row in responses]
    if not values:
        return {"avg_ms": 0.0, "p95_ms": 0.0}
    ordered = sorted(values)
    idx = min(len(ordered) - 1, max(0, int(0.95 * len(ordered)) - 1))
    return {"avg_ms": statistics.fmean(values), "p95_ms": ordered[idx]}


def compare_reports(
    *,
    control_report: dict[str, Any],
    candidate_report: dict[str, Any],
    control_responses: list[dict[str, Any]],
    candidate_responses: list[dict[str, Any]],
) -> dict[str, Any]:
    c0 = control_report["overall"]
    c1 = candidate_report["overall"]
    control_latency = latency_summary(control_responses)
    candidate_latency = latency_summary(candidate_responses)
    checks = {
        "missing_responses_zero": not candidate_report["missing_response_ids"] and not control_report["missing_response_ids"],
        "fact_recall_not_lower": c1.get("required_fact_recall", 0.0) >= c0.get("required_fact_recall", 0.0),
        "citation_recall_not_lower": c1.get("citation_recall", 0.0) >= c0.get("citation_recall", 0.0),
        "citation_precision_not_lower": c1.get("citation_precision", 0.0) >= c0.get("citation_precision", 0.0),
        "forbidden_claim_rate_zero": c1.get("forbidden_claim_rate", 1.0) == 0.0,
        "forbidden_claim_rate_not_higher": c1.get("forbidden_claim_rate", 1.0) <= c0.get("forbidden_claim_rate", 1.0),
        "refusal_accuracy_not_lower": c1.get("refusal_accuracy", 0.0) >= c0.get("refusal_accuracy", 0.0),
        "internal_term_leak_zero": c1.get("internal_term_leak_rate", 1.0) == 0.0,
        "latency_p95_sla": candidate_latency["p95_ms"] <= SLA_P95_MS,
    }
    decision = "answer_gate_pass" if all(checks.values()) else "keep_frozen_control"
    return {
        "decision": decision,
        "checks": checks,
        "control_overall": c0,
        "candidate_overall": c1,
        "control_latency": control_latency,
        "candidate_latency": candidate_latency,
    }


def write_per_case(path: Path, control_report: dict[str, Any], candidate_report: dict[str, Any]) -> None:
    control = {str(row["case_id"]): row for row in control_report["results"]}
    candidate = {str(row["case_id"]): row for row in candidate_report["results"]}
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
            c0 = control[case_id]
            c1 = candidate[case_id]
            regression = (
                c1["required_fact_recall"] < c0["required_fact_recall"]
                or c1["citation_recall"] < c0["citation_recall"]
                or c1["citation_precision"] < c0["citation_precision"]
                or (not c1["refusal_correct"] and c0["refusal_correct"])
            )
            writer.writerow(
                {
                    "case_id": case_id,
                    "domain": c1.get("domain"),
                    "reasoning_type": c1.get("reasoning_type"),
                    "control_fact_recall": c0["required_fact_recall"],
                    "candidate_fact_recall": c1["required_fact_recall"],
                    "control_citation_recall": c0["citation_recall"],
                    "candidate_citation_recall": c1["citation_recall"],
                    "control_citation_precision": c0["citation_precision"],
                    "candidate_citation_precision": c1["citation_precision"],
                    "control_refusal_correct": c0["refusal_correct"],
                    "candidate_refusal_correct": c1["refusal_correct"],
                    "candidate_failure_buckets": ";".join(c1["failure_buckets"]),
                    "candidate_regression": regression,
                }
            )


def write_decision(path: Path, summary: dict[str, Any]) -> None:
    lines = [
        "# A2 answer gate decision",
        "",
        f"Decision: `{summary['decision']}`",
        "",
        f"- Control retriever: `{CONTROL}`",
        f"- Candidate retriever: `{CANDIDATE}`",
        f"- Answer generator: `{GENERATOR}`",
        "",
        "## Checks",
        "",
    ]
    for key, value in summary["checks"].items():
        lines.append(f"- `{key}`: `{value}`")
    lines.extend(
        [
            "",
            "## Overall metrics",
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
        lines.append(f"| `{key}` | {summary['control_overall'].get(key, 0.0):.3f} | {summary['candidate_overall'].get(key, 0.0):.3f} |")
    lines.append(f"| `latency_p95_ms` | {summary['control_latency']['p95_ms']:.3f} | {summary['candidate_latency']['p95_ms']:.3f} |")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def run_gate(args: argparse.Namespace) -> dict[str, Any]:
    control_responses = generate_responses(
        gold_paths=args.gold,
        chunks_path=args.chunks,
        top_k=args.top_k,
        rank_depth=args.rank_depth,
        max_context_chunks=args.max_context_chunks,
        variant=args.variant,
        retriever=CONTROL,
        candidate_k=args.candidate_k,
    )
    candidate_responses = generate_responses(
        gold_paths=args.gold,
        chunks_path=args.chunks,
        top_k=args.top_k,
        rank_depth=args.rank_depth,
        max_context_chunks=args.max_context_chunks,
        variant=args.variant,
        retriever=CANDIDATE,
        candidate_k=args.candidate_k,
    )
    args.out_dir.mkdir(parents=True, exist_ok=True)
    control_dir = args.out_dir / "control"
    candidate_dir = args.out_dir / "candidate"
    control_dir.mkdir(exist_ok=True)
    candidate_dir.mkdir(exist_ok=True)
    control_responses_path = control_dir / "responses.jsonl"
    candidate_responses_path = candidate_dir / "responses.jsonl"
    write_jsonl(control_responses_path, control_responses)
    write_jsonl(candidate_responses_path, candidate_responses)
    control_report = run_answer_eval(args.gold, control_responses_path)
    candidate_report = run_answer_eval(args.gold, candidate_responses_path)
    write_report_files(control_report, control_dir / "answer_eval_report.json")
    write_report_files(candidate_report, candidate_dir / "answer_eval_report.json")
    summary = compare_reports(
        control_report=control_report,
        candidate_report=candidate_report,
        control_responses=control_responses,
        candidate_responses=candidate_responses,
    )
    summary.update(
        {
            "campaign": CAMPAIGN,
            "mode": args.mode,
            "case_count": candidate_report["gold_cases"],
            "evaluated_cases": candidate_report["evaluated_cases"],
            "control": CONTROL,
            "candidate": CANDIDATE,
            "answer_generator": args.variant,
            "top_k": args.top_k,
            "rank_depth": args.rank_depth,
            "max_context_chunks": args.max_context_chunks,
            "candidate_k": args.candidate_k,
        }
    )
    (args.out_dir / "a2-summary.yaml").write_text(yaml.safe_dump(summary, allow_unicode=True, sort_keys=False), encoding="utf-8")
    write_per_case(args.out_dir / "a2-per-case-comparison.csv", control_report, candidate_report)
    write_decision(args.out_dir / "a2-final-decision.md", summary)
    manifest = {
        "campaign": CAMPAIGN,
        "mode": args.mode,
        "git": {
            "commit": git_value("rev-parse", "HEAD"),
            "branch": git_value("branch", "--show-current"),
            "dirty": bool(git_value("status", "--porcelain")),
        },
        "runtime": {"python": sys.version, "platform": platform.platform()},
        "command": [sys.executable, "-m", "traffic_eval.answer.a2_gate", *sys.argv[1:]],
        "inputs": [{"path": str(path), "sha256": sha256_file(path), "bytes": path.stat().st_size} for path in [args.chunks, *args.gold]],
        "protocol_sha256": sha256_file(args.protocol) if args.protocol and args.protocol.is_file() else None,
    }
    (args.out_dir / "a2-run-manifest.yaml").write_text(yaml.safe_dump(manifest, allow_unicode=True, sort_keys=False), encoding="utf-8")
    return summary


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("rehearsal", "official"), required=True)
    parser.add_argument("--gold", type=Path, nargs="+", required=True)
    parser.add_argument("--chunks", type=Path, default=Path("data/laws/chunks/corpus_v1_chunks.jsonl"))
    parser.add_argument("--protocol", type=Path)
    parser.add_argument("--h3-metrics", type=Path, default=Path("data/laws/eval/research/h3_final_retrieval_gate/official_holdout/h3-metrics-summary.yaml"))
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--top-k", type=int, default=10)
    parser.add_argument("--rank-depth", type=int, default=50)
    parser.add_argument("--max-context-chunks", type=int, default=16)
    parser.add_argument("--candidate-k", type=int, default=50)
    parser.add_argument("--variant", default=GENERATOR, choices=[GENERATOR])
    return parser


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    args = build_parser().parse_args(argv)
    if args.mode == "official" and args.out_dir.exists() and any(args.out_dir.iterdir()):
        raise ValueError(f"official output directory already contains files: {args.out_dir}")
    if args.mode == "official" and load_h3_decision(args.h3_metrics) != "final_retrieval_pass":
        raise ValueError("official A2 requires H3 final_retrieval_pass")
    validate_protocol(args)
    summary = run_gate(args)
    if summary["decision"] not in VALID_DECISIONS:
        raise AssertionError(summary["decision"])
    print(json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
