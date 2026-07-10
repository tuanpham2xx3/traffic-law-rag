from traffic_eval.gates.rf13_1_inventory_gate import DECISION_BLOCKED, DECISION_PASS, DECISION_PASS_WITH_WARNINGS, decide


def _checks(**overrides):
    payload = {
        "rf13_completed": True,
        "rf12_2_completed": True,
        "kill_switch_available": True,
        "rollback_route_available": True,
        "redaction_scan_available": True,
        "observation_schema_available": True,
        "canary_assignment_available": True,
    }
    payload.update(overrides)
    return payload


def test_rf13_1_inventory_passes_complete_evidence():
    assert decide(_checks(), []) == DECISION_PASS


def test_rf13_1_inventory_warns_missing_external_env():
    assert decide(_checks(), ["supabase_live_env_not_present"]) == DECISION_PASS_WITH_WARNINGS


def test_rf13_1_inventory_blocks_missing_kill_switch():
    assert decide(_checks(kill_switch_available=False), []) == DECISION_BLOCKED
