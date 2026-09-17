from scripts.repair_gold_risks_9router import validate_repair


def test_valid_repair_has_fact_specific_source():
    raw = {"status": "repaired", "question": "Q?", "expected_answer": "A",
           "required_facts": [{"text": "F", "supported_by": ["a"]}], "expected_citations": ["a"]}
    assert validate_repair({}, raw, [{"chunk_id": "a"}]) is None


def test_repair_rejects_unseen_citation():
    raw = {"status": "repaired", "question": "Q?", "expected_answer": "A",
           "required_facts": [{"text": "F", "supported_by": ["b"]}], "expected_citations": ["b"]}
    assert validate_repair({}, raw, [{"chunk_id": "a"}]) == "missing_or_invalid_citations"
