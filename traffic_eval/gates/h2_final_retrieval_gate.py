"""H2 final retrieval gate for C1 calibrated_doc_guard.

This harness is intentionally separate from the C1 research script because H2
is allowed to open the frozen H1 holdout exactly once, after pre-registration
and hash verification.
"""

from __future__ import annotations

import argparse
import csv
import shutil
import hashlib
import json
import platform
import statistics
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import yaml

from traffic_corpus.chunking.bm25 import build_bm25_index
from traffic_eval.campaigns.c1_safe_router_recovery import (
    CONTROL,
    REFERENCE,
    _domain_losses,
    _run_once,
    _signature,
    case_regressions,
)
from traffic_eval.retrieval.ablation import load_gold_cases, load_jsonl, summarize_results


CANDIDATE = "calibrated_doc_guard"
VALID_DECISIONS = {"final_retrieval_pass", "keep_frozen_control", "invalid_run"}
SLA_P95_MS = 100.0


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


def load_h1_manifest(path: Path) -> dict[str, Any]:
    manifest = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    if manifest.get("status") != "frozen":
        raise ValueError("H1 manifest is not frozen")
    if manifest.get("max_runs") != 1:
        raise ValueError("H1 manifest must declare max_runs=1")
    root = path.parent
    for rel, expected in (manifest.get("artifact_hashes") or {}).items():
        artifact = root / rel
        if artifact.is_file() and sha256_file(artifact) != expected:
            raise ValueError(f"H1 manifest hash mismatch: {rel}")
    return manifest


def _normalized_path(path: Path) -> str:
    return path.as_posix().lstrip("./")


def validate_protocol(args: argparse.Namespace, *, official_h1_manifest: Path | None) -> dict[str, Any] | None:
    if args.protocol is None:
        return None
    if not args.protocol.is_file():
        raise ValueError(f"protocol file not found: {args.protocol}")
    protocol = yaml.safe_load(args.protocol.read_text(encoding="utf-8")) or {}

    if protocol.get("candidate", {}).get("name") != CANDIDATE:
        raise ValueError("protocol candidate does not match H2 candidate")
    if protocol.get("control", {}).get("name") != CONTROL:
        raise ValueError("protocol control does not match H2 control")
    if protocol.get("reference", {}).get("name") != REFERENCE:
        raise ValueError("protocol reference does not match H2 reference")
    if set(protocol.get("valid_decisions") or []) != VALID_DECISIONS:
        raise ValueError("protocol valid decisions do not match closed H2 decision set")

    run_config = protocol.get("run_config") or {}
    if run_config.get("top_k") != args.top_k:
        raise ValueError("protocol top_k does not match command")
    if run_config.get("repeats") != args.repeats:
        raise ValueError("protocol repeats does not match command")
    if run_config.get("c2_reranker_allowed") is not False:
        raise ValueError("protocol must disallow C2 reranker")

    inputs = protocol.get("inputs") or {}
    corpus = inputs.get("corpus") or {}
    if corpus.get("path") and _normalized_path(args.chunks) != _normalized_path(Path(corpus["path"])):
        raise ValueError("protocol corpus path does not match command")
    if corpus.get("sha256") and sha256_file(args.chunks) != corpus["sha256"]:
        raise ValueError("protocol corpus hash mismatch")

    if args.mode == "official":
        holdout = inputs.get("h1_holdout") or {}
        expected_holdout = holdout.get("path")
        if len(args.gold) != 1:
            raise ValueError("official H2 must use exactly one holdout file")
        if expected_holdout and _normalized_path(args.gold[0]) != _normalized_path(Path(expected_holdout)):
            raise ValueError("protocol holdout path does not match command")
        if holdout.get("sha256") and sha256_file(args.gold[0]) != holdout["sha256"]:
            raise ValueError("protocol holdout hash mismatch")
        if official_h1_manifest is None:
            raise ValueError("official H2 requires H1 manifest for protocol validation")
        if holdout.get("manifest") and _normalized_path(official_h1_manifest) != _normalized_path(Path(holdout["manifest"])):
            raise ValueError("protocol H1 manifest path does not match command")
        if holdout.get("manifest_sha256") and sha256_file(official_h1_manifest) != holdout["manifest_sha256"]:
            raise ValueError("protocol H1 manifest hash mismatch")

    thresholds = protocol.get("thresholds") or {}
    if float(thresholds.get("sla_p95_ms", SLA_P95_MS)) != SLA_P95_MS:
        raise ValueError("protocol SLA does not match harness SLA")
    return protocol


def validate_official_inputs(gold_paths: list[Path], h1_manifest: Path | None) -> dict[str, Any] | None:
    stems = {path.stem.casefold() for path in gold_paths}
    if "holdout-frozen" in stems:
        if h1_manifest is None:
            raise ValueError("official holdout run requires --h1-manifest")
        if len(gold_paths) != 1 or _normalized_path(gold_paths[0]) != "evals/gold/h1/holdout-frozen.yaml":
            raise ValueError("official H2 may only use evals/gold/h1/holdout-frozen.yaml as holdout input")
        return load_h1_manifest(h1_manifest)
    if any(stem in {"test", "holdout", "fresh_holdout"} for stem in stems):
        raise ValueError("official H2 may only use evals/gold/h1/holdout-frozen.yaml as holdout input")
    return None


