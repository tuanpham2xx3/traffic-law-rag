from traffic_eval.gates.rf13_3_rollback_verification_gate import DECISION_BLOCKED, DECISION_PASS, build_report, decide


def test_rollback_verification_blocks_any_failure():
    assert decide({"kill_switch": True, "safe_route": False}) == DECISION_BLOCKED


def test_rollback_verification_disables_candidate(tmp_path):
    report = build_report(out_dir=tmp_path)
    assert report["decision"] == DECISION_PASS
    assert report["after"]["candidate_assigned"] is False
    assert report["after"]["served_route"] == "bm25_safe_router"
