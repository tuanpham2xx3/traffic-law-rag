from traffic_eval.gates.rf13_3_live_observation_gate import DECISION_FAILED, DECISION_NOT_STARTED, DECISION_PASS, DECISION_PENDING, decide, observation_hours


def test_observation_not_started_without_evidence():
    assert decide(evidence_present=False, evidence_valid=False, hard_failures=[], hours=0, eligible_requests=0) == DECISION_NOT_STARTED


def test_observation_pending_below_minimums():
    assert decide(evidence_present=True, evidence_valid=True, hard_failures=[], hours=12, eligible_requests=99) == DECISION_PENDING


def test_observation_passes_24h_and_100_requests():
    assert observation_hours("2026-07-09T00:00:00Z", "2026-07-10T00:00:00Z") == 24
    assert decide(evidence_present=True, evidence_valid=True, hard_failures=[], hours=24, eligible_requests=100) == DECISION_PASS


def test_observation_fails_hard_metric():
    assert decide(evidence_present=True, evidence_valid=True, hard_failures=["invented_citation_count"], hours=24, eligible_requests=100) == DECISION_FAILED
