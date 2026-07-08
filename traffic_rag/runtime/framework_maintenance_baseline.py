"""RF7.1 maintenance baseline freeze helpers."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Mapping

from traffic_rag.runtime.retriever import (
    RETRIEVER_BM25_SAFE_ROUTER,
    RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
    RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
)


CAMPAIGN = "RF7.1"
DECISION_COMPLETE = "baseline_freeze_complete"
DECISION_INCOMPLETE = "baseline_freeze_incomplete"
DECISION_BLOCKED = "baseline_freeze_blocked"
REQUIRED_CAMPAIGNS = ("RF2", "RF3", "RF4", "RF5", "RF6", "RF7")


def timestamp() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def load_json(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def write_jsonl(path: Path, rows: Iterable[Mapping[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in rows), encoding="utf-8")


def sha256_file(path: Path) -> str | None:
    if not path.is_file():
        return None
    return hashlib.sha256(path.read_bytes()).hexdigest()


def artifact_entry(path: Path, *, campaign: str) -> dict[str, Any]:
    payload = load_json(path) if path.suffix.casefold() == ".json" else {}
    return {
        "campaign": campaign,
        "path": str(path),
        "exists": path.exists(),
        "is_dir": path.is_dir(),
        "sha256": sha256_file(path),
        "decision": payload.get("decision"),
    }


def build_artifact_manifest(paths_by_campaign: Mapping[str, Iterable[Path]]) -> dict[str, Any]:
    artifacts = []
    for campaign, paths in paths_by_campaign.items():
        for path in paths:
            artifacts.append(artifact_entry(path, campaign=campaign))
    present_campaigns = sorted({row["campaign"] for row in artifacts if row["exists"]})
    return {
        "campaign": CAMPAIGN,
        "created_at": timestamp(),
        "frozen_campaigns": list(REQUIRED_CAMPAIGNS),
        "present_campaigns": present_campaigns,
        "artifacts": artifacts,
        "valid": all(campaign in present_campaigns for campaign in REQUIRED_CAMPAIGNS)
        and all(row["exists"] for row in artifacts),
    }


def build_decision_summary(rf7_report: Mapping[str, Any]) -> dict[str, Any]:
    return {
        "campaign": CAMPAIGN,
        "campaigns": [
            {"campaign": "RF2", "decision": "prepare_canary_package"},
            {"campaign": "RF3", "decision": "ready_for_controlled_canary"},
            {"campaign": "RF4", "decision": "controlled_canary_observed_pass"},
            {"campaign": "RF5", "decision": "default_promotion_ready"},
            {"campaign": "RF6", "decision": "default_promoted"},
            {"campaign": "RF7", "decision": rf7_report.get("decision")},
        ],
        "current_default_for_eligible_natural_scenario": RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
        "rollback_route": RETRIEVER_BM25_SAFE_ROUTER,
        "exact_validity_route": RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
        "langgraph_enabled": False,
        "graphiti_enabled": False,
    }


def architecture_state() -> dict[str, Any]:
    return {
        "campaign": CAMPAIGN,
        "core": {
            "safe_router": RETRIEVER_BM25_SAFE_ROUTER,
            "exact_validity_route": RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
            "scenario_default": RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
            "rollback_route": RETRIEVER_BM25_SAFE_ROUTER,
        },
        "understanding": {
            "situation_parser": "enabled",
            "query_decomposer": "enabled",
            "issue_level_evidence_filtering": "enabled",
        },
        "safety": {
            "answer_hygiene": "enabled",
            "redaction": "enabled",
            "exact_citation_bypass": "enabled",
            "validity_checker": "enabled",
            "location_lock": "enabled",
        },
        "future_experiments": {"langgraph": "not_enabled", "graphiti": "not_enabled"},
    }


def route_matrix() -> dict[str, Any]:
    return {
        "campaign": CAMPAIGN,
        "routes": {
            "natural_scenario_lookup": RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
            "multi_issue_scenario": RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
            "exception_scenario": RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
            "scenario_validity_lookup": {
                "primary": RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
                "condition": "only if safe scenario-validity gate passes",
                "fallback": RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
            },
            "exact_citation_lookup": RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
            "validity_lookup": RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
            "ambiguous_citation_lookup": f"{RETRIEVER_BM25_SAFE_ROUTER} or fail-closed",
            "low_confidence_scenario": RETRIEVER_BM25_SAFE_ROUTER,
            "fallback_refusal": f"{RETRIEVER_BM25_SAFE_ROUTER} or controlled refusal path",
        },
    }


def rollback_playbook() -> dict[str, Any]:
    return {
        "campaign": CAMPAIGN,
        "rollback_route": RETRIEVER_BM25_SAFE_ROUTER,
        "exact_validity_route_after_rollback": RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
        "steps": [
            "Detect hard-stop condition.",
            "Enable rollback/kill switch.",
            "Force eligible natural scenario traffic back to bm25_safe_router.",
            "Verify exact/validity route remains bm25_validity_location_locked_candidate.",
            "Run rollback smoke.",
            "Check redaction/safety counters.",
            "Write rollback report.",
            "Open fix campaign if issue is confirmed.",
        ],
        "hard_stop_conditions": [
            "redaction leak",
            "exact citation routed through framework",
            "validity route changed",
            "unsupported issue answer",
            "cross-issue citation",
            "answer hygiene leak",
            "route mismatch",
            "rollback probe failed",
            "forbidden config drift",
        ],
    }


def monitoring_baseline(rf7_report: Mapping[str, Any]) -> dict[str, Any]:
    metrics = rf7_report.get("metrics") if isinstance(rf7_report.get("metrics"), Mapping) else {}
    return {
        "campaign": CAMPAIGN,
        "rf7_decision": rf7_report.get("decision"),
        "observation_rows": int(metrics.get("observation_row_count") or 0),
        "router_rows": int(metrics.get("router_access_row_count") or 0),
        "route_mismatch_count": int(metrics.get("route_mismatch_count") or 0),
        "schema_violation_count": int(metrics.get("schema_violation_count") or 0),
        "duplicate_request_id_count": int(metrics.get("duplicate_request_id_count") or 0),
        "redaction_violation_count": int(metrics.get("redaction_scan_violation_count") or 0),
        "safety_counter_total": int(metrics.get("safety_counter_total") or 0),
        "latency_p95_ms": float(metrics.get("latency_p95_ms") or 0.0),
        "latency_p99_ms": float(metrics.get("latency_p99_ms") or 0.0),
        "rollback_event_count": int(metrics.get("rollback_event_count") or 0),
    }


def full_suite_status() -> dict[str, Any]:
    return {
        "campaign": CAMPAIGN,
        "full_suite_run_in_rf7": False,
        "full_suite_run_in_rf7_1": False,
        "full_suite_clean_claimed": False,
        "known_prior_status": {"rf5_used_waiver_for_known_unrelated_failures": True},
        "recommendation_before_major_future_promotion": [
            "run full suite",
            "fix known unrelated failures or renew waiver",
            "do not claim full-suite clean unless actually clean",
        ],
    }


def evaluate_baseline_freeze(
    *,
    manifest: Mapping[str, Any],
    decision_summary: Mapping[str, Any],
    architecture: Mapping[str, Any],
    matrix: Mapping[str, Any],
    playbook: Mapping[str, Any],
    monitoring: Mapping[str, Any],
    full_suite: Mapping[str, Any],
) -> dict[str, Any]:
    decisions = {row.get("campaign"): row.get("decision") for row in decision_summary.get("campaigns") or [] if isinstance(row, Mapping)}
    routes = matrix.get("routes") if isinstance(matrix.get("routes"), Mapping) else {}
    core = architecture.get("core") if isinstance(architecture.get("core"), Mapping) else {}
    experiments = architecture.get("future_experiments") if isinstance(architecture.get("future_experiments"), Mapping) else {}
    checks = {
        "rf2_to_rf7_manifest_valid": manifest.get("valid") is True
        and set(REQUIRED_CAMPAIGNS).issubset(set(manifest.get("present_campaigns") or [])),
        "rf7_decision_is_post_promotion_stable": decisions.get("RF7") == "post_promotion_stable"
        and monitoring.get("rf7_decision") == "post_promotion_stable",
        "architecture_snapshot_valid": core.get("scenario_default") == RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE
        and core.get("rollback_route") == RETRIEVER_BM25_SAFE_ROUTER,
        "route_matrix_valid": routes.get("exact_citation_lookup") == RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE
        and routes.get("validity_lookup") == RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE
        and routes.get("low_confidence_scenario") == RETRIEVER_BM25_SAFE_ROUTER,
        "rollback_playbook_valid": playbook.get("rollback_route") == RETRIEVER_BM25_SAFE_ROUTER
        and playbook.get("exact_validity_route_after_rollback") == RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE
        and len(playbook.get("hard_stop_conditions") or []) >= 8,
        "monitoring_baseline_valid": int(monitoring.get("observation_rows") or 0) == 100
        and int(monitoring.get("router_rows") or 0) == 100
        and int(monitoring.get("route_mismatch_count") or 0) == 0
        and int(monitoring.get("schema_violation_count") or 0) == 0
        and int(monitoring.get("duplicate_request_id_count") or 0) == 0
        and int(monitoring.get("redaction_violation_count") or 0) == 0
        and int(monitoring.get("safety_counter_total") or 0) == 0,
        "full_suite_status_honest": full_suite.get("full_suite_clean_claimed") is False,
        "scenario_default_is_framework_scenario_candidate": decision_summary.get("current_default_for_eligible_natural_scenario") == RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
        "rollback_route_is_bm25_safe_router": decision_summary.get("rollback_route") == RETRIEVER_BM25_SAFE_ROUTER,
        "exact_validity_route_is_bm25_validity_location_locked_candidate": decision_summary.get("exact_validity_route") == RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
        "langgraph_not_enabled": decision_summary.get("langgraph_enabled") is False and experiments.get("langgraph") == "not_enabled",
        "graphiti_not_enabled": decision_summary.get("graphiti_enabled") is False and experiments.get("graphiti") == "not_enabled",
    }
    blocking = {
        "rf7_decision_is_post_promotion_stable",
        "route_matrix_valid",
        "rollback_route_is_bm25_safe_router",
        "exact_validity_route_is_bm25_validity_location_locked_candidate",
        "langgraph_not_enabled",
        "graphiti_not_enabled",
        "full_suite_status_honest",
        "rf2_to_rf7_manifest_valid",
    }
    if all(checks.values()):
        decision = DECISION_COMPLETE
    elif any(checks[key] is not True for key in blocking):
        decision = DECISION_BLOCKED
    else:
        decision = DECISION_INCOMPLETE
    metrics = {
        "observation_rows": monitoring.get("observation_rows", 0),
        "router_rows": monitoring.get("router_rows", 0),
        "route_mismatch_count": monitoring.get("route_mismatch_count", 0),
        "safety_counter_total": monitoring.get("safety_counter_total", 0),
    }
    return {
        "campaign": CAMPAIGN,
        "gate": "rf7_1_baseline_freeze",
        "decision": decision,
        "checks": checks,
        "metrics": metrics,
        "failures": [{"check": key, "code": "rf7_1_baseline_freeze_check_failed"} for key, value in checks.items() if value is not True],
    }

