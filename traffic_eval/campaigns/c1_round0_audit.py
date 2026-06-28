"""Fail-closed Round 0 audit for the C1 production-control campaign."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import platform
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from traffic_eval.campaigns.r45_campaign import benchmark_controls


DEFAULT_GOLD = [Path("evals/gold/dev.yaml"), Path("evals/gold/validation.yaml")]
DEFAULT_CHUNKS = Path("data/laws/chunks/corpus_v1_chunks.jsonl")
DEFAULT_WORKFLOW = Path("evals/workflow/c1-research-control-recovery.yaml")
DEFAULT_OUT = Path("data/laws/eval/research/c1_production_control_recovery/c1_r0")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def git_output(*args: str) -> str | None:
    try:
        result = subprocess.run(
            ["git", *args],
            check=True,
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
    except (OSError, subprocess.CalledProcessError):
        return None
    return result.stdout.strip()


def audit_runtime_wiring(root: Path) -> dict[str, Any]:
    runtime_dirs = {name: (root / name).is_dir() for name in ("source", "api", "app")}
    pyproject = (root / "pyproject.toml").read_text(encoding="utf-8")
    answer_generation = (root / "research/answer_generation.py").read_text(encoding="utf-8")
    safe_router_runtime_files = []
    for path in root.rglob("*.py"):
        if any(part in {".git", ".cache", "data"} for part in path.parts):
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        if "bm25_safe_router" in text and "research" not in path.parts and "tests" not in path.parts:
            safe_router_runtime_files.append(str(path.relative_to(root)))
    packaging_is_research_only = 'include = ["ingestion*", "chunking*", "research*", "embedding*"]' in pyproject
    answer_uses_baseline = 'BM25_BASELINE = Variant("bm25_baseline")' in answer_generation
    verified = any(runtime_dirs.values()) and bool(safe_router_runtime_files)
    return {
        "verified": verified,
        "runtime_directories": runtime_dirs,
        "packaging_is_ingestion_research_only": packaging_is_research_only,
        "safe_router_non_research_runtime_files": safe_router_runtime_files,
        "answer_generation_uses_bm25_baseline": answer_uses_baseline,
        "blockers": [
            "No production runtime directories (source/api/app) exist in this workspace.",
            "No non-research Python runtime entrypoint references bm25_safe_router.",
            "The deterministic answer generator uses bm25_baseline.",
        ]
        if not verified
        else [],
    }


def router_losses(report: dict[str, Any]) -> list[dict[str, Any]]:
    by_variant: dict[str, dict[tuple[str, str], dict[str, Any]]] = {}
    for row in report["results"]:
        by_variant.setdefault(row["variant"], {})[(row["dataset"], row["id"])] = row
    safe = by_variant["bm25_safe_router"]
    baseline = by_variant["bm25_baseline"]
    losses = []
    for key, reference in baseline.items():
        control = safe[key]
        if reference["all_relevant_at_10"] and not control["all_relevant_at_10"]:
            filters = control.get("filters") or {}
            losses.append(
                {
                    "dataset": key[0],
                    "id": key[1],
                    "category": control.get("category"),
                    "router": filters.get("router"),
                    "doc_id": filters.get("doc_id"),
                    "topic": filters.get("topic"),
                    "fallback": filters.get("fallback"),
                    "baseline_rank": reference.get("rank"),
                    "control_rank": control.get("rank"),
                    "baseline_chunk_recall": reference["relevant_chunk_recall_at_10"],
                    "control_chunk_recall": control["relevant_chunk_recall_at_10"],
                }
            )
    return losses


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    fields = list(rows[0]) if rows else ["dataset", "id"]
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def run_audit(args: argparse.Namespace) -> dict[str, Any]:
    args.out_dir.mkdir(parents=True, exist_ok=True)
    wiring = audit_runtime_wiring(Path.cwd())
    report = benchmark_controls(chunks_path=args.chunks, gold_paths=args.gold, top_k=10)
    losses = router_losses(report)
    status = "c1_stopped_at_r0_runtime_wiring_blocked"
    decision = {
        "campaign": "c1_production_control_recovery",
        "status": status,
        "terminal_decision": "benchmark_invalid",
        "improvement_rounds_run": 0,
        "candidate_variants_evaluated": 0,
        "c2_unlocked": False,
        "reason": "The research benchmark is valid, but the production wiring benchmark is invalid because no target runtime exists in this workspace.",
        "runtime_wiring_verified": wiring["verified"],
        "quality_benchmark_valid": True,
        "fresh_holdout_run": False,
        "answer_eval_run": False,
    }
    inputs = [*args.gold, args.chunks, args.workflow, Path("pyproject.toml"), Path("research/answer_generation.py")]
    manifest = {
        "campaign": "c1_production_control_recovery",
        "round": "C1-R0",
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "command": [sys.executable, "-m", "research.c1_round0_audit", *sys.argv[1:]],
        "inputs": [
            {"path": str(path), "bytes": path.stat().st_size, "sha256": sha256_file(path)}
            for path in inputs
        ],
        "git": {
            "commit": git_output("rev-parse", "HEAD"),
            "branch": git_output("branch", "--show-current"),
            "dirty": bool(git_output("status", "--porcelain")),
        },
        "environment": {
            "label": args.environment_label,
            "production_equivalent_verified": False,
            "python": sys.version,
            "platform": platform.platform(),
            "machine": platform.machine(),
            "processor": platform.processor(),
        },
        "budget": {"used_variants": 0, "max_variants": 6},
    }
    confusion = {
        "baseline_pass_safe_router_fail": len(losses),
        "by_router": _counts(losses, "router"),
        "by_topic": _counts(losses, "topic"),
        "by_doc_id": _counts(losses, "doc_id"),
    }
    _write_json(args.out_dir / "run_manifest.json", manifest)
    _write_json(args.out_dir / "runtime_wiring_audit.json", wiring)
    _write_json(args.out_dir / "baseline_report.json", report)
    _write_json(args.out_dir / "router_confusion.json", confusion)
    _write_json(args.out_dir / "ci_gate.json", {"passed": False, "blocker": "runtime_wiring"})
    _write_json(args.out_dir / "decision.json", decision)
    write_csv(args.out_dir / "router_loss_cases.csv", losses)
    (args.out_dir / "experiment_registry.jsonl").write_text(
        json.dumps(
            {
                "run_id": "C1-R0",
                "hypothesis": "Verify production runtime wiring before router optimization.",
                "variants": [],
                "outcome": status,
            },
            ensure_ascii=False,
            sort_keys=True,
        )
        + "\n",
        encoding="utf-8",
    )
    (args.out_dir / "hypothesis.md").write_text(
        "# C1-R0 Hypothesis\n\n"
        "The workspace contains a production entrypoint that owns and executes "
        "`bm25_safe_router`.\n",
        encoding="utf-8",
    )
    summary = (
        "# C1-R0 Summary\n\n"
        f"- Runtime wiring verified: `{wiring['verified']}`\n"
        f"- Baseline-pass/control-fail cases: `{len(losses)}`\n"
        "- Variants evaluated: `0/6`\n"
        f"- Terminal decision: `{decision['terminal_decision']}`\n"
        "- C2 unlocked: `False`\n\n"
        "C1 stopped fail-closed before R1 because this workspace has no "
        "verifiable production runtime for `bm25_safe_router`.\n"
    )
    (args.out_dir / "summary.md").write_text(summary, encoding="utf-8")
    (args.out_dir / "campaign.log").write_text(
        f"{manifest['created_at_utc']} round=C1-R0 wiring_verified={wiring['verified']}\n"
        f"{manifest['created_at_utc']} baseline_pass_control_fail={len(losses)}\n"
        f"{manifest['created_at_utc']} status={status} variants=0 c2_unlocked=false\n",
        encoding="utf-8",
    )
    return {"decision": decision, "wiring": wiring, "losses": losses, "report": report}


def _counts(rows: list[dict[str, Any]], field: str) -> dict[str, int]:
    counts: dict[str, int] = {}
    for row in rows:
        value = str(row.get(field) or "none")
        counts[value] = counts.get(value, 0) + 1
    return dict(sorted(counts.items()))


def _write_json(path: Path, value: Any) -> None:
    path.write_text(
        json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True),
        encoding="utf-8",
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run the fail-closed C1 Round 0 audit.")
    parser.add_argument("--gold", type=Path, nargs="+", default=DEFAULT_GOLD)
    parser.add_argument("--chunks", type=Path, default=DEFAULT_CHUNKS)
    parser.add_argument("--workflow", type=Path, default=DEFAULT_WORKFLOW)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--environment-label", default="local-unverified")
    args = parser.parse_args(argv)
    result = run_audit(args)
    print(
        json.dumps(
            {
                "status": result["decision"]["status"],
                "runtime_wiring_verified": result["wiring"]["verified"],
                "router_loss_cases": len(result["losses"]),
                "out_dir": str(args.out_dir),
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
