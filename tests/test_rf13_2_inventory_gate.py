from traffic_eval.gates.rf13_2_inventory_gate import DECISION_BLOCKED, DECISION_PASS, DECISION_PASS_WITH_WARNINGS, decide


def _checks(**overrides):
    checks = {
        "rf13_1_completed": True,
        "rf13_completed": True,
        "rf12_2_completed": True,
        "rollback_helper_available": True,
        "kill_switch_available": True,
        "redaction_scan_available": True,
        "rollout_playbook_available": True,
    }
    checks.update(overrides)
    return checks


def test_inventory_passes_complete_checkpoint():
    assert decide(_checks(), []) == DECISION_PASS


def test_inventory_warns_for_external_requirements():
    assert decide(_checks(), ["owner_approval_not_present"]) == DECISION_PASS_WITH_WARNINGS


def test_inventory_blocks_without_rollback_helper():
    assert decide(_checks(rollback_helper_available=False), []) == DECISION_BLOCKED
