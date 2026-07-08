from traffic_eval.gates import rf8_2_preflight_gate as gate
from traffic_rag.runtime import langgraph_controlled_canary as canary


def test_rf8_2_preflight_passes_valid_package():
    config = canary.execution_config()
    report = gate.evaluate_preflight(
        manifest={"campaign": canary.CAMPAIGN, "source_campaign": "RF8.1", "valid": True},
        snapshot=canary.rf8_1_snapshot() | {"rf8_1_decision": "ready_for_controlled_canary"},
        approval=canary.owner_approval(),
        config=config,
        fingerprint=canary.config_fingerprint(config),
    )

    assert report["decision"] == gate.DECISION_PASS
    assert report["checks"]["control_assignment_dry_run_pass"] is True
    assert report["checks"]["graphiti_not_enabled"] is True


def test_rf8_2_preflight_blocks_graphiti():
    config = {**canary.execution_config(), "graphiti_enabled": True}
    report = gate.evaluate_preflight(
        manifest={"campaign": canary.CAMPAIGN, "source_campaign": "RF8.1", "valid": True},
        snapshot=canary.rf8_1_snapshot() | {"rf8_1_decision": "ready_for_controlled_canary"},
        approval=canary.owner_approval(),
        config=config,
        fingerprint=canary.config_fingerprint(config),
    )

    assert report["decision"] == gate.DECISION_BLOCKED
    assert report["checks"]["graphiti_not_enabled"] is False
