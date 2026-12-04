import pytest

from tools.data.all33_slot_review import exact_overlap, old_facts, phrase_windows, similarity


def test_existing_train_with_missing_facts_fails_instead_of_zero_overlap():
    with pytest.raises(ValueError, match="required_facts_missing"):
        old_facts([{"id": "q1"}])


def test_fact_overlap_is_detected_but_is_not_full_coverage_admission():
    fact = {"query_id": "q1", "fact_index": 0, "fact": "Người lái xe phải dừng xe ngay.", "quote": "Người lái xe phải dừng xe ngay."}
    warnings = exact_overlap("Người lái xe phải dừng xe ngay. Sau đó báo cơ quan có thẩm quyền.", [fact])
    assert warnings == [{"query_id": "q1", "fact_index": 0, "kind": "literal_fact_overlap_requires_refinement"}]


def test_numbers_negation_and_legal_letters_are_not_normalized_away():
    assert similarity("điểm d 50", "điểm đ 500") < 1
    fact = {"query_id": "q1", "fact_index": 0, "fact": "Cơ quan không được thu lệ phí.", "quote": "Cơ quan không được thu lệ phí."}
    assert exact_overlap("Cơ quan được thu lệ phí.", [fact]) == []


def test_shared_sentence_is_found_inside_longer_evaluation_passage():
    sentence = "Đơn vị đăng kiểm có nghĩa vụ công khai thông tin và niêm yết giá dịch vụ."
    longer = "Khi thu tiền dịch vụ phải sử dụng hóa đơn. " + sentence + " Sau đó nộp thuế theo quy định."
    assert phrase_windows(sentence) & phrase_windows(longer)
