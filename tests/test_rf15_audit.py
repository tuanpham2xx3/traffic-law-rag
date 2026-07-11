from traffic_rag.query_understanding.rf15_audit import audit_branch_result

def test_branch_audit_rejects_missing_or_not_required_citation_state() -> None:
    report = audit_branch_result({"meta": {"rf15": {"plan_decision": "branch_scenarios", "branch_count": 1, "branches": [{"citations": [], "source_verdict": "not_required", "verifier_pass": False}]}}})
    assert report["passed"] is False
    assert "branch_invalid_source_verdict" in report["issues"]

def test_branch_audit_accepts_isolated_verified_branches() -> None:
    report = audit_branch_result({"meta": {"rf15": {"plan_decision": "branch_scenarios", "branch_count": 2, "branches": [{"citations": ["a"], "source_verdict": "passed", "verifier_pass": True}, {"citations": ["b"], "source_verdict": "passed", "verifier_pass": True}]}}})
    assert report["passed"] is True
