import json
from pathlib import Path

from traffic_rag.runtime.framework_post_promotion_monitoring import (
    QUERY_TYPE_LOW_CONFIDENCE,
    build_observation_row,
    build_router_access_row,
    config_fingerprint_snapshot,
    monitoring_policy,
    rf6_decision_snapshot,
    rf6_freeze_manifest,
    rollback_probe_report,
)
from traffic_rag.runtime.framework_rollout import (
    QUERY_TYPE_AMBIGUOUS,
    QUERY_TYPE_EXACT,
    QUERY_TYPE_SCENARIO,
    QUERY_TYPE_VALIDITY,
)


def write_json(path: Path, payload: dict) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return path


def write_jsonl(path: Path, rows: list[dict]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in rows), encoding="utf-8")
    return path


def rf7_fixture(tmp_path: Path) -> dict[str, Path]:
    base = tmp_path / "data" / "laws" / "eval"
    rf6_decision = write_json(
        base / "rf6" / "decision" / "report.json",
        {
            "campaign": "RF6",
            "decision": "default_promoted",
            "metrics": {
                "route_mismatch_count": 0,
                "redaction_scan_violation_count": 0,
                "safety_counter_total": 0,
                "rollback_event_count": 4,
            },
        },
    )
    rf6_summary = write_json(base / "rf6" / "decision" / "summary.json", {"campaign": "RF6"})
    rf6_post_config = write_json(base / "rf6" / "promotion_config" / "post_promotion_config_snapshot.json", config_fingerprint_snapshot())
    rf6_manifest = write_json(base / "rf7" / "freeze" / "rf6_artifact_manifest.json", rf6_freeze_manifest([rf6_decision, rf6_summary, rf6_post_config]))
    rf6_snapshot = write_json(base / "rf7" / "freeze" / "rf6_decision_snapshot.json", rf6_decision_snapshot(json.loads(rf6_decision.read_text(encoding="utf-8")), json.loads(rf6_post_config.read_text(encoding="utf-8"))))
    policy = write_json(base / "rf7" / "monitoring_config" / "monitoring_policy.json", monitoring_policy())
    config = write_json(base / "rf7" / "monitoring_config" / "config_fingerprint.json", config_fingerprint_snapshot(rf6_post_config=json.loads(rf6_post_config.read_text(encoding="utf-8"))))

    rows = []
    query_types = (
        [QUERY_TYPE_SCENARIO] * 60
        + [QUERY_TYPE_EXACT] * 5
        + [QUERY_TYPE_VALIDITY] * 5
        + [QUERY_TYPE_AMBIGUOUS] * 15
        + [QUERY_TYPE_LOW_CONFIDENCE] * 15
    )
    for index, query_type in enumerate(query_types):
        rows.append(build_observation_row(request_id=f"rf7-{index:03d}", query_type=query_type, latency_ms=80 + (index % 5)))
    routers = [build_router_access_row(request_id=row["request_id"], query_type=row["query_type"], config_fingerprint=row["config_fingerprint"]) for row in rows]
    observation_log = write_jsonl(base / "rf7" / "live_monitoring" / "post_promotion_observation_log.jsonl", rows)
    router_log = write_jsonl(base / "rf7" / "live_monitoring" / "post_promotion_router_access_log.jsonl", routers)
    rollback = write_json(base / "rf7" / "rollback_probe" / "rollback_probe_report.json", rollback_probe_report())
    return {
        "base": base,
        "rf6_manifest": rf6_manifest,
        "rf6_snapshot": rf6_snapshot,
        "rf6_post_config": rf6_post_config,
        "policy": policy,
        "config": config,
        "observation_log": observation_log,
        "router_log": router_log,
        "rollback": rollback,
    }
