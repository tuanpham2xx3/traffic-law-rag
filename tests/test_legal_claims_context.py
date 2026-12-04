import pytest

from traffic_rag.runtime.legal_claims import build_evidence_claim_plan
from traffic_rag.runtime.legal_candidate_verifier import verify_claim_aware_answer


CONTEXT = 'Công dân Việt Nam làm thủ tục cấp mới đăng ký, biển số cho xe nhập khẩu bằng dịch vụ công trực tuyến toàn trình'
QUESTION = CONTEXT + ' có phải đưa xe đến kiểm tra không, và cần đáp ứng điều kiện gì?'
SOURCE_ID = 'TT-TEST::dieu_1::khoan_1::0001'


def chunk(text):
    return {'chunk_id': SOURCE_ID, 'doc_id': 'TT-TEST',
            'content_hash': 'sha256:fixture',
            'article_path': {'article': 'Điều 1', 'clause': '1'}, 'text': text}


@pytest.mark.parametrize('followup', [
    'cần đáp ứng điều kiện gì', 'phải đáp ứng điều kiện nào',
    'cần thỏa mãn điều kiện gì', 'cần đáp ứng yêu cầu nào',
    'điều kiện nào', 'yeu cau nhu the nao',
])
def test_elliptical_conditions_inherit_only_shared_registration_context(followup):
    plan = build_evidence_claim_plan(CONTEXT + ' có phải đưa xe đến kiểm tra không, và ' + followup + '?')
    assert len(plan.claims) == 2
    second = plan.claims[1]
    assert second.text_span.startswith(CONTEXT)
    assert 'dua xe' not in second.required_phrases
    assert {'dang ky', 'bien so', 'truc tuyen', 'thu tuc'} <= set(second.required_phrases)
    assert {'cong', 'dan', 'viet', 'nhap', 'khau'} <= set(second.normalized_terms)
    assert all(c.claim_type != 'deadline' for c in plan.claims)


def test_registration_paragraph_can_cover_contextual_condition_request():
    source = chunk(CONTEXT + ', chủ xe không phải đưa xe đến kiểm tra; chủ xe sử dụng tài khoản định danh để kê khai hồ sơ.')
    report = verify_claim_aware_answer(
        query=QUESTION,
        answer='Chủ xe không phải đưa xe đến kiểm tra; chủ xe sử dụng tài khoản định danh để kê khai hồ sơ.',
        citations=[SOURCE_ID], admitted_chunks=[source])
    assert report['verdict'] == 'passed'
    assert report['metrics']['covered_claim_count'] == 2


@pytest.mark.parametrize('second', [
    'người thuê ô tô cần đáp ứng điều kiện gì',
    'doanh nghiệp cho thuê xe cần đáp ứng điều kiện gì',
    'chủ xe đổi chứng nhận đăng ký cần đáp ứng điều kiện gì',
    'người lái xe xin cấp GPLX cần đáp ứng điều kiện gì',
])
def test_independent_actor_or_action_is_not_overwritten(second):
    plan = build_evidence_claim_plan(CONTEXT + ' có phải đưa xe đến kiểm tra không, và ' + second + '?')
    assert len(plan.claims) == 2
    assert plan.claims[1].text_span == second
    assert 'truc tuyen' not in plan.claims[1].required_phrases
    assert 'viet' not in plan.claims[1].normalized_terms


def test_other_actor_action_context_is_preserved_without_registration_invention():
    query = 'Doanh nghiệp cho thuê ô tô tự lái có được giao xe không, và cần đáp ứng điều kiện gì?'
    second = build_evidence_claim_plan(query).claims[1]
    assert second.text_span.startswith('Doanh nghiệp cho thuê ô tô tự lái')
    assert 'dang ky' not in second.required_phrases
    assert 'viet' not in second.normalized_terms


@pytest.mark.parametrize('source_text', [
    'Doanh nghiệp cho thuê phương tiện tự lái phải kiểm tra giấy phép lái xe của người thuê.',
    'Người lái xe xin gia hạn giấy phép lái xe phải nộp hồ sơ khám sức khỏe.',
])
def test_unrelated_actor_action_evidence_still_rejected(source_text):
    report = verify_claim_aware_answer(query=QUESTION, answer=source_text,
        citations=[SOURCE_ID], admitted_chunks=[chunk(source_text)])
    assert report['verdict'] == 'rejected'
    assert report['metrics']['uncovered_claim_count'] > 0


@pytest.mark.parametrize('query', [
    'Công dân Việt Nam đăng ký xe trực tuyến',
    'Chu xe Viet Nam lam thu tuc dang ky xe',
])
def test_country_name_is_not_a_deadline(query):
    assert build_evidence_claim_plan(query).claims[0].claim_type != 'deadline'


@pytest.mark.parametrize('query', [
    'Cấp giấy phép trong 03 năm', 'Đăng ký xe trong 30 ngày',
    'Thời hạn cấp đăng ký xe là bao lâu?', 'Mốc đổi đăng ký xe tính từ đâu?',
    'Ngày nào nhận chứng nhận đăng ký xe?', 'Từ ngày nào tính thời hạn đăng ký xe?',
    'Đổi giấy phép sau bao nhiêu tháng?',
])
def test_genuine_deadline_context_retains_classification(query):
    assert build_evidence_claim_plan(query).claims[0].claim_type == 'deadline'


def test_context_inheritance_preserves_numeric_location_and_polarity_checks():
    query = 'Chủ xe theo Điều 9 làm thủ tục đăng ký trong 30 ngày có được nộp hồ sơ không, và cần đáp ứng điều kiện gì?'
    second = build_evidence_claim_plan(query).claims[1]
    assert second.numeric_constraints == ('30 ngay',)
    assert second.legal_location_hints == ('dieu 9',)
    assert second.claim_type == 'deadline'
    source = chunk('Chủ xe làm thủ tục đăng ký và không phải đưa xe đến kiểm tra.')
    report = verify_claim_aware_answer(query=query, answer=source['text'],
        citations=[SOURCE_ID], admitted_chunks=[source])
    assert report['verdict'] == 'rejected'


def test_contextual_claim_still_requires_admitted_citation():
    report = verify_claim_aware_answer(query=QUESTION, answer='Chủ xe kê khai hồ sơ.',
        citations=['UNKNOWN'], admitted_chunks=[chunk(CONTEXT)])
    assert report['verdict'] == 'rejected'
    assert 'legal_candidate_citation_outside_admission' in {x['code'] for x in report['issues']}
