"""RF10 official clean-worktree readiness gate."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

from traffic_rag.eval_ablation.schemas import CAMPAIGN, DEFAULT_CLEAN_CHECKPOINT, RETRIEVAL_ONLY_MODE


DEFAULT_WORKTREE_PATH = Path("../GP-rf10-official")
DEFAULT_OUT_DIR = Path("data/laws/eval/rf10/official_worktree")
DECISION_READY = "rf10_official_worktree_ready"
DECISION_CREATED = "rf10_official_worktree_created"
DECISION_BLOCKED = "rf10_official_worktree_blocked"


def _run_git(args: list[str], *, cwd: Path | None = None) -> dict[str, Any]:
    result = subprocess.run(
        ["git", *args],
        cwd=cwd,
        check=False,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    return {
        "args": ["git", *args],
        "returncode": result.returncode,
        "stdout": (result.stdout or "").strip(),
        "stderr": (result.stderr or "").strip(),
    }


def _resolve(path: Path) -> Path:
    return path.expanduser().resolve()


def _checkpoint_commit(checkpoint: str) -> str | None:
    result = _run_git(["rev-parse", "--verify", f"{checkpoint}^{{commit}}"])
    return result["stdout"] if result["returncode"] == 0 and result["stdout"] else None


def inspect_worktree(path: Path, checkpoint: str) -> dict[str, Any]:
    resolved = _resolve(path)
    expected_commit = _checkpoint_commit(checkpoint)
    exists = resolved.exists()
    is_git_worktree = (resolved / ".git").exists()
    head = None
    status = ""
    inside_worktree = False
    if exists and is_git_worktree:
        rev_parse = _run_git(["rev-parse", "--is-inside-work-tree"], cwd=resolved)
        inside_worktree = rev_parse["returncode"] == 0 and rev_parse["stdout"] == "true"
        head_result = _run_git(["rev-parse", "HEAD"], cwd=resolved)
        head = head_result["stdout"] if head_result["returncode"] == 0 else None
        status_result = _run_git(["status", "--short"], cwd=resolved)
        status = status_result["stdout"] if status_result["returncode"] == 0 else ""
    return {
        "path": str(resolved),
        "exists": exists,
        "is_git_worktree": is_git_worktree,
        "inside_worktree": inside_worktree,
        "checkpoint": checkpoint,
        "checkpoint_commit": expected_commit,
        "head": head,
        "head_matches_checkpoint": bool(expected_commit and head == expected_commit),
        "status_short": status.splitlines() if status else [],
        "clean": not bool(status),
    }


def create_worktree(path: Path, checkpoint: str) -> dict[str, Any]:
    resolved = _resolve(path)
    resolved.parent.mkdir(parents=True, exist_ok=True)
    return _run_git(["worktree", "add", "--detach", str(resolved), checkpoint])


def build_report(args: argparse.Namespace) -> dict[str, Any]:
    before = inspect_worktree(args.worktree_path, args.clean_checkpoint)
    create_result = None
    after = before
    missing: list[dict[str, Any]] = []
    if not before["checkpoint_commit"]:
        missing.append(
            {
                "requirement": "clean_checkpoint_tag",
                "status": "missing",
                "question_for_user": "Provide an existing RF9.3/RF9.4 clean checkpoint/tag.",
            }
        )
    elif before["exists"] and not before["is_git_worktree"]:
        missing.append(
            {
                "requirement": "official_worktree_path_available",
                "status": "blocked",
                "path": before["path"],
                "question_for_user": "Choose an empty path or existing git worktree for the official RF10 benchmark.",
            }
        )
    elif not before["exists"] and args.create:
        create_result = create_worktree(args.worktree_path, args.clean_checkpoint)
        after = inspect_worktree(args.worktree_path, args.clean_checkpoint)
    elif not before["exists"]:
        missing.append(
            {
                "requirement": "official_clean_worktree",
                "status": "missing",
                "path": before["path"],
                "question_for_user": "Create a clean RF10 official worktree before running the official benchmark.",
            }
        )

    if after["exists"] and after["is_git_worktree"]:
        if not after["head_matches_checkpoint"]:
            missing.append(
                {
                    "requirement": "official_worktree_at_checkpoint",
                    "status": "unresolved",
                    "expected": after["checkpoint_commit"],
                    "actual": after["head"],
                    "question_for_user": "Reset or recreate the official worktree from the selected clean checkpoint.",
                }
            )
        if not after["clean"]:
            missing.append(
                {
                    "requirement": "official_worktree_clean",
                    "status": "unresolved",
                    "details": after["status_short"],
                    "question_for_user": "Clean or recreate the official worktree before the official RF10 benchmark.",
                }
            )

    if missing:
        decision = DECISION_BLOCKED
    elif create_result is not None:
        decision = DECISION_CREATED
    else:
        decision = DECISION_READY
    return {
        "campaign": CAMPAIGN,
        "gate": "rf10_official_worktree_gate",
        "decision": decision,
        "mode": RETRIEVAL_ONLY_MODE,
        "before": before,
        "after": after,
        "create_requested": bool(args.create),
        "create_result": create_result,
        "missing": missing,
        "official_benchmark_ready": decision in {DECISION_READY, DECISION_CREATED},
    }


def write_artifacts(out_dir: Path, report: dict[str, Any]) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "official_worktree_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    (out_dir / "missing_requirements.json").write_text(
        json.dumps(
            {
                "campaign": CAMPAIGN,
                "gate": "rf10_official_worktree_gate",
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
        "# RF10 Official Worktree Report",
        "",
        f"Decision: `{report['decision']}`",
        f"Mode: `{report['mode']}`",
        f"Path: `{report['after']['path']}`",
        f"Checkpoint: `{report['after']['checkpoint']}`",
        f"Checkpoint commit: `{report['after']['checkpoint_commit']}`",
        f"Head: `{report['after']['head']}`",
        f"Clean: `{report['after']['clean']}`",
        "",
        "## Missing Requirements",
        "",
    ]
    if report["missing"]:
        for row in report["missing"]:
            lines.append(f"- `{row['requirement']}`: `{row['status']}`")
    else:
        lines.append("- None.")
    (out_dir / "official_worktree_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--worktree-path", type=Path, default=DEFAULT_WORKTREE_PATH)
    parser.add_argument("--clean-checkpoint", default=DEFAULT_CLEAN_CHECKPOINT)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--create", action="store_true")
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
                "path": report["after"]["path"],
            },
            ensure_ascii=False,
            sort_keys=True,
        )
    )
    return 1 if args.ci and report["decision"] == DECISION_BLOCKED else 0


if __name__ == "__main__":
    raise SystemExit(main())
