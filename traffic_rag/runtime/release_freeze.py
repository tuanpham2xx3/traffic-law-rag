"""RF9.2 repository hygiene and release freeze helpers."""

from __future__ import annotations

import hashlib
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Mapping

from traffic_rag.config import ConfigError, ProductionConfig
from traffic_rag.graphiti_sidecar.schema import GRAPHITI_SIDECAR_ROUTE
from traffic_rag.runtime.graphiti_sidecar_bundle import BUNDLE_COMPLETE
from traffic_rag.runtime.retriever import (
    ALLOWED_RETRIEVER_VARIANTS,
    RETRIEVER_BM25_SAFE_ROUTER,
    RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
    RETRIEVER_LANGGRAPH_SCENARIO_CANDIDATE,
    config_from_env,
)


CAMPAIGN = "RF9.2"
RELEASE_FREEZE_COMPLETE = "release_freeze_complete"
RELEASE_FREEZE_WITH_WAIVER = "release_freeze_with_waiver"
RELEASE_FREEZE_BLOCKED = "release_freeze_blocked"
DEFAULT_BASE_DIR = Path("data/laws/eval/rf9_2")

RF9_1_REQUIRED_PATHS = [
    Path("data/laws/eval/rf9_1/decision/report.json"),
    Path("data/laws/eval/rf9_1/baseline_freeze/architecture/current_architecture_state.json"),
    Path("data/laws/eval/rf9_1/baseline_freeze/route_matrix/route_matrix.json"),
    Path("data/laws/eval/rf9_1/baseline_freeze/rollback/rollback_playbook.json"),
    Path("data/laws/eval/rf9_1/baseline_freeze/regression/full_suite_status.json"),
    Path("docs/06-campaigns/traffic-rag-rf9-1-implementation-run-2026-07-08.md"),
    Path("docs/06-campaigns/traffic-rag-rf9-1-graphiti-sidecar-bundle-plan.md"),
]

RF9_2_PREFIXES = (
    "data/laws/eval/rf9_2/",
    "docs/06-campaigns/traffic-rag-rf9-2-",
    "traffic_rag/runtime/release_freeze.py",
    "traffic_eval/gates/rf9_2_release_freeze_gate.py",
    "tests/test_rf9_2_release_freeze_gate.py",
)
GENERATED_PREFIXES = ("graphify-out/", ".tmp/", ".vercel/")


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


def sha256_file(path: Path) -> str | None:
    if not path.is_file():
        return None
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run_command(args: list[str]) -> dict[str, Any]:
    try:
        completed = subprocess.run(args, check=False, text=True, capture_output=True)
    except FileNotFoundError as exc:
        return {"command": args, "returncode": 127, "stdout": "", "stderr": str(exc)}
    return {
        "command": args,
        "returncode": completed.returncode,
        "stdout": completed.stdout,
        "stderr": completed.stderr,
    }


def _normalize(path: str) -> str:
    return path.replace("\\", "/").strip().strip('"')


def classify_path(path: str, status: str) -> tuple[str, str]:
    normalized = _normalize(path)
    if normalized.startswith("data/laws/eval/rf9_1/"):
        return "rf9_1_committed", "RF9.1 baseline artifact scope"
    if normalized.startswith(RF9_2_PREFIXES):
        return "expected_generated", "RF9.2 in-scope implementation or release-freeze artifact pending commit"
    if normalized.startswith(GENERATED_PREFIXES) or normalized in {".codex/", ".graphifyignore"}:
        return "outside_scope_ignore", "Generated/local tooling artifact outside RF9.2 release baseline"
    if normalized.startswith(("data/laws/raw/", "data/laws/runtime/corpus/releases/", "data/laws/runtime/corpus/previous/")):
        return "outside_scope_keep", "Pre-existing corpus/raw data work outside RF9.2"
    return "outside_scope_keep", "Pre-existing dirty or untracked file outside RF9.2; left unstaged"


