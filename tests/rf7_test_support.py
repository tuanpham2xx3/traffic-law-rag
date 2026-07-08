import hashlib
import json
from pathlib import Path

from traffic_rag.runtime.framework_post_promotion_monitoring import (
    QUERY_TYPE_LOW_CONFIDENCE,
    build_observation_row,
    build_router_access_row,
    config_fingerprint_payload,
    default_policy,
    rollback_probe_report,
)
from traffic_rag.runtime.framework_rollout import QUERY_TYPE_AMBIGUOUS, QUERY_TYPE_EXACT, QUERY_TYPE_SCENARIO, QUERY_TYPE_VALIDITY
from traffic_rag.runtime.framework_default_promotion import config_snapshot, post_promotion_state


def write_json(path: Path, payload: dict) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return path


def write_jsonl(path: Path, rows: list[dict]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in rows), encoding="utf-8")
    return path


def sample_rows(fingerprint: str, *, total: int = 100) -> tuple[list[dict], list[dict]]:
    query_types = (
        [QUERY_TYPE_SCENARIO] * 50
        + [QUERY_TYPE_EXACT] * 5
        + [QUERY_TYPE_VALIDITY] * 5
        + [QUERY_TYPE_AMBIGUOUS] * 5
        + [QUERY_TYPE_LOW_CONFIDENCE] * 5
        + [QUERY_TYPE_SCENARIO] * max(0, total - 70)
    )
    observations = [
        build_observation_row(request_id=f"rf7-{index:03d}", query_type=query_type, latency_ms=80 + (index % 5), config_fingerprint=fingerprint)
        for index, query_type in enumerate(query_types[:total])
    ]
    routers = [
        build_router_access_row(request_id=row["request_id"], query_type=row["query_type"], config_fingerprint=fingerprint)
        for row in observations
    ]
    return observations, routers


def rf7_fixture_tree(tmp_path: Path) -> dict[str, Path]:
    rf6_post_config = config_snapshot(state=post_promotion_state(), snapshot_type="post_promotion")
    fingerprint = rf6_post_config["config_fingerprint"]
    policy = write_json(tmp_path / "rf7" / "monitoring_config" / "monitoring_policy.json", default_policy())
    fingerprint_path = write_json(tmp_path / "rf7" / "monitoring_config" / "config_fingerprint.json", config_fingerprint_payload(rf6_post_config))
    rf6_post_config_path = write_json(tmp_path / "rf6" / "promotion_config" / "post_promotion_config_snapshot.json", rf6_post_config)
    observations, routers = sample_rows(fingerprint)
    observation_log = write_jsonl(tmp_path / "rf7" / "live_monitoring" / "post_promotion_observation_log.jsonl", observations)
    router_log = write_jsonl(tmp_path / "rf7" / "live_monitoring" / "post_promotion_router_access_log.jsonl", routers)
    rollback = write_json(tmp_path / "rf7" / "rollback_probe" / "rollback_probe_report.json", rollback_probe_report())
    rf6_report = {
        "campaign": "RF6",
        "decision": "default_promoted",
        "scope": {
            "eligible_natural_scenario_default": "framework_scenario_candidate",
            "rollback_route": "bm25_safe_router",
            "exact_validity_route": "bm25_validity_location_locked_candidate",
            "langgraph_enabled": False,
            "graphiti_enabled": False,
        },
        "metrics": {
            "route_mismatch_count": 0,
            "redaction_scan_violation_count": 0,
            "safety_counter_total": 0,
            "rollback_event_count": 4,
        },
    }
    rf6_report_path = write_json(tmp_path / "rf6" / "decision" / "report.json", rf6_report)
    manifest_source = write_json(tmp_path / "rf6" / "decision" / "decision_source.json", {"campaign": "RF6"})
    manifest = write_json(
        tmp_path / "rf7" / "freeze" / "rf6_artifact_manifest.json",
        {"campaign": "RF7", "artifacts": [{"path": str(manifest_source), "exists": True, "sha256": hashlib.sha256(manifest_source.read_bytes()).hexdigest()}]},
    )
    snapshot = write_json(
        tmp_path / "rf7" / "freeze" / "rf6_decision_snapshot.json",
        {
            "campaign": "RF7",
            "rf6_decision": "default_promoted",
            "eligible_natural_scenario_default": "framework_scenario_candidate",
            "rollback_route": "bm25_safe_router",
            "exact_validity_route": "bm25_validity_location_locked_candidate",
            "langgraph_enabled": False,
            "graphiti_enabled": False,
            "rf6_route_mismatch_count": 0,
            "rf6_redaction_scan_violation_count": 0,
            "rf6_safety_counter_total": 0,
            "rf6_rollback_event_count": 4,
        },
    )
    return {
        "policy": policy,
        "fingerprint": fingerprint_path,
        "rf6_post_config": rf6_post_config_path,
        "observation_log": observation_log,
        "router_log": router_log,
        "rollback": rollback,
        "rf6_report": rf6_report_path,
        "manifest": manifest,
        "snapshot": snapshot,
    }
