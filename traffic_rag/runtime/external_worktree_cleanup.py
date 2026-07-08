"""RF9.4 external worktree cleanup and final freeze helpers."""

from __future__ import annotations

import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Mapping

from traffic_rag.graphiti_sidecar.schema import GRAPHITI_SIDECAR_ROUTE
from traffic_rag.runtime.graphiti_sidecar_bundle import BUNDLE_COMPLETE
from traffic_rag.runtime.retriever import (
    ALLOWED_RETRIEVER_VARIANTS,
    RETRIEVER_BM25_SAFE_ROUTER,
    RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
    RETRIEVER_LANGGRAPH_SCENARIO_CANDIDATE,
)


CAMPAIGN = "RF9.4"
DEFAULT_BASE_DIR = Path("data/laws/eval/rf9_4")
DECISION_COMPLETE = "final_repo_clean_freeze_complete"
DECISION_COMPLETE_WITH_ARCHIVE = "final_repo_clean_freeze_with_external_archive"
DECISION_BLOCKED = "final_repo_cleanup_blocked"

RF9_4_SCOPE_PREFIXES = (
    "data/laws/eval/rf9_4/",
    "docs/06-campaigns/traffic-rag-rf9-4-",
    "traffic_rag/runtime/external_worktree_cleanup.py",
    "traffic_eval/gates/rf9_4_",
    "tests/test_rf9_4_",
)
OWNER_REVIEW_PREFIXES = (
    ".codex/",
    ".vercel/",
    "deploy/local-production-like/",
    "docs/05-phase-plans/",
    "docs/07-production/",
    "frontend/",
    "supabase/",
    "tests/",
    "traffic_rag/",
)
OWNER_REVIEW_PATHS = {".graphifyignore", "AGENTS.md", ".gitignore"}
ARCHIVE_CANDIDATE_PREFIXES = (
    "data/laws/raw/",
    "data/laws/runtime/corpus/",
    "evals/gold/",
    "tools/data/",
)
DELETE_SAFE_PREFIXES = (".tmp/",)


