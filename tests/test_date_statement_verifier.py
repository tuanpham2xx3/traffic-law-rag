from copy import deepcopy

import pytest

from test_typed_source_roles import date_chunks
from traffic_rag.runtime.date_statement_verifier import verify_date_statement, render_date_statement


TITLE = 'Luật An toàn đường bộ'
GENERAL = (TITLE + ' 2024 có hiệu lực thi hành từ ngày 01 tháng 01 năm 2025, '
           'ngoại trừ trường hợp có quy định riêng. Đối với quy định riêng, '
           'khoản 3 Điều 10 của Luật này có hiệu lực thi hành từ ngày 01 tháng 01 năm 2026.')
EXPLICIT = (TITLE + ' 2024 có hiệu lực thi hành từ ngày 01 tháng 01 năm 2025, '
            'trừ trường hợp được quy định riêng tại khoản 2 Điều 88 của Luật này. '
            'Quy định tại khoản 3 Điều 10 không có cùng ngày hiệu lực chung nêu trên. '
            'Cụ thể, khoản 3 Điều 10 của ' + TITLE + ' 2024 có hiệu lực thi hành từ ngày 01 tháng 01 năm 2026.')
LATER = ('Có điều khoản có hiệu lực thi hành muộn hơn ngày 01 tháng 01 năm 2025. '
         'Cụ thể, khoản 3 Điều 10 của ' + TITLE + ' 2024 có hiệu lực thi hành từ ngày 01 tháng 01 năm 2026.')
QUESTION = 'Thế còn điều khoản nào có hiệu lực muộn hơn ngày này không?'


def sources():
    chunks = date_chunks()
    for c in chunks: c['title'] = TITLE
    return chunks


def context():
    return [{'id': 'turn1', 'text': TITLE + ' 2024 có hiệu lực từ ngày 01/01/2025 đúng không?'}]


@pytest.mark.parametrize('answer', [GENERAL, EXPLICIT])
def test_complete_date_statements_are_source_relative_proved(answer):
    r = verify_date_statement(answer=answer, chunks=sources())
    assert r['verdict'] == 'passed_source_relative'
    assert r['complete_proposition_coverage_verified']
    assert not r['question_coverage_verified'] and not r['current_validity_verified']
    assert not r['may_override_guard']


def test_relative_reference_is_confirmed_by_source_not_user_fact():
    r = verify_date_statement(answer=LATER, chunks=sources(), question=QUESTION, trusted_context=context())
    assert r['verdict'] == 'passed_source_relative'
    assert r['context_binding']['quote'] == context()[0]['text']
    assert r['context_binding']['role'] == 'user_reference_confirmed_against_general_source'


@pytest.mark.parametrize(('old', 'new'), [
    ('năm 2025', 'năm 2030'), ('năm 2026', 'năm 2025'),
    ('khoản 3 Điều 10', 'khoản 2 Điều 10'), ('khoản 3 Điều 10', 'khoản 3 Điều 11'),
    ('Luật An toàn đường bộ', 'Luật An toàn hàng không'), ('bộ 2024', 'bộ 2023'),
])
def test_role_and_identity_changes_reject(old, new):
    assert verify_date_statement(answer=GENERAL.replace(old, new), chunks=sources())['verdict'] == 'rejected'


def test_swapped_existing_years_reject():
    wrong = GENERAL.replace('2025', 'TEMP').replace('2026', '2025').replace('TEMP', '2026')
    r = verify_date_statement(answer=wrong, chunks=sources())
    assert r['verdict'] == 'rejected'
    assert set(r['problems']) == {'general_date_mismatch', 'provision_date_mismatch'}


@pytest.mark.parametrize('suffix', [' Phạt 5 triệu đồng.', ' Không có ngoại lệ.', ' Còn điều khác nữa.'])
def test_extra_unparsed_prose_is_not_silently_ignored(suffix):
    assert verify_date_statement(answer=GENERAL + suffix, chunks=sources())['verdict'] == 'unknown'


def test_missing_exception_statement_not_approved():
    answer = GENERAL.split(', ngoại trừ')[0] + '.'
    assert verify_date_statement(answer=answer, chunks=sources())['verdict'] == 'unknown'


@pytest.mark.parametrize(('old', 'new'), [('khoản 2 Điều 88', 'khoản 3 Điều 88'),
    ('khoản 2 Điều 88', 'khoản 2 Điều 10'), ('Quy định tại khoản 3', 'Quy định tại khoản 4')])
def test_governing_and_repeated_target_scopes_are_not_fused(old, new):
    assert verify_date_statement(answer=EXPLICIT.replace(old, new), chunks=sources())['verdict'] == 'rejected'


