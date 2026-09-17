from scripts.run_gold_scale_answer_9router import balanced_cases, expand_point_siblings


def test_balanced_cases_round_robins_query_groups():
    rows = [
        {"case_id": "a1", "query_group": "a"},
        {"case_id": "a2", "query_group": "a"},
        {"case_id": "b1", "query_group": "b"},
        {"case_id": "b2", "query_group": "b"},
    ]
    assert [row["case_id"] for row in balanced_cases(rows, 3)] == ["a1", "b1", "a2"]


def test_expand_point_siblings_completes_dominant_clause_without_gold():
    chunks = {
        "a": {"chunk_id": "a", "doc_id": "D", "article_path": {"article": "Điều 1", "clause": "2", "point": "a"}},
        "b": {"chunk_id": "b", "doc_id": "D", "article_path": {"article": "Điều 1", "clause": "2", "point": "b"}},
        "c": {"chunk_id": "c", "doc_id": "D", "article_path": {"article": "Điều 1", "clause": "2", "point": "c"}},
    }
    row = expand_point_siblings(
        {"query_group": "exhaustive_list"}, {"retrieved_citations": ["a", "b"]}, chunks, limit=5,
    )
    assert row["retrieved_citations"] == ["a", "b", "c"]
