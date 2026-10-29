from tools.data.amendment_authoring_acceptance import audit_rows


def test_rebuilds_quote_and_label_contract_without_trusting_pass_flag():
    rows = [{"id": "q1", "query": "Q", "canonical_family": "D::dieu_1",
             "required_facts": [{"fact": "A", "quote": "A exact"}],
             "candidates": [
                 {"chunk_id": "D::dieu_1::0001", "canonical_family": "D::dieu_1",
                  "label": "positive", "passage": "A exact", "quotes": ["A exact"],
                  "supported_fact_indexes": [0], "verified": True},
                 {"chunk_id": "X::dieu_2::0002", "canonical_family": "X::dieu_2",
                  "label": "negative", "passage": "B", "quotes": [],
                  "supported_fact_indexes": [], "verified": True},
             ]}]
    chunks = {"D::dieu_1::0001": "A exact", "X::dieu_2::0002": "B"}
    result = audit_rows(rows, chunks)
    assert result["issues"] == []


def test_detects_false_positive_quote_and_negative_support():
    rows = [{"id": "q", "query": "Q", "canonical_family": "D::dieu_1",
             "required_facts": [{"fact": "A", "quote": "A"}],
             "candidates": [{"chunk_id": "D::dieu_1::1", "canonical_family": "D::dieu_1",
                             "label": "positive", "passage": "B", "quotes": ["A"],
                             "supported_fact_indexes": [0], "verified": True}]}]
    result = audit_rows(rows, {"D::dieu_1::1": "B"})
    assert "positive_quote_not_in_passage" in result["issues"][0]["reasons"]
