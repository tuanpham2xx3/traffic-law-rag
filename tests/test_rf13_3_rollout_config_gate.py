from traffic_eval.gates.rf13_2_config_freeze_gate import execution_config
from traffic_eval.gates.rf13_3_rollout_config_gate import DECISION_APPLIED, DECISION_BLOCKED, DECISION_READY, decide, validate_apply_evidence


def test_config_is_ready_without_live_apply_evidence():
    assert decide({"safe": True}, evidence_present=False, evidence_valid=False) == DECISION_READY


def test_invalid_live_apply_evidence_blocks():
    assert decide({"safe": True}, evidence_present=True, evidence_valid=False) == DECISION_BLOCKED


def test_valid_live_apply_evidence_is_applied():
    evidence = {"evidence_type": "live_config_apply", "applied": True, "limited_scope_only": True, "all_traffic_rollout": False, "rf11_all_traffic": False, "context_limited_caveat": True, "config_fingerprint": "abc", "applied_by": "operator", "applied_at": "2026-07-10T04:00:00Z", "generated_by_checkpoint": False}
    assert validate_apply_evidence(evidence, "abc") is True
    assert decide({"safe": True}, evidence_present=True, evidence_valid=True) == DECISION_APPLIED
    assert execution_config()["TRAFFIC_RAG_ALL_TRAFFIC_ENABLED"] is False
