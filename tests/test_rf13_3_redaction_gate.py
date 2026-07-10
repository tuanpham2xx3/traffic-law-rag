from traffic_eval.gates.rf13_3_redaction_gate import DECISION_BLOCKED, DECISION_PASS, DECISION_READY, decide


def test_redaction_is_ready_before_live_evidence():
    assert decide(evidence_present=False, scan_passed=True) == DECISION_READY


def test_redaction_passes_live_clean_logs():
    assert decide(evidence_present=True, scan_passed=True) == DECISION_PASS


def test_redaction_violation_blocks():
    assert decide(evidence_present=True, scan_passed=False) == DECISION_BLOCKED
