from traffic_eval.gates.rf13_2_rollback_rehearsal_gate import DECISION_BLOCKED, DECISION_PASS, build_report, decide


def test_rollback_gate_passes_all_checks():
    assert decide({"kill_switch": True, "safe_route": True}) == DECISION_PASS


def test_rollback_gate_blocks_any_failure():
    assert decide({"kill_switch": True, "safe_route": False}) == DECISION_BLOCKED


def test_rollback_rehearsal_disables_100_percent_candidate(tmp_path):
    report = build_report(out_dir=tmp_path)
    assert report["decision"] == DECISION_PASS
    assert report["before"]["candidate_assigned"] is True
    assert report["after"]["candidate_assigned"] is False
    assert report["after"]["served_route"] == "bm25_safe_router"