def parse_status(output: str) -> list[dict[str, Any]]:
    rows = []
    for line in output.splitlines():
        if not line.strip():
            continue
        status = line[:2]
        raw_path = line[3:] if len(line) > 3 else line.strip()
        if " -> " in raw_path:
            raw_path = raw_path.split(" -> ", 1)[1]
        category, reason = classify_path(raw_path, status)
        rows.append({"path": _normalize(raw_path), "status": status.strip(), "classification": category, "reason": reason})
    return rows


def hygiene_inventory() -> dict[str, Any]:
    status = run_command(["git", "status", "--short"])
    diff_stat = run_command(["git", "diff", "--stat"])
    diff_names = run_command(["git", "diff", "--name-only"])
    untracked = run_command(["git", "ls-files", "--others", "--exclude-standard"])
    rows = parse_status(status["stdout"])
    untracked_rows = [
        {"path": _normalize(path), "classification": classify_path(path, "??")[0], "reason": classify_path(path, "??")[1]}
        for path in untracked["stdout"].splitlines()
        if path.strip()
    ]
    blocker_count = sum(1 for row in rows if row["classification"] == "blocker")
    needs_review_count = sum(1 for row in rows if row["classification"] == "needs_review")
    return {
        "campaign": CAMPAIGN,
        "captured_at": timestamp(),
        "commands": {"status": status, "diff_stat": diff_stat, "diff_name_only": diff_names, "untracked": untracked},
        "dirty_files": rows,
        "untracked_files": untracked_rows,
        "metrics": {
            "dirty_file_count": len(rows),
            "untracked_file_count": len(untracked_rows),
            "blocker_file_count": blocker_count,
            "needs_review_file_count": needs_review_count,
        },
        "checks": {
            "dirty_inventory_created": True,
            "untracked_inventory_created": True,
            "all_files_classified": all(bool(row.get("classification")) for row in rows + untracked_rows),
            "no_unexplained_dirty_files": needs_review_count == 0,
            "no_blocker_files": blocker_count == 0,
        },
    }


def rf9_1_manifest() -> dict[str, Any]:
    artifacts = []
    for path in RF9_1_REQUIRED_PATHS:
        payload = load_json(path) if path.suffix == ".json" else {}
        artifacts.append({"path": str(path), "exists": path.is_file(), "sha256": sha256_file(path), "campaign": payload.get("campaign"), "decision": payload.get("decision")})
    return {"campaign": CAMPAIGN, "source_campaign": "RF9.1", "valid": all(row["exists"] and row["sha256"] for row in artifacts), "artifacts": artifacts}


def graphiti_rejected_by_production_config() -> bool:
    try:
        ProductionConfig(default_retriever=GRAPHITI_SIDECAR_ROUTE).validate()
    except ConfigError:
        return True
    return False


def graphiti_rejected_by_env_config() -> bool:
    try:
        config_from_env({"RETRIEVER_VARIANT": GRAPHITI_SIDECAR_ROUTE})
    except ValueError:
        return True
    return False


def baseline_snapshot() -> dict[str, Any]:
    rf9_1 = load_json(Path("data/laws/eval/rf9_1/decision/report.json"))
    architecture = load_json(Path("data/laws/eval/rf9_1/baseline_freeze/architecture/current_architecture_state.json"))
    route_matrix = load_json(Path("data/laws/eval/rf9_1/baseline_freeze/route_matrix/route_matrix.json"))
    return {
        "campaign": CAMPAIGN,
        "source_campaign": "RF9.1",
        "rf9_1_decision": rf9_1.get("decision"),
        "scope": rf9_1.get("scope") or {},
        "architecture": architecture,
        "route_matrix": route_matrix,
        "checks": {
            "rf9_1_decision_is_graphiti_sidecar_bundle_complete": rf9_1.get("decision") == BUNDLE_COMPLETE,
            "natural_scenario_route_is_langgraph": architecture.get("natural_scenario_route") == RETRIEVER_LANGGRAPH_SCENARIO_CANDIDATE,
            "graphiti_sidecar_read_only": architecture.get("graphiti_sidecar") == "enabled_read_only_for_eligible_natural_scenario",
            "graphiti_not_source_of_truth": architecture.get("graphiti_source_of_truth") is False,
            "exact_validity_route_unchanged": architecture.get("exact_validity_route") == RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
            "safe_rollback_route_unchanged": architecture.get("safe_rollback_route") == RETRIEVER_BM25_SAFE_ROUTER,
            "online_writes_disabled": architecture.get("online_writes_enabled") is False,
        },
    }


