from traffic_rag.query_understanding.rf15_audit import audit_branch_result
from traffic_rag.query_understanding.rf15_audit import audit_leaf_provenance
from traffic_rag.query_understanding.rf15_schema import LeafProvenance

def test_branch_audit_rejects_missing_or_not_required_citation_state() -> None:
    report = audit_branch_result({"meta": {"rf15": {"plan_decision": "branch_scenarios", "branch_count": 1, "branches": [{"citations": [], "source_verdict": "not_required", "verifier_pass": False}]}}})
    assert report["passed"] is False
    assert "branch_invalid_source_verdict" in report["issues"]

def test_branch_audit_accepts_isolated_verified_branches() -> None:
    report = audit_branch_result({"meta": {"rf15": {"plan_decision": "branch_scenarios", "branch_count": 2, "branches": [{"citations": ["a"], "source_verdict": "passed", "verifier_pass": True}, {"citations": ["b"], "source_verdict": "passed", "verifier_pass": True}]}}})
    assert report["passed"] is True


def test_branch_audit_rejects_red_light_citation_from_another_vehicle_family() -> None:
    report = audit_branch_result({"meta": {"rf15": {"plan_decision": "branch_scenarios", "branch_count": 1, "branches": [{"scenario_id": "red_light_car", "evidence_profile_id": "traffic_light_car", "citations": ["ND-168-2024::dieu_8::khoan_7::diem_c::0218"], "source_verdict": "passed", "verifier_pass": True}]}}})
    assert report["passed"] is False
    assert "branch_wrong_evidence_profile" in report["issues"]


def test_branch_audit_allows_partial_only_when_verified_branch_is_isolated() -> None:
    report = audit_branch_result({"meta": {"rf15": {"plan_decision": "branch_scenarios", "partial": True, "branch_count": 2, "branches": [{"scenario_id": "speeding_car", "citations": ["car-citation"], "source_verdict": "passed", "verifier_pass": True, "included_in_answer": True}, {"scenario_id": "speeding_motorcycle", "citations": [], "source_verdict": "failed", "verifier_pass": False, "included_in_answer": False}]}}})
    assert report["passed"] is True
    assert report["verified_branch_count"] == 1

def test_leaf_audit_requires_per_issue_retrieval_provenance() -> None:
    good = LeafProvenance("vehicle_car", "issue_1", "query-hash", "trace-1", ("citation-1",), "passed", True)
    bad = LeafProvenance("vehicle_car", "issue_2", "", "", (), "not_required", False)
    report = audit_leaf_provenance((good, bad))
    assert report["passed"] is False
    assert "leaf_missing_retrieval_provenance" in report["issues"]


def test_leaf_audit_rejects_a_wrong_profile_citation() -> None:
    leaf = LeafProvenance("vehicle_car", "issue_1", "query-hash", "trace-1", ("ND-168-2024::dieu_8::khoan_7::diem_c::0218",), "passed", True, "traffic_light_car")
    report = audit_leaf_provenance((leaf,))
    assert report["passed"] is False
    assert "branch_wrong_evidence_profile" in report["issues"]


def test_leaf_audit_rejects_missing_action_evidence_verdict() -> None:
    leaf = LeafProvenance("vehicle_motorcycle", "issue_2", "query-hash", "trace-1", ("ND-168-2024::dieu_7::khoan_3::diem_b::0145",), "passed", True, "over_passenger_motorcycle", "chở quá số người quy định", "failed")
    report = audit_leaf_provenance((leaf,))
    assert report["passed"] is False
    assert "leaf_action_evidence_unverified" in report["issues"]
