import pytest
from traffic_rag.query_understanding.legal_evidence_profiles import infer_profile_intent, profile_intent_for_action


@pytest.mark.parametrize('question', [
    'Khi doanh nghiệp giao ô tô tự lái cho khách, điều kiện GPLX nào cần đáp ứng?',
    'Giấy phép lái xe tích hợp phần không thời hạn và có thời hạn bị trừ điểm thế nào?',
    'Tôi có bằng lái ô tô, bằng này còn hiệu lực không?',
    'Không mang giấy phép lái xe khác không có bằng thế nào?',
])
def test_licence_reference_is_not_no_licence_offence(question):
    assert infer_profile_intent(question) is None


@pytest.mark.parametrize('question', ['Lái ô tô không có GPLX phạt mấy?', 'Xe máy chưa có bằng lái bị phạt sao?'])
def test_explicit_no_licence_offence_keeps_profile(question):
    assert infer_profile_intent(question) == 'no_driver_license'


def test_canonical_action_mapping_remains_backwards_compatible():
    assert profile_intent_for_action('giấy phép lái xe') == 'no_driver_license'


def test_reference_anchor_query_adds_no_legal_conditions_or_targets():
    from traffic_rag.runtime.retriever import _reference_anchor_query
    query = _reference_anchor_query('Doanh nghiệp cho thuê xe tự lái, điều kiện GPLX thế nào?')
    assert query == 'cho thue tu lai giay phep lai xe'
    assert 'con diem' not in query
    assert 'ND-' not in query


def test_single_generic_anchor_is_not_a_subquery():
    from traffic_rag.runtime.retriever import _reference_anchor_query
    assert _reference_anchor_query('Xin hỏi giấy phép lái xe?') is None
