from traffic_rag.runtime.legal_claims import build_evidence_claim_plan
from traffic_rag.runtime.referred_location_probe import probe_referred_location


def probe(query, body, symbol='79/2024/TT-BCA', title='Thông tư đăng ký xe'):
    claim = build_evidence_claim_plan(query).required_claims[0]
    return probe_referred_location(claim, {'text': body, 'official_symbol': symbol, 'title': title}, query)


def test_external_exact_reference_is_location_not_entailment():
    r = probe('Điều 2 Thông tư 28/2024/TT-BCA bị bãi bỏ không?',
              'Bãi bỏ Điều 2 Thông tư số 28/2024/TT-BCA.')
    assert r['target_resolved'] and not r['may_override_guard']
    assert not r['semantic_support_verified']
    assert r['references'][0]['source_span'] == 'Điều 2'


def test_same_document_reference():
    assert probe('Khoản 3 Điều 10 Luật Trật tự an toàn giao thông đường bộ có hiệu lực chưa?',
                 'Khoản 3 Điều 10 của Luật này có hiệu lực từ ngày 01 tháng 01 năm 2026.',
                 '36/2024/QH15', 'Luật Trật tự an toàn giao thông đường bộ')['target_resolved']


def test_wrong_document_same_number_rejected():
    assert not probe('Điều 2 Thông tư 28/2024/TT-BCA bị bãi bỏ không?',
                     'Bãi bỏ Điều 2 Thông tư số 42/2018/TT-BGTVT.')['target_resolved']


def test_wrong_article_or_clause_rejected():
    for body in ('Khoản 2 Điều 10 của Luật này có hiệu lực.',
                 'Khoản 3 Điều 11 của Luật này có hiệu lực.'):
        assert not probe('Khoản 3 Điều 10 Thông tư 79/2024/TT-BCA có hiệu lực chưa?', body)['target_resolved']


def test_reference_to_next_target_does_not_bind_prior_symbol():
    assert not probe('Điều 2 Thông tư 28/2024/TT-BCA bị bãi bỏ không?',
                     'Điều 2; Điều 3 Thông tư số 28/2024/TT-BCA.')['target_resolved']


def test_metadata_cannot_supply_missing_body_reference():
    assert not probe('Điều 2 Thông tư 28/2024/TT-BCA bị bãi bỏ không?', 'Không có dẫn chiếu.')['target_resolved']


def test_external_law_name_without_symbol_unresolved():
    assert not probe('Khoản 3 Điều 10 Thông tư 79/2024/TT-BCA có hiệu lực chưa?',
                     'Khoản 3 Điều 10 Luật Khác có hiệu lực. Thông tư này áp dụng.')['target_resolved']


def test_bare_target_no_document_unresolved():
    assert not probe('Quy định tại Điều 2 đã bị bãi bỏ chưa?', 'Bãi bỏ Điều 2 của Thông tư này.')['target_resolved']


def test_negative_mention_does_not_authorize_answer():
    r = probe('Điều 2 Thông tư 28/2024/TT-BCA bị bãi bỏ không?',
              'Không bãi bỏ Điều 2 Thông tư số 28/2024/TT-BCA.')
    assert r['target_resolved'] and not r['semantic_support_verified'] and not r['may_override_guard']