def run_gate(
    *,
    chunks_path: Path,
    gold_paths: list[Path],
    top_k: int,
    repeats: int,
) -> dict[str, Any]:
    chunks = load_jsonl(chunks_path)
    cases = load_gold_cases(gold_paths)
    chunk_ids = {chunk["chunk_id"] for chunk in chunks}
    missing = sorted({chunk_id for case in cases for chunk_id in case["relevant_chunk_ids"] if chunk_id not in chunk_ids})
    if missing:
        raise ValueError(f"gold set contains missing chunk ids: {missing[:10]}")

    index = build_bm25_index(chunks)
    all_rows: dict[str, list[dict[str, Any]]] = {}
    decisions: list[dict[str, Any]] = []
    deterministic: dict[str, bool] = {}
    for name in (CONTROL, REFERENCE, CANDIDATE):
        repeated = [_run_once(index, cases, name, top_k) for _ in range(repeats)]
        first_rows, first_decisions = repeated[0]
        for i, row in enumerate(first_rows):
            row["latency_ms"] = statistics.median(run_rows[i]["latency_ms"] for run_rows, _ in repeated)
        all_rows[name] = first_rows
        decisions.extend(first_decisions)
        deterministic[name] = all(_signature(rows) == _signature(repeated[0][0]) for rows, _ in repeated[1:])

    metrics = {name: summarize_results(rows) for name, rows in all_rows.items()}
    regressions_vs_control = case_regressions(all_rows[CANDIDATE], all_rows[CONTROL])
    regressions_vs_reference = case_regressions(all_rows[CANDIDATE], all_rows[REFERENCE])
    support_losses = _domain_losses(all_rows[CANDIDATE], all_rows[CONTROL])
    checks = {
        "zero_regression_vs_control": not regressions_vs_control,
        "zero_regression_vs_bm25_reference": not regressions_vs_reference,
        "all_recall_gte_control": metrics[CANDIDATE]["all_recall_at_10"] >= metrics[CONTROL]["all_recall_at_10"],
        "chunk_recall_gte_control": metrics[CANDIDATE]["mean_relevant_chunk_recall_at_10"] >= metrics[CONTROL]["mean_relevant_chunk_recall_at_10"],
        "doc_recall_gte_control": metrics[CANDIDATE]["mean_supporting_doc_recall_at_10"] >= metrics[CONTROL]["mean_supporting_doc_recall_at_10"],
        "mrr_gte_control": metrics[CANDIDATE]["mrr_at_10"] >= metrics[CONTROL]["mrr_at_10"],
        "supporting_doc_r10_not_decrease": metrics[CANDIDATE]["mean_supporting_doc_recall_at_10"] >= metrics[CONTROL]["mean_supporting_doc_recall_at_10"],
        "p95_sla": metrics[CANDIDATE]["latency_ms_p95"] <= SLA_P95_MS,
        "determinism_candidate": deterministic[CANDIDATE],
        "determinism_control": deterministic[CONTROL],
        "no_missing_case": len(all_rows[CANDIDATE]) == len(cases) == len(all_rows[CONTROL]),
        "no_empty_result": metrics[CANDIDATE]["empty_result_rate"] == 0.0,
    }
    decision = "final_retrieval_pass" if all(checks.values()) else "keep_frozen_control"
    return {
        "campaign": "H2",
        "candidate": CANDIDATE,
        "control": CONTROL,
        "reference": REFERENCE,
        "top_k": top_k,
        "repeats": repeats,
        "case_count": len(cases),
        "metrics": metrics,
        "rows": all_rows,
        "router_decisions": decisions,
        "deterministic": deterministic,
        "regressions_vs_control": regressions_vs_control,
        "regressions_vs_reference": regressions_vs_reference,
        "domain_support_losses_vs_control": support_losses,
        "checks": checks,
        "decision": decision,
    }


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    with path.open("w", encoding="utf-8") as stream:
        for row in rows:
            stream.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")


