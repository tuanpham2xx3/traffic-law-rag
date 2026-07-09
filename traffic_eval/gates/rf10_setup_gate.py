"""RF10 setup inventory gate."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path
from typing import Any, Iterable

from traffic_rag.eval_ablation.schemas import (
    CAMPAIGN,
    DEFAULT_BM25_INDEX,
    DEFAULT_CLEAN_CHECKPOINT,
    DEFAULT_CORPUS_CHUNKS,
    DEFAULT_CORPUS_MANIFEST,
    DEFAULT_EVAL_SOURCES,
    DEFAULT_GRAPHITI_EVIDENCE,
    DEFAULT_LOCATION_METADATA,
    DEFAULT_LOOKUP,
    DEFAULT_VALIDITY_METADATA,
    MODEL_LOCK,
    RETRIEVAL_ONLY_MODE,
    sha256_file,
)
from traffic_rag.runtime.gemini import config_from_env


DEFAULT_OUT_DIR = Path("data/laws/eval/rf10/setup")
DECISION_PASS = "rf10_setup_pass"
DECISION_BLOCKED = "rf10_setup_blocked"


def _git(*args: str) -> str:
    try:
        result = subprocess.run(
            ["git", *args],
            check=False,
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
    except OSError:
        return ""
    return (result.stdout or "").strip()


def _git_verify(ref: str) -> str | None:
    value = _git("rev-parse", "--verify", f"{ref}^{{commit}}")
    return value or None


def artifact(path: Path) -> dict[str, Any]:
    return {
        "path": str(path),
        "exists": path.is_file(),
        "sha256": sha256_file(path),
        "bytes": path.stat().st_size if path.is_file() else 0,
    }


def missing_item(requirement: str, why_needed: str, question_for_user: str) -> dict[str, str]:
    return {
        "requirement": requirement,
        "why_needed": why_needed,
        "question_for_user": question_for_user,
    }


def _existing_paths(paths: Iterable[Path]) -> list[Path]:
    return [path for path in paths if path.is_file()]


def build_inventory(args: argparse.Namespace) -> dict[str, Any]:
    status = _git("status", "--short")
    clean_checkpoint_commit = _git_verify(args.clean_checkpoint)
    eval_sources = [Path(path) for path in args.eval_source]
    graphiti_paths = [Path(path) for path in args.graphiti_evidence]
    corpus_artifacts = {
        "chunks": artifact(args.corpus_chunks),
        "bm25_index": artifact(args.bm25_index),
        "lookup": artifact(args.lookup),
        "manifest": artifact(args.corpus_manifest),
    }
    metadata_artifacts = {
        "validity": artifact(args.validity_metadata),
        "location": artifact(args.location_metadata),
    }
    graphiti_artifacts = [artifact(path) for path in graphiti_paths]
    eval_artifacts = [artifact(path) for path in eval_sources]

    gemini_error = None
    try:
        gemini_config = config_from_env({}, env_path=args.gemini_env)
        gemini = {
            "env_path": str(args.gemini_env),
            "env_path_exists": args.gemini_env.is_file(),
            "provider": gemini_config.provider,
            "model_id": gemini_config.model_id,
            "model_lock": MODEL_LOCK,
            "model_lock_pass": gemini_config.model_id == MODEL_LOCK,
            "api_key_count": len(gemini_config.api_keys),
            "project_count": len(gemini_config.project_ids),
            "usage_tracking_enabled": gemini_config.usage_tracking_enabled,
            "usage_database_path": str(gemini_config.usage_database_path),
            "usage_rpm_limit": gemini_config.usage_rpm_limit,
            "usage_daily_limit": gemini_config.usage_daily_limit,
            "usage_tpm_limit": gemini_config.usage_tpm_limit,
        }
    except Exception as exc:  # pragma: no cover - reported in artifacts
        gemini_error = f"{type(exc).__name__}: {exc}"
        gemini = {
            "env_path": str(args.gemini_env),
            "env_path_exists": args.gemini_env.is_file(),
            "model_lock": MODEL_LOCK,
            "model_lock_pass": False,
            "error": gemini_error,
        }

    missing = []
    if not clean_checkpoint_commit:
        missing.append(
            missing_item(
                "clean_checkpoint_tag",
                "Official RF10 benchmark must run from a clean RF9.3/RF9.4 checkpoint or separate worktree.",
                "Which clean checkpoint/tag should RF10 use?",
            )
        )
    for name, row in corpus_artifacts.items():
        if not row["exists"]:
            missing.append(
                missing_item(
                    f"corpus_{name}_path",
                    "RF10 needs a single frozen corpus/index source for all variants.",
                    "Which corpus path should RF10 use?",
                )
            )
    if not metadata_artifacts["validity"]["exists"]:
        missing.append(
            missing_item(
                "validity_metadata_path",
                "RF10 must preserve exact/validity behavior and score validity cases.",
                "Which validity metadata path should RF10 use?",
            )
        )
    if not metadata_artifacts["location"]["exists"]:
        missing.append(
            missing_item(
                "location_metadata_path",
                "RF10 must preserve legal location and citation behavior.",
                "Which legal/location metadata path should RF10 use?",
            )
        )
    if not _existing_paths(eval_sources):
        missing.append(
            missing_item(
                "eval_set_gold_source",
                "RF10 needs frozen gold cases to compare variants fairly.",
                "Which eval set/gold source should RF10 use?",
            )
        )
    if not _existing_paths(graphiti_paths):
        missing.append(
            missing_item(
                "graphiti_frozen_evidence_path",
                "Variant D must use frozen RF9/RF9.1 Graphiti evidence and must not rebuild inside RF10.",
                "Which frozen Graphiti graph/evidence path should RF10 use?",
            )
        )
    if not args.retrieval_only_approved:
        missing.append(
            missing_item(
                "retrieval_only_mode_approval",
                "The first RF10 run must be retrieval-only before any answer-generation benchmark.",
                "Is retrieval-only mode approved?",
            )
        )
    if gemini.get("model_lock_pass") is not True:
        missing.append(
            missing_item(
                "gemini_3_1_flash_lite_setup",
                "Any RF10 model-backed step must use only gemini-3.1-flash-lite.",
                "Should RF10 use the existing Gemini env, or should setup stop until it is corrected?",
            )
        )

    official_blockers = []
    if status:
        official_blockers.append("current_worktree_dirty_non_authoritative")
    if clean_checkpoint_commit:
        official_blockers.append("create_or_use_separate_clean_worktree_before_official_benchmark")

    checks = {
        "repo_state_recorded": True,
        "clean_checkpoint_resolved": clean_checkpoint_commit is not None,
        "current_worktree_authoritative": not bool(status),
        "current_worktree_smoke_only": bool(status),
        "corpus_path_resolved": all(row["exists"] for row in corpus_artifacts.values()),
        "validity_metadata_resolved": metadata_artifacts["validity"]["exists"],
        "location_metadata_resolved": metadata_artifacts["location"]["exists"],
        "eval_set_source_resolved": bool(_existing_paths(eval_sources)),
        "graphiti_frozen_evidence_resolved": bool(_existing_paths(graphiti_paths)),
        "retrieval_only_mode_approved": bool(args.retrieval_only_approved),
        "gemini_model_lock_pass": gemini.get("model_lock_pass") is True,
        "agent_setup_resolved_or_disabled": True,
        "no_unresolved_required_inputs_for_phase_0_1": not missing,
    }
    decision = DECISION_PASS if checks["no_unresolved_required_inputs_for_phase_0_1"] else DECISION_BLOCKED
    return {
        "campaign": CAMPAIGN,
        "gate": "rf10_setup_gate",
        "decision": decision,
        "mode": RETRIEVAL_ONLY_MODE,
        "authoritative_scope": "non_authoritative_setup_smoke_only" if status else "authoritative_clean_worktree",
        "git": {
            "status_short": status.splitlines() if status else [],
            "log_oneline_5": _git("log", "--oneline", "-5").splitlines(),
            "rf9_tags": _git("tag", "--list", "rf9*").splitlines(),
            "clean_checkpoint": args.clean_checkpoint,
            "clean_checkpoint_commit": clean_checkpoint_commit,
        },
        "corpus": corpus_artifacts,
        "metadata": metadata_artifacts,
        "eval_sources": eval_artifacts,
        "graphiti_frozen_evidence": graphiti_artifacts,
        "gemini": gemini,
        "agent_assisted_eval": {
            "allowed_roles": ["critique", "triage", "adversarial_case_generation"],
            "disabled_for_phase_0_1": True,
            "final_answer_generation_allowed": False,
            "sole_judge_allowed": False,
        },
        "official_benchmark_blockers": official_blockers,
        "missing": missing,
        "checks": checks,
    }


def write_artifacts(out_dir: Path, report: dict[str, Any]) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "setup_inventory.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    (out_dir / "missing_requirements.json").write_text(
        json.dumps(
            {
                "campaign": CAMPAIGN,
                "gate": "rf10_setup_gate",
                "decision": report["decision"],
                "missing": report["missing"],
                "official_benchmark_blockers": report["official_benchmark_blockers"],
            },
            ensure_ascii=False,
            indent=2,
            sort_keys=True,
        )
        + "\n",
        encoding="utf-8",
    )
    lines = [
        "# RF10 Setup Summary",
        "",
        f"Decision: `{report['decision']}`",
        f"Mode: `{report['mode']}`",
        f"Authoritative scope: `{report['authoritative_scope']}`",
        f"Clean checkpoint: `{report['git']['clean_checkpoint']}`",
        f"Clean checkpoint commit: `{report['git']['clean_checkpoint_commit']}`",
        "",
        "## Checks",
        "",
    ]
    for key, value in report["checks"].items():
        lines.append(f"- `{key}`: `{value}`")
    lines.extend(["", "## Missing Requirements", ""])
    if report["missing"]:
        for row in report["missing"]:
            lines.append(f"- `{row['requirement']}`: {row['question_for_user']}")
    else:
        lines.append("- None for Phase 0-1.")
    lines.extend(["", "## Official Benchmark Blockers", ""])
    if report["official_benchmark_blockers"]:
        for blocker in report["official_benchmark_blockers"]:
            lines.append(f"- `{blocker}`")
    else:
        lines.append("- None.")
    (out_dir / "setup_summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--clean-checkpoint", default=DEFAULT_CLEAN_CHECKPOINT)
    parser.add_argument("--corpus-chunks", type=Path, default=DEFAULT_CORPUS_CHUNKS)
    parser.add_argument("--bm25-index", type=Path, default=DEFAULT_BM25_INDEX)
    parser.add_argument("--lookup", type=Path, default=DEFAULT_LOOKUP)
    parser.add_argument("--corpus-manifest", type=Path, default=DEFAULT_CORPUS_MANIFEST)
    parser.add_argument("--validity-metadata", type=Path, default=DEFAULT_VALIDITY_METADATA)
    parser.add_argument("--location-metadata", type=Path, default=DEFAULT_LOCATION_METADATA)
    parser.add_argument("--eval-source", type=Path, action="append")
    parser.add_argument("--graphiti-evidence", type=Path, action="append")
    parser.add_argument("--gemini-env", type=Path, default=Path("config/gemini.keys.env"))
    parser.add_argument("--retrieval-only-approved", action="store_true", default=True)
    parser.add_argument("--ci", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    args = build_parser().parse_args(argv)
    if args.eval_source is None:
        args.eval_source = list(DEFAULT_EVAL_SOURCES)
    if args.graphiti_evidence is None:
        args.graphiti_evidence = list(DEFAULT_GRAPHITI_EVIDENCE)
    report = build_inventory(args)
    write_artifacts(args.out_dir, report)
    print(json.dumps({"decision": report["decision"], "out_dir": str(args.out_dir)}, ensure_ascii=False, sort_keys=True))
    return 1 if args.ci and report["decision"] == DECISION_BLOCKED else 0


if __name__ == "__main__":
    raise SystemExit(main())
