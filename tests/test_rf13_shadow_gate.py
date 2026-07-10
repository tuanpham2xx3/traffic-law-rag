from traffic_eval.gates.rf13_shadow_gate import DECISION_BLOCKED, DECISION_KEEP_SHADOW, DECISION_PASS, decide


def test_rf13_shadow_passes_clean_50_count():
    assert decide({"shadow_request_count": 50}) == DECISION_PASS


def test_rf13_shadow_keeps_shadow_for_low_count():
    assert decide({"shadow_request_count": 49}) == DECISION_KEEP_SHADOW


def test_rf13_shadow_blocks_hard_failure():
    assert decide({"shadow_request_count": 50, "invented_citation_count": 1}) == DECISION_BLOCKED