def write_per_case(path: Path, report: dict[str, Any]) -> None:
    control = {(row["dataset"], row["id"]): row for row in report["rows"][CONTROL]}
    candidate = {(row["dataset"], row["id"]): row for row in report["rows"][CANDIDATE]}
    fields = [
        "dataset",
        "id",
        "domain",
        "control_all_relevant",
        "candidate_all_relevant",
        "control_chunk_recall",
        "candidate_chunk_recall",
        "control_doc_recall",
        "candidate_doc_recall",
        "control_rank",
        "candidate_rank",
        "candidate_regression",
        "control_latency_ms",
        "candidate_latency_ms",
    ]
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        for key in sorted(candidate):
            c = candidate[key]
            b = control[key]
            writer.writerow(
                {
                    "dataset": key[0],
                    "id": key[1],
                    "domain": c.get("domain"),
                    "control_all_relevant": b["all_relevant_at_10"],
                    "candidate_all_relevant": c["all_relevant_at_10"],
                    "control_chunk_recall": b["relevant_chunk_recall_at_10"],
                    "candidate_chunk_recall": c["relevant_chunk_recall_at_10"],
                    "control_doc_recall": b["supporting_doc_recall_at_10"],
                    "candidate_doc_recall": c["supporting_doc_recall_at_10"],
                    "control_rank": b["rank"],
                    "candidate_rank": c["rank"],
                    "candidate_regression": bool(b["all_relevant_at_10"] and not c["all_relevant_at_10"]),
                    "control_latency_ms": b["latency_ms"],
                    "candidate_latency_ms": c["latency_ms"],
                }
            )


def write_artifacts(out_dir: Path, report: dict[str, Any], args: argparse.Namespace, h1_manifest: dict[str, Any] | None) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    if args.protocol and args.protocol.is_file():
        shutil.copyfile(args.protocol, out_dir / "h2-gate-protocol.yaml")
    write_jsonl(out_dir / "h2-control-run.jsonl", report["rows"][CONTROL])
    write_jsonl(out_dir / "h2-c1-run.jsonl", report["rows"][CANDIDATE])
    write_per_case(out_dir / "h2-per-case-comparison.csv", report)
    (out_dir / "h2-metrics-summary.yaml").write_text(
        yaml.safe_dump(
            {
                "candidate": CANDIDATE,
                "control": CONTROL,
                "reference": REFERENCE,
                "metrics": report["metrics"],
                "checks": report["checks"],
                "decision": report["decision"],
            },
            allow_unicode=True,
            sort_keys=False,
        ),
        encoding="utf-8",
    )
    (out_dir / "h2-determinism-report.yaml").write_text(
        yaml.safe_dump({"deterministic": report["deterministic"]}, sort_keys=False),
        encoding="utf-8",
    )
    freeze = {
        "campaign": "H2",
        "mode": args.mode,
        "git": {
            "commit": git_value("rev-parse", "HEAD"),
            "branch": git_value("branch", "--show-current"),
            "dirty": bool(git_value("status", "--porcelain")),
        },
        "runtime": {"python": sys.version, "platform": platform.platform()},
        "command": [sys.executable, "-m", "research.h2_final_retrieval_gate", *sys.argv[1:]],
        "inputs": [{"path": str(path), "sha256": sha256_file(path), "bytes": path.stat().st_size} for path in [args.chunks, *args.gold]],
        "h1_manifest_status": h1_manifest.get("status") if h1_manifest else None,
        "candidate": CANDIDATE,
        "control": CONTROL,
        "reference": REFERENCE,
        "top_k": args.top_k,
        "sla_p95_ms": SLA_P95_MS,
        "protocol_sha256": sha256_file(args.protocol) if args.protocol and args.protocol.is_file() else None,
    }
    (out_dir / "h2-freeze-manifest.yaml").write_text(
        yaml.safe_dump(freeze, allow_unicode=True, sort_keys=False), encoding="utf-8"
    )
    decision_lines = [
        "# H2 final retrieval decision",
        "",
        f"Decision: `{report['decision']}`",
        "",
        f"- Candidate: `{CANDIDATE}`",
        f"- Control: `{CONTROL}`",
        f"- Cases: `{report['case_count']}`",
        f"- Top-k: `{report['top_k']}`",
        "",
        "## Checks",
        "",
    ]
    for key, value in report["checks"].items():
        decision_lines.append(f"- `{key}`: `{value}`")
    (out_dir / "h2-final-decision.md").write_text("\n".join(decision_lines) + "\n", encoding="utf-8")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("rehearsal", "official"), required=True)
    parser.add_argument("--chunks", type=Path, default=Path("data/laws/chunks/corpus_v1_chunks.jsonl"))
    parser.add_argument("--gold", type=Path, nargs="+", required=True)
    parser.add_argument("--h1-manifest", type=Path)
    parser.add_argument("--protocol", type=Path)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--top-k", type=int, default=10)
    parser.add_argument("--repeats", type=int, default=3)
    return parser


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    args = build_parser().parse_args(argv)
    if args.mode == "official" and args.out_dir.exists() and any(args.out_dir.iterdir()):
        raise ValueError(f"official output directory already contains files: {args.out_dir}")
    h1_manifest = validate_official_inputs(args.gold, args.h1_manifest) if args.mode == "official" else None
    validate_protocol(args, official_h1_manifest=args.h1_manifest if args.mode == "official" else None)
    report = run_gate(chunks_path=args.chunks, gold_paths=args.gold, top_k=args.top_k, repeats=args.repeats)
    if report["decision"] not in VALID_DECISIONS:
        raise AssertionError(report["decision"])
    write_artifacts(args.out_dir, report, args, h1_manifest)
    print(json.dumps({"decision": report["decision"], "checks": report["checks"], "metrics": report["metrics"]}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
