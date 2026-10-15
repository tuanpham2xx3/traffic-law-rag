from tools.eval.score_bounded_gold60_live import _legal_unit, _normalise_case


def test_legal_unit_ignores_split_document_and_sequence_suffix():
    assert _legal_unit("LAW-X-P1::dieu_2::khoan_1::0042") == "LAW-X::dieu_2::khoan_1"


def test_temporal_case_uses_reviewed_source_citation():
    case = _normalise_case({
        "id": "temporal_001",
        "required_facts": [{"text": "fact", "supported_by": ["DOC::dieu_1::0001"]}],
        "expected_citation_ids": ["DOC::dieu_1::0001"],
    })
    assert case["answerable"] is True
    assert case["expected_citations"] == ["DOC::dieu_1::0001"]
    assert case["relevant_chunk_ids"] == ["DOC::dieu_1::0001"]


def test_temporal_case_scores_reviewed_quote_not_instructional_prose():
    case = _normalise_case({
        "id": "temporal_023",
        "expected_status": "unknown_applicability",
        "required_facts": [{"text": "source plus benchmark uncertainty", "source_quote": "source quote"}],
        "expected_citation_ids": ["DOC::dieu_1::0001"],
    })
    assert case["required_facts"][0]["text"] == "source quote"
