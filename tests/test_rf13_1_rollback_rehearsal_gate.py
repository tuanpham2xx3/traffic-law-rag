from traffic_eval.gates.rf13_1_rollback_rehearsal_gate import DECISION_BLOCKED, DECISION_PASS, decide


def test_rf13_1_rollback_rehearsal_passes_all_checks():
    assert decide({"kill_switch_triggered": True, "rollback_route_safe": True}) == DECISION_PASS


def test_rf13_1_rollback_rehearsal_blocks_any_failure():
    assert decide({"kill_switch_triggered": True, "rollback_route_safe": False}) == DECISION_BLOCKED
