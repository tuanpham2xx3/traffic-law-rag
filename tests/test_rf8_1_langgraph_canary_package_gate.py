import json
from pathlib import Path

from traffic_eval.gates import rf8_1_langgraph_canary_package_gate as gate
from traffic_rag.runtime import langgraph_canary_package as package


def _write(path: Path, payload):
    package.write_json(path, payload)
    return path


def _materialize_fixture(base: Path) -> dict[str, Path]:
    config = package.canary_config()
    observation = package.observation_schema()
    router = package.router_access_schema()
    node = package.node_trace_schema()
    redaction = package.trace_redaction_report(observation, router, node, {"passed": True, "failures": []})
    rollback = package.rollback_rehearsal_report()
    payloads = {
        "manifest": {
            "campaign": package.CAMPAIGN,
            "source_campaign": "RF8",
            "valid": True,
            "artifacts": [{"path": "data/laws/eval/rf8/decision/report.json", "exists": True, "sha256": "abc"}],
        },
        "snapshot": {
            "campaign": package.CAMPAIGN,
            "rf8_decision": "langgraph_experimental_pass",
            "current_natural_scenario_default": "framework_scenario_candidate",
            "rollback_route": "bm25_safe_router",
            "exact_validity_route": "bm25_validity_location_locked_candidate",
            "graphiti_enabled": False,
            "langgraph_promoted": False,
            "live_canary_started": False,
        },
        "approval": package.owner_approval(),
        "config": config,
        "fingerprint": package.config_fingerprint(config),
        "policy": package.route_policy(),
        "observation": observation,
        "router": router,
        "node": node,
        "redaction": redaction,
        "rollback": rollback,
    }
    paths = {
        "manifest": _write(base / "freeze" / "rf8_artifact_manifest.json", payloads["manifest"]),
        "snapshot": _write(base / "freeze" / "rf8_decision_snapshot.json", payloads["snapshot"]),
        "approval": _write(base / "owner_approval" / "langgraph_canary_owner_approval.json", payloads["approval"]),
        "config": _write(base / "canary_config" / "langgraph_canary_config.json", payloads["config"]),
        "fingerprint": _write(base / "canary_config" / "config_fingerprint.json", payloads["fingerprint"]),
        "policy": _write(base / "route_policy" / "langgraph_canary_route_policy.json", payloads["policy"]),
        "observation": _write(base / "observability" / "langgraph_observation_schema.json", payloads["observation"]),
        "router": _write(base / "observability" / "langgraph_router_access_schema.json", payloads["router"]),
        "node": _write(base / "observability" / "langgraph_node_trace_schema.json", payloads["node"]),
        "redaction": _write(base / "observability" / "langgraph_trace_redaction_report.json", payloads["redaction"]),
        "rollback": _write(base / "rollback" / "rollback_rehearsal_report.json", payloads["rollback"]),
    }
    return paths


def _args(paths: dict[str, Path], out_dir: Path) -> list[str]:
    return [
        "--manifest",
        str(paths["manifest"]),
        "--snapshot",
        str(paths["snapshot"]),
        "--owner-approval",
        str(paths["approval"]),
        "--canary-config",
        str(paths["config"]),
        "--config-fingerprint",
        str(paths["fingerprint"]),
        "--route-policy",
        str(paths["policy"]),
        "--observation-schema",
        str(paths["observation"]),
        "--router-schema",
        str(paths["router"]),
        "--node-schema",
        str(paths["node"]),
        "--trace-redaction-report",
        str(paths["redaction"]),
        "--rollback-report",
        str(paths["rollback"]),
        "--out-dir",
        str(out_dir),
    ]


def test_rf8_1_canary_package_gate_ready(tmp_path):
    paths = _materialize_fixture(tmp_path / "rf8_1")
    out_dir = tmp_path / "decision"

    assert gate.main([*_args(paths, out_dir), "--ci", "--require-ready"]) == 0
    report = json.loads((out_dir / "report.json").read_text(encoding="utf-8"))

    assert report["decision"] == gate.DECISION_READY
    assert report["scope"]["current_natural_scenario_default"] == "framework_scenario_candidate"
    assert report["scope"]["live_canary_started"] is False


def test_rf8_1_canary_package_gate_blocks_graphiti_enablement(tmp_path):
    paths = _materialize_fixture(tmp_path / "rf8_1")
    config = json.loads(paths["config"].read_text(encoding="utf-8"))
    config["graphiti_enabled"] = True
    package.write_json(paths["config"], config)
    out_dir = tmp_path / "decision"

    assert gate.main([*_args(paths, out_dir), "--ci"]) == 1
    report = json.loads((out_dir / "report.json").read_text(encoding="utf-8"))

    assert report["decision"] == gate.DECISION_BLOCKED
    assert report["checks"]["graphiti_not_enabled"] is False


def test_rf8_1_canary_package_gate_blocks_exact_route_regression(tmp_path):
    paths = _materialize_fixture(tmp_path / "rf8_1")
    policy = json.loads(paths["policy"].read_text(encoding="utf-8"))
    policy["exact_validity_route"] = package.LANGGRAPH_SCENARIO_CANDIDATE
    package.write_json(paths["policy"], policy)
    out_dir = tmp_path / "decision"

    assert gate.main([*_args(paths, out_dir), "--ci"]) == 1
    report = json.loads((out_dir / "report.json").read_text(encoding="utf-8"))

    assert report["decision"] == gate.DECISION_BLOCKED
    assert report["checks"]["exact_validity_route_unchanged"] is False
