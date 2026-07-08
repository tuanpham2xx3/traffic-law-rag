from pathlib import Path

from traffic_rag.runtime.langgraph_canary_package import (
    canary_config,
    config_fingerprint,
    node_trace_schema,
    observation_schema,
    owner_approval,
    rollback_rehearsal_report,
    route_policy,
    router_access_schema,
    trace_redaction_report,
    write_json,
)


def write_rf8_1_package(base: Path) -> dict[str, Path]:
    manifest = {
        "campaign": "RF8.1",
        "source_campaign": "RF8",
        "valid": True,
        "artifacts": [{"path": "data/laws/eval/rf8/decision/report.json", "exists": True, "sha256": "test"}],
    }
    snapshot = {
        "campaign": "RF8.1",
        "rf8_decision": "langgraph_experimental_pass",
        "langgraph_route": "langgraph_scenario_candidate",
        "current_natural_scenario_default": "framework_scenario_candidate",
        "rollback_route": "bm25_safe_router",
        "exact_validity_route": "bm25_validity_location_locked_candidate",
        "graphiti_enabled": False,
        "langgraph_promoted": False,
        "live_canary_started": False,
    }
    approval = owner_approval()
    config = canary_config()
    fingerprint = config_fingerprint(config)
    policy = route_policy()
    observation = observation_schema()
    router = router_access_schema()
    node = node_trace_schema()
    redaction = trace_redaction_report(observation, router, node, {"passed": True, "failures": []})
    rollback = rollback_rehearsal_report()
    paths = {
        "manifest": base / "freeze" / "rf8_artifact_manifest.json",
        "snapshot": base / "freeze" / "rf8_decision_snapshot.json",
        "approval": base / "owner_approval" / "langgraph_canary_owner_approval.json",
        "config": base / "canary_config" / "langgraph_canary_config.json",
        "fingerprint": base / "canary_config" / "config_fingerprint.json",
        "policy": base / "route_policy" / "langgraph_canary_route_policy.json",
        "observation": base / "observability" / "langgraph_observation_schema.json",
        "router": base / "observability" / "langgraph_router_access_schema.json",
        "node": base / "observability" / "langgraph_node_trace_schema.json",
        "redaction": base / "observability" / "langgraph_trace_redaction_report.json",
        "rollback": base / "rollback" / "rollback_rehearsal_report.json",
    }
    payloads = {
        "manifest": manifest,
        "snapshot": snapshot,
        "approval": approval,
        "config": config,
        "fingerprint": fingerprint,
        "policy": policy,
        "observation": observation,
        "router": router,
        "node": node,
        "redaction": redaction,
        "rollback": rollback,
    }
    for key, path in paths.items():
        write_json(path, payloads[key])
    return paths