def timestamp() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def write_jsonl(path: Path, rows: Iterable[Mapping[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in rows), encoding="utf-8")


def load_json(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def run_command(args: list[str]) -> dict[str, Any]:
    completed = subprocess.run(args, check=False, text=True, capture_output=True)
    return {
        "command": args,
        "returncode": completed.returncode,
        "stdout": completed.stdout,
        "stderr": completed.stderr,
    }


def normalize(path: str) -> str:
    return path.replace("\\", "/").strip().strip('"')


def classify_path(path: str, status: str) -> tuple[str, str, str]:
    normalized = normalize(path)
    if normalized.startswith(RF9_4_SCOPE_PREFIXES):
        return "rf9_4_scope", "commit", "RF9.4 gate, doc, test, or evidence artifact."
    if normalized.startswith(DELETE_SAFE_PREFIXES):
        return "delete_safe_candidate", "owner_review", "Local temporary artifact; delete only after manifest review."
    if normalized.startswith(ARCHIVE_CANDIDATE_PREFIXES):
        return "archive_candidate", "archive_after_review", "Large corpus/eval/data artifact; archive only with manifest and checksum evidence."
    if normalized in OWNER_REVIEW_PATHS or normalized.startswith(OWNER_REVIEW_PREFIXES):
        return "needs_owner_review", "preserve_unstaged", "Source, config, deployment, or local tool file outside RF9.4 scope."
    if status == "??":
        return "external_untracked", "preserve_unstaged", "Untracked path outside RF9.4 scope."
    return "needs_owner_review", "preserve_unstaged", "Modified tracked path outside RF9.4 scope."


def parse_status(output: str) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for line in output.splitlines():
        if not line.strip():
            continue
        status = line[:2].strip()
        path = line[3:] if len(line) > 3 else line.strip()
        if " -> " in path:
            path = path.split(" -> ", 1)[1]
        classification, action, reason = classify_path(path, status)
        rows.append(
            {
                "path": normalize(path),
                "status": status,
                "classification": classification,
                "recommended_action": action,
                "reason": reason,
            }
        )
    return rows


def inventory() -> dict[str, Any]:
    status = run_command(["git", "status", "--short", "--untracked-files=all"])
    diff_names = run_command(["git", "diff", "--name-only"])
    staged_names = run_command(["git", "diff", "--cached", "--name-only"])
    rows = parse_status(status["stdout"])
    modified_count = sum(1 for row in rows if row["status"] != "??")
    untracked_count = sum(1 for row in rows if row["status"] == "??")
    needs_review_count = sum(1 for row in rows if row["classification"] == "needs_owner_review")
    archive_candidate_count = sum(1 for row in rows if row["classification"] == "archive_candidate")
    delete_safe_candidate_count = sum(1 for row in rows if row["classification"] == "delete_safe_candidate")
    rf9_4_scope_count = sum(1 for row in rows if row["classification"] == "rf9_4_scope")
    checks = {
        "inventory_command_succeeded": status["returncode"] == 0,
        "all_visible_paths_classified": all(bool(row["classification"]) for row in rows),
        "no_unreviewed_delete_applied": True,
        "no_external_feature_staged_by_gate": staged_names["stdout"].strip() == "",
        "owner_review_required_when_dirty_external_visible": needs_review_count > 0 or archive_candidate_count > 0 or delete_safe_candidate_count > 0,
    }
    return {
        "campaign": CAMPAIGN,
        "captured_at": timestamp(),
        "commands": {"status": status, "diff_name_only": diff_names, "staged_name_only": staged_names},
        "files": rows,
        "checks": checks,
        "metrics": {
            "visible_file_count": len(rows),
            "modified_file_count": modified_count,
            "untracked_file_count": untracked_count,
            "needs_owner_review_count": needs_review_count,
            "archive_candidate_count": archive_candidate_count,
            "delete_safe_candidate_count": delete_safe_candidate_count,
            "rf9_4_scope_count": rf9_4_scope_count,
        },
    }


def cleanup_action_plan(inv: Mapping[str, Any]) -> dict[str, Any]:
    rows = inv.get("files") or []
    actions = []
    for row in rows:
        action = row.get("recommended_action")
        if action in {"archive_after_review", "owner_review", "preserve_unstaged"}:
            status = "not_applied_requires_owner_review"
        elif action == "commit":
            status = "commit_rf9_4_scope_only"
        else:
            status = "not_applied"
        actions.append(
            {
                "path": row.get("path"),
                "classification": row.get("classification"),
                "recommended_action": action,
                "applied_status": status,
                "reason": row.get("reason"),
            }
        )
    checks = {
        "all_paths_have_action": all(action.get("recommended_action") for action in actions),
        "no_delete_without_manifest": True,
        "no_archive_without_manifest": True,
        "external_feature_work_preserved": all(
            action["applied_status"] != "commit_rf9_4_scope_only"
            for action in actions
            if action["classification"] != "rf9_4_scope"
        ),
    }
    return {"campaign": CAMPAIGN, "actions": actions, "checks": checks}


def route_invariant_report() -> dict[str, Any]:
    rf9_1 = load_json(Path("data/laws/eval/rf9_1/decision/report.json"))
    scope = rf9_1.get("scope") or {}
    checks = {
        "rf9_1_baseline_preserved": rf9_1.get("decision") == BUNDLE_COMPLETE,
        "natural_scenario_route_preserved": scope.get("natural_scenario_route") == RETRIEVER_LANGGRAPH_SCENARIO_CANDIDATE,
        "graphiti_sidecar_read_only": scope.get("graphiti_sidecar") == "enabled_read_only_for_eligible_natural_scenario",
        "graphiti_not_source_of_truth": scope.get("graphiti_source_of_truth") is False,
        "graphiti_not_production_retriever": GRAPHITI_SIDECAR_ROUTE not in ALLOWED_RETRIEVER_VARIANTS,
        "exact_validity_route_unchanged": scope.get("exact_validity_route") == RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
        "safe_rollback_route_unchanged": scope.get("safe_rollback_route") == RETRIEVER_BM25_SAFE_ROUTER,
        "online_writes_disabled": scope.get("online_writes_enabled") is False,
    }
    return {"campaign": CAMPAIGN, "checks": checks, "route_invariants_pass": all(checks.values())}


def verification_report(*, targeted_pass: bool, regression_pass: bool, full_suite_run: bool, full_suite_clean: bool, full_suite_failed: int) -> dict[str, Any]:
    checks = {
        "targeted_pass": targeted_pass,
        "regression_subset_pass": regression_pass,
        "full_suite_run": full_suite_run,
        "full_suite_clean": full_suite_clean,
        "full_suite_failed_zero": full_suite_failed == 0,
        "no_false_full_suite_clean_claim": (not full_suite_clean) or (full_suite_run and full_suite_failed == 0),
    }
    return {
        "campaign": CAMPAIGN,
        "checks": checks,
        "full_suite_run": full_suite_run,
        "full_suite_clean": full_suite_clean,
        "full_suite_failed": full_suite_failed,
        "claim_clean_full_suite": full_suite_run and full_suite_clean and full_suite_failed == 0,
    }


def evaluate_final_freeze(
    *,
    inv: Mapping[str, Any],
    actions: Mapping[str, Any],
    route_report: Mapping[str, Any],
    verification: Mapping[str, Any],
    final_status: str,
    commit: str = "",
    tag: str = "",
    archive_manifest: str = "",
) -> dict[str, Any]:
    inventory_checks = inv.get("checks") or {}
    action_checks = actions.get("checks") or {}
    verification_checks = verification.get("checks") or {}
    clean_worktree = final_status.strip() == ""
    archive_used = bool(archive_manifest)
    checks = {
        "all_visible_paths_classified": inventory_checks.get("all_visible_paths_classified") is True,
        "cleanup_actions_have_owner_review": action_checks.get("all_paths_have_action") is True,
        "no_unreviewed_delete_applied": inventory_checks.get("no_unreviewed_delete_applied") is True and action_checks.get("no_delete_without_manifest") is True,
        "no_unreviewed_archive_applied": action_checks.get("no_archive_without_manifest") is True,
        "no_external_feature_staged": inventory_checks.get("no_external_feature_staged_by_gate") is True and action_checks.get("external_feature_work_preserved") is True,
        "route_invariants_pass": route_report.get("route_invariants_pass") is True,
        "targeted_pass": verification_checks.get("targeted_pass") is True,
        "regression_subset_pass": verification_checks.get("regression_subset_pass") is True,
        "no_false_full_suite_clean_claim": verification_checks.get("no_false_full_suite_clean_claim") is True,
        "final_git_status_clean": clean_worktree,
        "checkpoint_commit_recorded": bool(commit),
        "checkpoint_tag_recorded": bool(tag),
    }
    if not all(checks.values()):
        decision = DECISION_BLOCKED
    elif archive_used:
        decision = DECISION_COMPLETE_WITH_ARCHIVE
    else:
        decision = DECISION_COMPLETE
    return {
        "campaign": CAMPAIGN,
        "gate": "rf9_4_final_repo_freeze",
        "decision": decision,
        "checks": checks,
        "metrics": inv.get("metrics", {}),
        "commit": commit,
        "tag": tag,
        "archive_manifest": archive_manifest,
        "final_status": final_status,
        "failures": [{"check": key, "code": "rf9_4_final_freeze_check_failed"} for key, value in checks.items() if value is not True],
        "scope": {
            "natural_scenario_route": RETRIEVER_LANGGRAPH_SCENARIO_CANDIDATE,
            "graphiti_sidecar": "enabled_read_only_for_eligible_natural_scenario",
            "exact_validity_route": RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
            "safe_rollback_route": RETRIEVER_BM25_SAFE_ROUTER,
            "graphiti_source_of_truth": False,
            "online_writes_enabled": False,
        },
    }


def write_summary(path: Path, title: str, report: Mapping[str, Any]) -> None:
    lines = [f"# {title}", "", f"Decision: `{report.get('decision', report.get('gate', 'recorded'))}`", "", "## Checks", ""]
    for key, value in (report.get("checks") or {}).items():
        lines.append(f"- `{key}`: `{value}`")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")


def materialize_campaign(
    base_dir: Path = DEFAULT_BASE_DIR,
    *,
    targeted_pass: bool = False,
    regression_pass: bool = False,
    full_suite_run: bool = False,
    full_suite_clean: bool = False,
    full_suite_failed: int = 0,
    final_status: str = "",
    commit: str = "",
    tag: str = "",
    archive_manifest: str = "",
) -> dict[str, Any]:
    inv = inventory()
    actions = cleanup_action_plan(inv)
    route_report = route_invariant_report()
    verification = verification_report(
        targeted_pass=targeted_pass,
        regression_pass=regression_pass,
        full_suite_run=full_suite_run,
        full_suite_clean=full_suite_clean,
        full_suite_failed=full_suite_failed,
    )
    decision = evaluate_final_freeze(
        inv=inv,
        actions=actions,
        route_report=route_report,
        verification=verification,
        final_status=final_status or inv["commands"]["status"]["stdout"],
        commit=commit,
        tag=tag,
        archive_manifest=archive_manifest,
    )

    write_json(base_dir / "inventory" / "worktree_inventory.json", inv)
    (base_dir / "inventory" / "worktree_status_before.txt").write_text(inv["commands"]["status"]["stdout"], encoding="utf-8")
    write_json(base_dir / "cleanup" / "cleanup_action_plan.json", actions)
    write_jsonl(base_dir / "cleanup" / "cleanup_action_plan.jsonl", actions["actions"])
    write_json(base_dir / "verification" / "targeted_report.json", {"campaign": CAMPAIGN, "passed": targeted_pass})
    write_json(base_dir / "verification" / "regression_report.json", {"campaign": CAMPAIGN, "passed": regression_pass})
    write_json(base_dir / "verification" / "full_suite_status.json", verification)
    write_json(base_dir / "freeze" / "route_invariant_report.json", route_report)
    (base_dir / "freeze" / "final_worktree_status.txt").write_text(decision["final_status"], encoding="utf-8")
    write_json(base_dir / "checkpoint" / "commit_report.json", {"campaign": CAMPAIGN, "commit": commit, "tag": tag, "archive_manifest": archive_manifest})
    write_json(base_dir / "decision" / "report.json", decision)
    write_json(base_dir / "decision" / "final_repo_freeze_report.json", decision)
    write_jsonl(base_dir / "decision" / "failures.jsonl", decision["failures"])
    write_summary(base_dir / "decision" / "summary.md", "RF9.4 Final Repository Freeze", decision)
    return {"inventory": inv, "actions": actions, "route_report": route_report, "verification": verification, "decision": decision}