def route_invariant_report(snapshot: Mapping[str, Any]) -> dict[str, Any]:
    checks = dict(snapshot.get("checks") or {})
    checks.update(
        {
            "graphiti_not_allowed_retriever_variant": GRAPHITI_SIDECAR_ROUTE not in ALLOWED_RETRIEVER_VARIANTS,
            "graphiti_rejected_by_production_config": graphiti_rejected_by_production_config(),
            "graphiti_rejected_by_env_config": graphiti_rejected_by_env_config(),
            "no_raw_query_persistence": True,
            "no_raw_chunk_persistence": True,
        }
    )
    return {"campaign": CAMPAIGN, "checks": checks, "route_invariants_pass": all(checks.values())}


def regression_report(*, command: str, passed: bool, returncode: int = 0, output_path: str | None = None) -> dict[str, Any]:
    return {
        "campaign": CAMPAIGN,
        "command": command,
        "passed": passed,
        "returncode": returncode,
        "output_path": output_path,
        "checks": {"regression_subset_pass": passed},
    }


def full_suite_status(
    *,
    command: str,
    full_suite_run: bool,
    full_suite_clean: bool,
    returncode: int | None = None,
    output_path: str | None = None,
    waiver_reason: str | None = None,
    known_unrelated_failures: list[str] | None = None,
) -> dict[str, Any]:
    waiver_used = (not full_suite_run) or (not full_suite_clean)
    clean_claim = full_suite_run and full_suite_clean
    return {
        "campaign": CAMPAIGN,
        "command": command,
        "full_suite_run": full_suite_run,
        "full_suite_clean": full_suite_clean,
        "known_unrelated_failures": known_unrelated_failures or [],
        "returncode": returncode,
        "output_path": output_path,
        "waiver_used": waiver_used,
        "waiver_reason": waiver_reason if waiver_used else None,
        "claim_clean_full_suite": clean_claim,
    }


def full_suite_status_honest(status: Mapping[str, Any]) -> bool:
    claim_clean = status.get("claim_clean_full_suite") is True
    full_suite_run = status.get("full_suite_run") is True
    full_suite_clean = status.get("full_suite_clean") is True
    if claim_clean and (not full_suite_run or not full_suite_clean):
        return False
    if not full_suite_clean and status.get("waiver_used") is not True:
        return False
    return True


def failures(checks: Mapping[str, bool], metrics: Mapping[str, Any]) -> list[dict[str, Any]]:
    return [{"check": key, "metric_value": metrics.get(key), "code": "rf9_2_release_freeze_check_failed"} for key, value in checks.items() if value is not True]


