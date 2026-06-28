"""Round 0 runner for the bounded Phase 4/5 improvement campaign."""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import os
import platform
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from traffic_corpus.chunking.bm25 import build_bm25_index
from traffic_eval.retrieval.ablation import (
    Variant,
    evaluate_case,
    load_gold_cases,
    load_jsonl,
    search_variant,
    summarize_results,
)


DEFAULT_GOLD_PATHS = [Path("evals/gold/dev.yaml"), Path("evals/gold/validation.yaml")]
DEFAULT_CHUNKS_PATH = Path("data/laws/chunks/corpus_v1_chunks.jsonl")
DEFAULT_METADATA_PATH = Path("data/laws/metadata/validity_overrides.yaml")
DEFAULT_TRIAGE_PATH = Path(
    "data/laws/eval/research/gold_v2_answer_phase6_7/triage_rerun/triage_report.json"
)
DEFAULT_WORKFLOW_PATH = Path("evals/workflow/phase-4-5-bounded-improvement.yaml")
DEFAULT_OUT_DIR = Path("data/laws/eval/research/r45_bounded_campaign/round_0")
CONTROLS = [Variant("bm25_safe_router", safe_router=True), Variant("bm25_baseline")]


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def git_value(*args: str) -> str | None:
    try:
        completed = subprocess.run(
            ["git", *args],
            check=True,
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
    except (OSError, subprocess.CalledProcessError):
        return None
    return completed.stdout.strip()


def dependency_snapshot() -> list[str]:
    try:
        completed = subprocess.run(
            [sys.executable, "-m", "pip", "freeze"],
            check=True,
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
    except (OSError, subprocess.CalledProcessError):
        return []
    return sorted(line for line in completed.stdout.splitlines() if line.strip())


def input_manifest(paths: list[Path]) -> list[dict[str, Any]]:
    rows = []
    for path in paths:
        if not path.exists():
            raise FileNotFoundError(path)
        rows.append(
            {
                "path": str(path),
                "bytes": path.stat().st_size,
                "sha256": sha256_file(path),
            }
        )
    return rows


def validate_round_zero_gold(gold_paths: list[Path]) -> None:
    forbidden = [path for path in gold_paths if path.stem.casefold() == "test"]
    if forbidden:
        raise ValueError(
            "Round 0 must not load the legacy test split: "
            + ", ".join(str(path) for path in forbidden)
        )


def load_frozen_backlog(path: Path) -> dict[str, list[str]]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    result = {"phase4": [], "phase5": []}
    for row in raw.get("rows") or []:
        action = row.get("final_action")
        if action == "phase4_rerank_candidate":
            result["phase4"].append(str(row["case_id"]))
        elif action == "phase5_graph_validity_candidate":
            result["phase5"].append(str(row["case_id"]))
    return {key: sorted(values) for key, values in result.items()}


def benchmark_controls(
    *,
    chunks_path: Path,
    gold_paths: list[Path],
    top_k: int,
) -> dict[str, Any]:
    validate_round_zero_gold(gold_paths)
    chunks = load_jsonl(chunks_path)
    cases = load_gold_cases(gold_paths)
    index = build_bm25_index(chunks)
    results: list[dict[str, Any]] = []
    summaries: dict[str, dict[str, Any]] = {}
    for variant in CONTROLS:
        variant_rows = []
        for case in cases:
            started = time.perf_counter()
            rows, filters = search_variant(index, case["query"], variant, top_k=top_k)
            elapsed_ms = (time.perf_counter() - started) * 1000
            result = evaluate_case(
                case,
                rows,
                top_k=top_k,
                elapsed_ms=elapsed_ms,
                filters=filters,
            )
            result["variant"] = variant.name
            variant_rows.append(result)
            results.append(result)
        summaries[variant.name] = summarize_results(variant_rows)
    return {
        "scope": "round_0_dev_validation_only",
        "case_count": len(cases),
        "gold_paths": [str(path) for path in gold_paths],
        "top_k": top_k,
        "production_control": "bm25_safe_router",
        "research_reference": "bm25_baseline",
        "summary": summaries,
        "results": results,
    }


def build_manifest(
    *,
    args: argparse.Namespace,
    inputs: list[Path],
    backlog: dict[str, list[str]],
) -> dict[str, Any]:
    status = git_value("status", "--porcelain")
    return {
        "campaign": "r45_bounded_improvement",
        "round": "R0",
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "command": [sys.executable, "-m", "research.r45_campaign", *sys.argv[1:]],
        "inputs": input_manifest(inputs),
        "git": {
            "commit": git_value("rev-parse", "HEAD"),
            "branch": git_value("branch", "--show-current"),
            "dirty": bool(status),
            "status_porcelain": status.splitlines() if status else [],
        },
        "environment": {
            "label": args.environment_label,
            "production_equivalent_verified": args.production_equivalent,
            "python": sys.version,
            "executable": sys.executable,
            "platform": platform.platform(),
            "machine": platform.machine(),
            "processor": platform.processor(),
            "cpu_count": os.cpu_count(),
            "dependencies": dependency_snapshot(),
        },
        "controls": {
            "promotion": "bm25_safe_router",
            "research_reference": "bm25_baseline",
        },
        "split_policy": {
            "loaded": [path.stem for path in args.gold],
            "legacy_test_loaded": False,
            "fresh_holdout_loaded": False,
        },
        "frozen_backlog": backlog,
        "budget": {
            "phase4_max_rounds": 3,
            "phase5_max_rounds": 3,
            "max_variant_evaluations": 14,
        },
    }


def write_summary(
    path: Path,
    *,
    report: dict[str, Any],
    manifest: dict[str, Any],
    decision: dict[str, Any],
) -> None:
    control = report["summary"]["bm25_safe_router"]
    reference = report["summary"]["bm25_baseline"]
    lines = [
        "# R45 Round 0 Summary",
        "",
        f"- Cases: `{report['case_count']}` (dev + validation only)",
        "- Production control: `bm25_safe_router`",
        "- Research reference: `bm25_baseline`",
        f"- Environment: `{manifest['environment']['label']}`",
        f"- Production-equivalent verified: `{manifest['environment']['production_equivalent_verified']}`",
        f"- Decision: `{decision['status']}`",
        "",
        "## Canonical Controls",
        "",
        "| Variant | All R@10 | Chunk R@10 | Doc R@10 | MRR@10 | Avg ms | P95 ms |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for name, metrics in (
        ("bm25_safe_router", control),
        ("bm25_baseline", reference),
    ):
        lines.append(
            f"| `{name}` | {metrics['all_recall_at_10']:.3f} | "
            f"{metrics['mean_relevant_chunk_recall_at_10']:.3f} | "
            f"{metrics['mean_supporting_doc_recall_at_10']:.3f} | "
            f"{metrics['mrr_at_10']:.3f} | {metrics['latency_ms_avg']:.3f} | "
            f"{metrics['latency_ms_p95']:.3f} |"
        )
    lines.extend(
        [
            "",
            "## Preconditions",
            "",
            "- Legacy test was not loaded.",
            "- Input hashes and environment fingerprint are in `run_manifest.json`.",
            "- Promotion remains blocked until a fresh holdout is created and locked.",
        ]
    )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def run_round_zero(args: argparse.Namespace) -> dict[str, Any]:
    validate_round_zero_gold(args.gold)
    args.out_dir.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger("r45.round0")
    logger.handlers.clear()
    logger.setLevel(logging.INFO)
    handler = logging.FileHandler(args.out_dir / "campaign.log", encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)sZ %(levelname)s %(message)s"))
    logger.addHandler(handler)

    logger.info("round_0_started")
    inputs = [*args.gold, args.chunks, args.metadata, args.triage, args.workflow]
    backlog = load_frozen_backlog(args.triage)
    if len(backlog["phase4"]) != 5 or len(backlog["phase5"]) != 8:
        raise ValueError(
            f"frozen backlog mismatch: phase4={len(backlog['phase4'])}, "
            f"phase5={len(backlog['phase5'])}"
        )
    manifest = build_manifest(args=args, inputs=inputs, backlog=backlog)
    logger.info("inputs_hashed count=%d", len(manifest["inputs"]))
    report = benchmark_controls(
        chunks_path=args.chunks,
        gold_paths=args.gold,
        top_k=args.top_k,
    )
    logger.info("canonical_controls_completed cases=%d", report["case_count"])
    decision = {
        "status": "round_0_complete",
        "next": "repair_and_verify_phase_harnesses",
        "promotion_blocked": True,
        "blockers": [
            "fresh locked holdout does not yet exist",
            *(
                []
                if args.production_equivalent
                else ["benchmark environment has not been verified as production-equivalent"]
            ),
        ],
    }

    (args.out_dir / "run_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True),
        encoding="utf-8",
    )
    (args.out_dir / "baseline_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True),
        encoding="utf-8",
    )
    (args.out_dir / "decision.json").write_text(
        json.dumps(decision, ensure_ascii=False, indent=2, sort_keys=True),
        encoding="utf-8",
    )
    registry_row = {
        "run_id": "R0-canonical-controls",
        "hypothesis": "Freeze production control and research reference before optimization.",
        "parent_run": None,
        "variants": ["bm25_safe_router", "bm25_baseline"],
        "outcome": decision["status"],
    }
    (args.out_dir / "experiment_registry.jsonl").write_text(
        json.dumps(registry_row, ensure_ascii=False, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    write_summary(
        args.out_dir / "summary.md",
        report=report,
        manifest=manifest,
        decision=decision,
    )
    logger.info("round_0_completed status=%s", decision["status"])
    return {"manifest": manifest, "report": report, "decision": decision}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run R45 campaign Round 0.")
    parser.add_argument("--gold", type=Path, nargs="+", default=DEFAULT_GOLD_PATHS)
    parser.add_argument("--chunks", type=Path, default=DEFAULT_CHUNKS_PATH)
    parser.add_argument("--metadata", type=Path, default=DEFAULT_METADATA_PATH)
    parser.add_argument("--triage", type=Path, default=DEFAULT_TRIAGE_PATH)
    parser.add_argument("--workflow", type=Path, default=DEFAULT_WORKFLOW_PATH)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--top-k", type=int, default=10)
    parser.add_argument("--environment-label", default="local-unverified")
    parser.add_argument("--production-equivalent", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    args = build_parser().parse_args(argv)
    result = run_round_zero(args)
    print(
        json.dumps(
            {
                "status": result["decision"]["status"],
                "case_count": result["report"]["case_count"],
                "promotion_blocked": result["decision"]["promotion_blocked"],
                "out_dir": str(args.out_dir),
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
