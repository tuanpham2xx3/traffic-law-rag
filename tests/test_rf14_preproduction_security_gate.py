from traffic_eval.gates.rf14_preproduction_security_gate import DECISION_BLOCKED, DECISION_INCOMPLETE, DECISION_PASS, REQUIRED_EVIDENCE, decide


def _clean_evidence():
    evidence = {name: {"decision": "pass", "hard_failures": []} for name in REQUIRED_EVIDENCE}
    evidence["rotation_live_sandbox"]["decision"] = "rf14_5_security_unblocked_for_preproduction"
    return evidence


def test_rf14_requires_every_evidence_stream():
    decision, reasons = decide({})
    assert decision == DECISION_INCOMPLETE
    assert "missing_evidence:supply_chain" in reasons


def test_rf14_blocks_each_hard_failure():
    evidence = _clean_evidence()
    evidence["llm_rag"]["hard_failures"] = ["invented_citation"]
    assert decide(evidence)[0] == DECISION_BLOCKED


def test_rf14_passes_only_clean_evidence():
    assert decide(_clean_evidence())[0] == DECISION_PASS


def test_rf14_requires_rf14_5_unblock_decision():
    evidence = _clean_evidence()
    evidence["rotation_live_sandbox"]["decision"] = "rf14_5_blocked_rotation_incomplete"
    assert decide(evidence)[0] == DECISION_BLOCKED