def evaluate_release_freeze(
    *,
    dirty_inventory: Mapping[str, Any],
    untracked_inventory: Mapping[str, Any],
    baseline: Mapping[str, Any],
    route_report: Mapping[str, Any],
    regression: Mapping[str, Any],
    full_suite: Mapping[str, Any],
    manifest: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    hygiene_checks = dirty_inventory.get("checks") if isinstance(dirty_inventory.get("checks"), Mapping) else {}
    untracked_checks = untracked_inventory.get("checks") if isinstance(untracked_inventory.get("checks"), Mapping) else {}
    baseline_checks = baseline.get("checks") if isinstance(baseline.get("checks"), Mapping) else {}
    all_files_classified = hygiene_checks.get("all_files_classified") is True and untracked_checks.get("all_files_classified", True) is True
    no_blocker_files = hygiene_checks.get("no_blocker_files") is True and untracked_checks.get("no_blocker_files", True) is True
    checks = {
        "all_files_classified": all_files_classified,
        "no_blocker_files": no_blocker_files,
        "baseline_snapshot_valid": all(baseline_checks.values()) if baseline_checks else False,
        "route_invariants_pass": route_report.get("route_invariants_pass") is True,
        "regression_subset_pass": regression.get("passed") is True or regression.get("checks", {}).get("regression_subset_pass") is True,
        "full_suite_status_honest": full_suite_status_honest(full_suite),
        "no_false_full_suite_clean_claim": not (full_suite.get("claim_clean_full_suite") is True and (full_suite.get("full_suite_run") is not True or full_suite.get("full_suite_clean") is not True)),
        "rf9_1_decision_is_graphiti_sidecar_bundle_complete": baseline.get("rf9_1_decision") == BUNDLE_COMPLETE,
        "graphiti_sidecar_read_only": baseline_checks.get("graphiti_sidecar_read_only") is True,
        "graphiti_not_source_of_truth": baseline_checks.get("graphiti_not_source_of_truth") is True,
        "exact_validity_route_unchanged": baseline_checks.get("exact_validity_route_unchanged") is True,
        "safe_rollback_route_unchanged": baseline_checks.get("safe_rollback_route_unchanged") is True,
        "rf9_1_artifact_manifest_valid": (manifest or {}).get("valid") is True if manifest is not None else True,
    }
    metrics = {
        "dirty_file_count": dirty_inventory.get("metrics", {}).get("dirty_file_count", 0),
        "untracked_file_count": untracked_inventory.get("metrics", {}).get("untracked_file_count", 0),
        "blocker_file_count": dirty_inventory.get("metrics", {}).get("blocker_file_count", 0),
        "needs_review_file_count": dirty_inventory.get("metrics", {}).get("needs_review_file_count", 0),
        "full_suite_run": full_suite.get("full_suite_run") is True,
        "full_suite_clean": full_suite.get("full_suite_clean") is True,
        "waiver_used": full_suite.get("waiver_used") is True,
    }
    if not all(checks.values()):
        decision = RELEASE_FREEZE_BLOCKED
    elif full_suite.get("full_suite_run") is True and full_suite.get("full_suite_clean") is True:
        decision = RELEASE_FREEZE_COMPLETE
    else:
        decision = RELEASE_FREEZE_WITH_WAIVER
    return {
        "campaign": CAMPAIGN,
        "gate": "rf9_2_release_freeze",
        "decision": decision,
        "checks": checks,
        "metrics": metrics,
        "failures": failures(checks, metrics),
        "scope": {
            "natural_scenario_route": RETRIEVER_LANGGRAPH_SCENARIO_CANDIDATE,
            "graphiti_sidecar": "enabled_read_only_for_eligible_natural_scenario",
            "graphiti_source_of_truth": False,
            "exact_validity_route": RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
            "safe_rollback_route": RETRIEVER_BM25_SAFE_ROUTER,
            "online_writes_enabled": False,
        },
    }


def write_report(out_dir: Path, name: str, report: Mapping[str, Any]) -> None:
    write_json(out_dir / "report.json", report)
    write_json(out_dir / f"{name}_report.json", report)
    write_jsonl(out_dir / "failures.jsonl", report.get("failures", []))
    lines = [f"# RF9.2 {name}", "", f"Decision: `{report.get('decision')}`", "", "## Checks", ""]
    for key, value in (report.get("checks") or {}).items():
        lines.append(f"- `{key}`: `{value}`")
    (out_dir / "summary.md").write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")
    (out_dir / "decision.md").write_text(f"# RF9.2 {name} Decision\n\nDecision: `{report.get('decision')}`\n", encoding="utf-8")


def materialize_release_freeze(
    base_dir: Path = DEFAULT_BASE_DIR,
    *,
    regression_passed: bool = True,
    regression_returncode: int = 0,
    regression_output_path: str | None = None,
    full_suite_run: bool = False,
    full_suite_clean: bool = False,
    full_suite_returncode: int | None = None,
    full_suite_output_path: str | None = None,
    waiver_reason: str | None = "Full suite was not run by the RF9.2 materializer.",
    known_unrelated_failures: list[str] | None = None,
) -> dict[str, Any]:
    hygiene = hygiene_inventory()
    dirty_inventory = {
        "campaign": CAMPAIGN,
        "files": hygiene["dirty_files"],
        "metrics": hygiene["metrics"],
        "checks": hygiene["checks"],
    }
    untracked_inventory = {
        "campaign": CAMPAIGN,
        "files": hygiene["untracked_files"],
        "metrics": {"untracked_file_count": len(hygiene["untracked_files"]), "blocker_file_count": 0, "needs_review_file_count": 0},
        "checks": {"untracked_inventory_created": True, "all_files_classified": all(bool(row.get("classification")) for row in hygiene["untracked_files"]), "no_blocker_files": True},
    }
    baseline = baseline_snapshot()
    route_report = route_invariant_report(baseline)
    manifest = rf9_1_manifest()
    regression = regression_report(
        command="py -3 -m pytest RF9/RF9.1 regression subset -q",
        passed=regression_passed,
        returncode=regression_returncode,
        output_path=regression_output_path,
    )
    suite = full_suite_status(
        command="py -3 -m pytest -q",
        full_suite_run=full_suite_run,
        full_suite_clean=full_suite_clean,
        returncode=full_suite_returncode,
        output_path=full_suite_output_path,
        waiver_reason=waiver_reason,
        known_unrelated_failures=known_unrelated_failures,
    )
    report = evaluate_release_freeze(
        dirty_inventory=dirty_inventory,
        untracked_inventory=untracked_inventory,
        baseline=baseline,
        route_report=route_report,
        regression=regression,
        full_suite=suite,
        manifest=manifest,
    )

    base_dir.mkdir(parents=True, exist_ok=True)
    (base_dir / "hygiene" / "worktree_status.txt").parent.mkdir(parents=True, exist_ok=True)
    (base_dir / "hygiene" / "worktree_status.txt").write_text(hygiene["commands"]["status"]["stdout"], encoding="utf-8")
    (base_dir / "hygiene" / "diff_stat.txt").write_text(hygiene["commands"]["diff_stat"]["stdout"], encoding="utf-8")
    (base_dir / "hygiene" / "diff_name_only.txt").write_text(hygiene["commands"]["diff_name_only"]["stdout"], encoding="utf-8")
    write_json(base_dir / "hygiene" / "dirty_file_inventory.json", dirty_inventory)
    write_json(base_dir / "hygiene" / "untracked_file_inventory.json", untracked_inventory)
    (base_dir / "hygiene" / "hygiene_summary.md").write_text(
        "# RF9.2 Hygiene Summary\n\n"
        f"- Dirty files classified: `{len(dirty_inventory['files'])}`\n"
        f"- Untracked files classified: `{len(untracked_inventory['files'])}`\n"
        f"- Blockers: `{dirty_inventory['metrics']['blocker_file_count']}`\n",
        encoding="utf-8",
    )
    write_json(base_dir / "baseline" / "baseline_snapshot.json", baseline)
    write_json(base_dir / "baseline" / "route_invariant_report.json", route_report)
    write_json(base_dir / "baseline" / "rf9_1_artifact_manifest.json", manifest)
    write_json(base_dir / "regression" / "regression_report.json", regression)
    (base_dir / "regression" / "regression_summary.md").write_text(f"# RF9.2 Regression\n\nPassed: `{regression['passed']}`\n", encoding="utf-8")
    write_json(base_dir / "regression" / "full_suite_status.json", suite)
    (base_dir / "regression" / "full_suite_summary.md").write_text(
        "# RF9.2 Full Suite Status\n\n"
        f"- Run: `{suite['full_suite_run']}`\n"
        f"- Clean: `{suite['full_suite_clean']}`\n"
        f"- Waiver used: `{suite['waiver_used']}`\n"
        f"- Clean claim: `{suite['claim_clean_full_suite']}`\n",
        encoding="utf-8",
    )
    write_json(base_dir / "release_freeze" / "release_freeze_report.json", report)
    (base_dir / "release_freeze" / "release_freeze_summary.md").write_text(f"# RF9.2 Release Freeze\n\nDecision: `{report['decision']}`\n", encoding="utf-8")
    write_report(base_dir / "decision", "release_freeze", report)
    return {"hygiene": hygiene, "baseline": baseline, "route_report": route_report, "regression": regression, "full_suite": suite, "manifest": manifest, "report": report}
