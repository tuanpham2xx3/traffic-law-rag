from scripts.audit_gold_corpus_locations import classify_location


def test_location_audit_distinguishes_missing_document_and_granularity():
    corpus = {
        "LAW-A::dieu_1",
        "LAW-A::dieu_2::khoan_1::diem_a",
        "LAW-A::dieu_2::khoan_1::diem_b",
    }
    assert classify_location("LAW-X::dieu_1", corpus)[0] == "document_missing"
    assert classify_location("LAW-A::dieu_1::khoan_3", corpus)[0] == "gold_child_corpus_parent"
    assert classify_location("LAW-A::dieu_2::khoan_1", corpus)[0] == "gold_parent_corpus_descendants"
    assert classify_location("LAW-A::dieu_2::khoan_9", corpus)[0] == "same_article_structure_mismatch"
