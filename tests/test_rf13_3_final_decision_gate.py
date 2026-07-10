from traffic_eval.gates.rf13_3_final_decision_gate import DECISION_BLOCKED, DECISION_PASS, DECISION_PENDING, DECISION_READY, DECISION_ROLLBACK, DECISION_WAITING, decide


def _inputs(**overrides):
    values = {"owner": "rf13_3_owner_approval_pass", "config": "rf13_3_rollout_config_ready", "observation": "rf13_3_live_observation_not_started", "redaction": "rf13_3_redaction_ready", "rollback": "rf13_3_rollback_verification_pass"}
    values.update(overrides)
    return values


def test_final_waits_for_owner():
    assert decide(_inputs(owner="rf13_3_waiting_for_owner_approval"), rollout_started=False, hard_failures=[])[0] == DECISION_WAITING


def test_final_is_ready_after_approval_without_live_execution():
    assert decide(_inputs(), rollout_started=False, hard_failures=[])[0] == DECISION_READY


def test_final_is_pending_during_observation():
    assert decide(_inputs(config="rf13_3_rollout_config_applied", observation="rf13_3_live_observation_pending"), rollout_started=True, hard_failures=[])[0] == DECISION_PENDING


def test_final_observed_pass_requires_clean_live_redaction():
    inputs = _inputs(config="rf13_3_rollout_config_applied", observation="rf13_3_live_observation_pass", redaction="rf13_3_redaction_pass")
    assert decide(inputs, rollout_started=True, hard_failures=[])[0] == DECISION_PASS


def test_final_requires_rollback_for_live_hard_failure():
    assert decide(_inputs(), rollout_started=True, hard_failures=["rf11_fail_open_count"])[0] == DECISION_ROLLBACK


def test_final_blocks_pre_execution_technical_failure():
    assert decide(_inputs(config="rf13_3_rollout_config_blocked"), rollout_started=False, hard_failures=[])[0] == DECISION_BLOCKED
