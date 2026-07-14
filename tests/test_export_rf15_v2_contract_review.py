from tools.export_rf15_v2_contract_review import flatten


def test_export_joins_original_fixture_fields_by_id() -> None:
    draft = {
        "id": "case-1", "candidate_source_basis": {"document_ids": ["D"], "chunk_ids": ["C"]},
        "proposed_contract": {"route_contract": {}, "evidence_contract": {}, "outcome_contract": {}},
        "legal_review": {},
    }
    fixture = {
        "id": "case-1", "category": "signal", "query": "original question",
        "expected_outcome": "answer", "expected_policy_reason": "reviewed",
    }
    exported = flatten(draft, fixture)
    assert exported["category"] == "signal"
    assert exported["query"] == "original question"
    assert exported["expected_outcome"] == "answer"
    assert exported["expected_policy_reason"] == "reviewed"
