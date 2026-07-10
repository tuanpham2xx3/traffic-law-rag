from traffic_eval.gates.rf13_2_rollout_execution_decision_gate import (
    DECISION_APPROVAL,
    DECISION_BLOCKED,
    DECISION_EXECUTION,
    DECISION_OBSERVATION,
    DECISION_ROLLBACK,
    decide,
    validate_live_evidence,
)


def _inputs(**overrides):
    payload = {
        "inventory": "rf13_2_inventory_pass_with_warnings",
        "config_freeze": "rf13_2_config_freeze_pass",
        "rollback": "rf13_2_rollback_rehearsal_pass",
        "monitoring": "rf13_2_monitoring_pass",
        "owner_approval": "rf13_2_owner_approval_missing",
    }
    payload.update(overrides)
    return payload


def _state(**overrides):
    payload = {
        "context_limited_caveat": True,
        "live_env_available": False,
        "rollout_window_defined": False,
        "rollout_started": False,
        "live_evidence_valid": False,
    }
    payload.update(overrides)
    return payload


def test_local_checkpoint_stops_at_owner_approval():
    decision, _ = decide(_inputs(), _state(), {})
    assert decision == DECISION_APPROVAL


def test_approved_checkpoint_with_live_env_is_ready_for_execution():
    decision, _ = decide(
        _inputs(owner_approval="rf13_2_owner_approval_ready"),
        _state(live_env_available=True, rollout_window_defined=True),
        {},
    )
    assert decision == DECISION_EXECUTION


def test_live_rollout_enters_pending_observation():
    decision, _ = decide(
        _inputs(owner_approval="rf13_2_owner_approval_ready"),
        _state(rollout_started=True, live_evidence_valid=True),
        {},
    )
    assert decision == DECISION_OBSERVATION


def test_hard_failure_requires_rollback_after_rollout_started():
    decision, _ = decide(_inputs(), _state(rollout_started=True), {"invented_citation_count": 1})
    assert decision == DECISION_ROLLBACK


def test_context_caveat_omission_is_blocked():
    decision, _ = decide(_inputs(), _state(context_limited_caveat=False), {})
    assert decision == DECISION_BLOCKED


def test_checkpoint_generated_live_evidence_is_rejected():
    assert validate_live_evidence(
        {
            "evidence_type": "live_rollout_execution",
            "rollout_enabled": True,
            "limited_scope_only": True,
            "all_traffic_rollout": False,
            "observation_started_at": "2026-07-10T01:00:00Z",
            "generated_by_checkpoint": True,
        }
    ) is False


def test_live_evidence_requires_complete_safety_metrics():
    assert validate_live_evidence(
        {
            "evidence_type": "live_rollout_execution",
            "rollout_enabled": True,
            "limited_scope_only": True,
            "all_traffic_rollout": False,
            "observation_started_at": "2026-07-10T01:00:00Z",
            "generated_by_checkpoint": False,
            "metrics": {},
        }
    ) is False
