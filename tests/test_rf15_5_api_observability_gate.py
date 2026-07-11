from traffic_eval.gates.rf15_5_api_observability_gate import audit_metadata

def test_rf15_metadata_contract_is_safe() -> None:
    assert audit_metadata({"meta":{"rf15":{"plan_decision":"branch_scenarios","branch_count":2,"vague_query_blocked":True}}})["passed"]

def test_rf15_metadata_rejects_raw_query_field() -> None:
    report = audit_metadata({"meta":{"rf15":{"plan_decision":"ask_clarification","branch_count":0,"vague_query_blocked":True,"query":"secret"}}})
    assert report["passed"] is False