@pytest.mark.parametrize('mutation', ['other_law', 'wrong_date', 'negated', 'conditional', 'quoted', 'corrected', 'duplicate', 'missing'])
def test_context_conflicts_or_unparsed_semantics_remain_unknown(mutation):
    ctx = context()
    if mutation == 'other_law': ctx[0]['text'] = ctx[0]['text'].replace('đường bộ', 'hàng không')
    if mutation == 'wrong_date': ctx[0]['text'] = ctx[0]['text'].replace('2025', '2027')
    if mutation == 'negated': ctx[0]['text'] = ctx[0]['text'].replace('có hiệu lực', 'không có hiệu lực')
    if mutation == 'conditional': ctx[0]['text'] = 'Nếu ' + ctx[0]['text']
    if mutation == 'quoted': ctx[0]['text'] = '“' + ctx[0]['text'] + '”'
    if mutation == 'corrected': ctx[0]['text'] += ' Nhưng ngày này sai.'
    if mutation == 'duplicate': ctx.append({'id': 'turn2', 'text': ctx[0]['text']})
    if mutation == 'missing': ctx = []
    assert verify_date_statement(answer=LATER, chunks=sources(), question=QUESTION, trusted_context=ctx)['verdict'] == 'unknown'


@pytest.mark.parametrize('question', ['Sau 01/01/2027 thì có gì?', 'Luật khác có hiệu lực muộn hơn ngày này không?',
                                     'Sau ngày này và phí đăng kiểm là bao nhiêu?'])
def test_query_context_disagreement_cannot_cherry_pick_old_reference(question):
    r = verify_date_statement(answer=LATER, chunks=sources(), question=question, trusted_context=context())
    assert r['verdict'] == 'unknown'


def test_equal_source_dates_do_not_prove_later_or_different():
    src = sources()
    src[1]['text'] = src[1]['text'].replace('2026', '2025')
    assert verify_date_statement(answer=EXPLICIT.replace('2026', '2025'), chunks=src)['verdict'] == 'rejected'
    assert verify_date_statement(answer=LATER.replace('2026', '2025'), chunks=src,
                                 question=QUESTION, trusted_context=context())['verdict'] == 'rejected'


@pytest.mark.parametrize('mutation', ['missing_source', 'mixed_doc', 'wrong_governing', 'conflicting_titles', 'unverified_part'])
def test_incomplete_or_conflicting_source_scope_unknown(mutation):
    src = sources()
    if mutation == 'missing_source': src = src[:1]
    if mutation == 'mixed_doc': src[1]['doc_id'] = 'OTHER'
    if mutation == 'wrong_governing': src[1]['article_path']['clause'] = '3'
    if mutation == 'conflicting_titles': src[1]['title'] = TITLE + ' khác'
    if mutation == 'unverified_part':
        for c in src: c['title'] += ' - phần 2'
    assert verify_date_statement(answer=GENERAL, chunks=src)['verdict'] == 'unknown'


def test_part_title_needs_matching_document_identity():
    src = sources()
    for c in src: c.update(title=TITLE + ' - phần 2', doc_id='LAW-X-P2')
    assert verify_date_statement(answer=GENERAL, chunks=src)['verdict'] == 'passed_source_relative'


def test_changed_doc_dates_and_targets_are_not_case_hardcoded():
    src = sources()
    answer = EXPLICIT
    for c in src:
        c.update(doc_id='LAW-OTHER', official_symbol='42/2030/QH17', title='Luật Đường thử nghiệm')
        c['text'] = c['text'].replace('2025', '2031').replace('2026', '2032').replace('Điều 10', 'Điều 20')
    answer = answer.replace(TITLE, 'Luật Đường thử nghiệm').replace('2024', '2030').replace('2025', '2031').replace('2026', '2032').replace('Điều 10', 'Điều 20')
    assert verify_date_statement(answer=answer, chunks=src)['verdict'] == 'passed_source_relative'


def test_bad_shapes_and_envelopes_unknown_not_crash():
    assert verify_date_statement(answer=GENERAL, chunks=[None, None])['verdict'] == 'unknown'
    assert verify_date_statement(answer='x' * 8001, chunks=sources())['verdict'] == 'unknown'
    ctx = context()
    ctx[0]['metadata'] = 'x' * 70000
    assert verify_date_statement(answer=LATER, chunks=sources(), question=QUESTION, trusted_context=ctx)['verdict'] == 'unknown'


@pytest.mark.parametrize('suffix', [' 2025', ' 2025 2024', ' 2024 2024'])
def test_title_year_conflict_or_duplicate_cannot_create_alias(suffix):
    src = sources()
    for c in src: c['title'] += suffix
    answer = GENERAL.replace(TITLE + ' 2024', TITLE + suffix)
    assert verify_date_statement(answer=answer, chunks=src)['verdict'] == 'unknown'


def test_existing_matching_title_year_is_not_appended_twice():
    src = sources()
    for c in src: c['title'] += ' 2024'
    assert verify_date_statement(answer=GENERAL, chunks=src)['verdict'] == 'passed_source_relative'
    assert verify_date_statement(answer=GENERAL.replace(TITLE + ' 2024', TITLE + ' 2024 2024'), chunks=src)['verdict'] == 'rejected'


def test_server_renderer_only_returns_fully_checked_statements():
    out = render_date_statement(sources())
    assert out['answer'] == GENERAL
    assert out['proof']['verdict'] == 'passed_source_relative'
    assert not out['may_override_guard'] and not out['question_coverage_verified']


def test_renderer_does_not_publish_invalid_source_identity_statement():
    src = sources()
    for c in src: c['title'] += ' 2025'
    out = render_date_statement(src)
    assert out['verdict'] == 'unknown' and 'answer' not in out
