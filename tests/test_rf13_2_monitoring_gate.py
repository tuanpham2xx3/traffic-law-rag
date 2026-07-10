from traffic_eval.gates.rf13_2_monitoring_gate import DECISION_BLOCKED, DECISION_PASS, decide, monitoring_policy


def test_monitoring_policy_has_zero_tolerance_and_minimum_window():
    policy = monitoring_policy()
    assert policy["hard_safety_threshold"] == 0
    assert policy["minimum_observation_window_hours"] == 24
    assert policy["minimum_eligible_requests"] == 100
    assert policy["redaction_scan_frequency"] == "every_observation_batch"


def test_monitoring_decision_blocks_incomplete_policy():
    assert decide({"metrics": True, "redaction": False}) == DECISION_BLOCKED
    assert decide({"metrics": True, "redaction": True}) == DECISION_PASS
