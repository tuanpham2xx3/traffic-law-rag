from copy import deepcopy

import pytest

from test_typed_source_roles import exam_chunk
from traffic_rag.runtime.document_scope_bridge import verify_exam_document_scope


BODY = ('## Điều 1. Phạm vi điều chỉnh\n\n'
        'Thông tư này quy định kiểm tra kiến thức pháp luật về trật tự, an toàn giao thông đường bộ '
        'đối với người có giấy phép lái xe bị trừ hết điểm để được phục hồi điểm giấy phép lái xe.')


def scope():
    return {'doc_id': 'TT-65', 'official_symbol': '65/2024/TT-BCA', 'chunk_id': 'scope',
            'text': BODY, 'article_path': {'article': 'Điều 1', 'clause': None, 'point': None},
            'level': 'article', 'page_start': 1, 'page_end': 1,
            'heading_chain': ['Chương I', 'Điều 1. Phạm vi điều chỉnh']}


def check(rule=None, source=None):
    return verify_exam_document_scope([exam_chunk() if rule is None else rule],
                                      [scope() if source is None else source])


def test_full_actual_body_and_same_document_provenance_not_query_approval():
    r = check()
    assert r['status'] == 'verified_source_purpose'
    assert r['purpose'] == 'licence_points_restoration'
    assert r['citations'] == ['A1', 'scope']
    assert r['bindings'][0]['licence_class'] == 'A1'
    assert not r['may_override_guard'] and not r['current_validity_verified']
    assert not r['question_coverage_verified'] and not r['user_purpose_verified']
    p = r['scope_sources'][0]
    assert BODY[p['source_start']:p['source_end']] == p['source_quote']
    assert p['source_quote'] == BODY
    assert set(r['sourcehashes']) == set(r['citations'])


@pytest.mark.parametrize('mutation', ['doc', 'symbol', 'article', 'clause', 'point', 'level',
    'missing_path', 'id', 'identity_duplicate', 'body_type', 'extra_negation', 'reverse_purpose',
    'initial_licensing', 'quoted_body', 'metadata_only', 'scope_oversize', 'metadata_oversize'])
def test_cross_scope_unknown_or_contradictory_source_never_bridged(mutation):
    c = scope()
    if mutation == 'doc': c['doc_id'] = 'OTHER'
    if mutation == 'symbol': c['official_symbol'] = '65/2025/TT-BCA'
    if mutation == 'article': c['article_path']['article'] = 'Điều 2'
    if mutation == 'clause': c['article_path']['clause'] = '1'
    if mutation == 'point': c['article_path']['point'] = 'a'
    if mutation == 'level': c['level'] = 'clause'
    if mutation == 'missing_path': c.pop('article_path')
    if mutation == 'id': c['chunk_id'] = ''
    if mutation == 'identity_duplicate': c['chunk_id'] = 'A1'
    if mutation == 'body_type': c['text'] = None
    if mutation == 'extra_negation': c['text'] += ' Không áp dụng với người bị trừ hết điểm.'
    if mutation == 'reverse_purpose': c['text'] = BODY.replace('để được phục hồi', 'không được phục hồi')
    if mutation == 'initial_licensing': c['text'] = BODY.replace('bị trừ hết điểm để được phục hồi điểm', 'thi sát hạch cấp mới')
    if mutation == 'quoted_body': c['text'] = '“' + BODY + '”'
    if mutation == 'metadata_only': c.update(text='Không có quy định.', topics=['license_points_recovery'], title=BODY)
    if mutation == 'scope_oversize': c['text'] = 'x' * 8001
    if mutation == 'metadata_oversize': c['extra'] = 'x' * 70000
    assert check(source=c)['status'] == 'unknown'


def test_metamorphic_identity_join_not_hardcoded_instrument_or_class():
    a, b = exam_chunk(), scope()
    for c in (a, b): c.update(doc_id='NEW-DOC', official_symbol='88/2030/TT-BCA')
    a['text'] = a['text'].replace('A1', 'C2')
    assert check(a, b)['status'] == 'verified_source_purpose'


def test_all_rule_leaves_have_same_document_and_distinct_classes():
    a, b = exam_chunk(), deepcopy(exam_chunk())
    b.update(chunk_id='B1', text=b['text'].replace('A1', 'B1'))
    r = verify_exam_document_scope([a, b], [scope()])
    assert r['status'] == 'verified_source_purpose' and len(r['bindings']) == 2
    b['doc_id'] = 'OTHER'
    assert verify_exam_document_scope([a, b], [scope()])['status'] == 'unknown'


@pytest.mark.parametrize('sources', [[], [None], [scope(), scope()],
    [scope(), {**scope(), 'chunk_id': 'other'}], [scope()] * 5])
def test_missing_duplicate_extra_or_overbudget_scope_never_cherry_picked(sources):
    assert verify_exam_document_scope([exam_chunk()], sources)['status'] == 'unknown'


@pytest.mark.parametrize('rules', [[], [None], [exam_chunk()] * 2, [exam_chunk()] * 5])
def test_bad_rule_envelopes_unknown(rules):
    assert verify_exam_document_scope(rules, [scope()])['status'] == 'unknown'


def test_entire_metadata_mutation_changes_proof_hash_but_does_not_become_scope_text():
    c = scope()
    before = check(source=c)
    c['heading_chain'] = ['Heading changed']
    after = check(source=c)
    assert before['input_sha256'] != after['input_sha256']
    assert before['scope_sources'][0]['body_sha256'] == after['scope_sources'][0]['body_sha256']
    assert after['scope_sources'][0]['source_quote'] == BODY


def test_optional_body_heading_and_exact_quote_offsets():
    c = scope()
    c['text'] = ' \n' + BODY.split('\n\n')[1] + ' \n'
    r = check(source=c)
    assert r['status'] == 'verified_source_purpose'
    p = r['scope_sources'][0]
    assert c['text'][p['source_start']:p['source_end']] == p['source_quote']
