"""RF10 aggregate official benchmark readiness gate."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from traffic_rag.eval_ablation.schemas import CAMPAIGN, RETRIEVAL_ONLY_MODE


DEFAULT_SETUP_REPORT = Path("data/laws/eval/rf10/setup/setup_inventory.json")
DEFAULT_EVAL_REPORT = Path("data/laws/eval/rf10/eval_set/eval_set_summary.json")
DEFAULT_WORKTREE_REPORT = Path("data/laws/eval/rf10/official_worktree/official_worktree_report.json")
DEFAULT_OUT_DIR = Path("data/laws/eval/rf10/readiness")
DECISION_READY = "rf10_official_benchmark_ready"
DECISION_BLOCKED = "rf10_official_benchmark_blocked"


def _load_json(path: Path) -> tuple[dict[str, Any] | None, str | None]:
    if not path.is_file():
        return None, "missing"
    try:
        return json.loads(path.read_text(encoding="utf-8")), None
    except json.JSONDecodeError as exc:
        return None, f"JSONDecodeError: {exc}"


def _missing(requirement: str, status: str, details: Any = None) -> dict[str, Any]:
    row = {"requirement": requirement, "status": status}
    if details is not None:
        row["details"] = details
    return row


def build_report(args: argparse.Namespace) -> dict[str, Any]:
    setup, setup_error = _load_json(args.setup_report)
    eval_report, eval_error = _load_json(args.eval_report)
    worktree, worktree_error = _load_json(args.worktree_report)
    missing: list[dict[str, Any]] = []

    if setup_error:
        missing.append(_missing("rf10_setup_report", setup_error, str(args.setup_report)))
    elif setup and setup.get("decision") != "rf10_setup_pass":
        missing.append(_missing("rf10_setup_gate_pass", "unresolved", setup.get("missing")))

    if eval_error:
        missing.append(_missing("rf10_eval_set_report", eval_error, str(args.eval_report)))
    elif eval_report and eval_report.get("decision") != "rf10_eval_set_final_ready":
        missing.append(_missing("rf10_eval_set_final_ready", "unresolved", eval_report.get("summary")))

    if worktree_error:
        missing.append(_missing("rf10_official_worktree_report", worktree_error, str(args.worktree_report)))
    elif worktree and worktree.get("official_benchmark_ready") is not True:
        missing.append(_missing("rf10_official_clean_worktree_ready", "unresolved", worktree.get("missing")))

    decision = DECISION_BLOCKED if missing else DECISION_READY
    setup_blockers = setup.get("official_benchmark_blockers", []) if setup else []
    return {
        "campaign": CAMPAIGN,
        "gate": "rf10_benchmark_readiness_gate",
        "decision": decision,
        "mode": RETRIEVAL_ONLY_MODE,
        "reports": {
            "setup": str(args.setup_report),
            "eval_set": str(args.eval_report),
            "official_worktree": str(args.worktree_report),
        },
        "setup_decision": setup.get("decision") if setup else None,
        "eval_set_decision": eval_report.get("decision") if eval_report else None,
        "worktree_decision": worktree.get("decision") if worktree else None,
        "setup_current_worktree_blockers_superseded_by_official_worktree": setup_blockers,
        "official_worktree_path": worktree.get("after", {}).get("path") if worktree else None,
        "official_checkpoint_commit": worktree.get("after", {}).get("checkpoint_commit") if worktree else None,
        "eval_case_count": eval_report.get("summary", {}).get("case_count") if eval_report else None,
        "eval_query_group_counts": eval_report.get("summary", {}).get("query_group_counts") if eval_report else {},
        "missing": missing,
        "official_benchmark_ready": decision == DECISION_READY,
    }


def write_artifacts(out_dir: Path, report: dict[str, Any]) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "benchmark_readiness.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    (out_dir / "missing_requirements.json").write_text(
        json.dumps(
            {
                "campaign": CAMPAIGN,
                "gate": "rf10_benchmark_readiness_gate",
                "decision": report["decision"],
                "missing": report["missing"],
            },
            ensure_ascii=False,
            indent=2,
            sort_keys=True,
        )
        + "\n",
        encoding="utf-8",
    )
    lines = [
        "# RF10 Benchmark Readiness",
        "",
        f"Decision: `{report['decision']}`",
        f"Mode: `{report['mode']}`",
        f"Official benchmark ready: `{report['official_benchmark_ready']}`",
        f"Official worktree: `{report['official_worktree_path']}`",
        f"Checkpoint commit: `{report['official_checkpoint_commit']}`",
        f"Eval case count: `{report['eval_case_count']}`",
        "",
        "## Missing Requirements",
        "",
    ]
    if report["missing"]:
        for row in report["missing"]:
            lines.append(f"- `{row['requirement']}`: `{row['status']}`")
    else:
        lines.append("- None.")
    (out_dir / "benchmark_readiness.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--setup-report", type=Path, default=DEFAULT_SETUP_REPORT)
    parser.add_argument("--eval-report", type=Path, default=DEFAULT_EVAL_REPORT)
    parser.add_argument("--worktree-report", type=Path, default=DEFAULT_WORKTREE_REPORT)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--ci", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    args = build_parser().parse_args(argv)
    report = build_report(args)
    write_artifacts(args.out_dir, report)
    print(
        json.dumps(
            {
                "decision": report["decision"],
                "official_benchmark_ready": report["official_benchmark_ready"],
                "out_dir": str(args.out_dir),
            },
            ensure_ascii=False,
            sort_keys=True,
        )
    )
    return 1 if args.ci and report["decision"] == DECISION_BLOCKED else 0


if __name__ == "__main__":
    raise SystemExit(main())
