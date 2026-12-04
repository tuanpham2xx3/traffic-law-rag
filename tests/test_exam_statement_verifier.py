from copy import deepcopy

import pytest

from test_typed_source_roles import exam_chunk
from traffic_rag.runtime.exam_statement_verifier import (
    analyze_exam_question, render_exam_statement, verify_exam_statement,
)

QUESTION = 'Nếu đạt 22/25 điểm nhưng sai câu điểm liệt thì có được tính là đạt yêu cầu không?'
CONTEXT = [{'id': 'turn1', 'text': 'Tôi đang chuẩn bị tham gia bài kiểm tra lý thuyết phục hồi điểm cho giấy phép lái xe mô tô hạng A1.'}]
FATAL = ('Trường hợp đạt 22/25 điểm nhưng trả lời sai câu hỏi được tính là điểm liệt thì không được tính là đạt yêu cầu. '
         'Đối với người dự kiểm tra có giấy phép lái xe hạng A1, kết quả từ 21/25 điểm trở lên là đạt yêu cầu, '
         'tuy nhiên trường hợp kết quả từ 21/25 điểm trở lên nhưng trả lời sai vào câu hỏi được tính là điểm liệt thì không đạt yêu cầu.')


def verify(answer, **kwargs):
    return verify_exam_statement(answer, [exam_chunk()], **kwargs)


def test_general_renderer_proves_every_rule_without_assuming_user_class():
    r = render_exam_statement([exam_chunk()])
    assert r['proof']['verdict'] == 'passed_source_relative'
    assert r['proof']['complete_proposition_coverage_verified']
    assert not r['question_coverage_verified']
    assert not r['may_override_guard'] and not r['current_validity_verified']
    assert not r['user_circumstances_verified']
    assert r['citations'] == ['A1']


def test_conditional_scenario_is_source_bound_not_actual_user_fact():
    r = verify(FATAL, question=QUESTION, trusted_context=CONTEXT)
    assert r['verdict'] == 'passed_source_relative'
    assert not r['question_coverage_verified']
    assert not r['user_circumstances_verified']
    assert r['interpretation']['class'] == 'A1'
    assert r['interpretation']['context_binding']['text'] == CONTEXT[0]['text']
    generated = render_exam_statement([exam_chunk()], question=QUESTION, trusted_context=CONTEXT)
    assert not generated['question_coverage_verified']
    assert generated['answer'].startswith('Nếu hạng A1 đạt 22/25')


@pytest.mark.parametrize('change', ['class', 'duration', 'count', 'weight', 'fatal_count', 'threshold', 'symbol', 'exception', 'extra'])
def test_renderer_statement_mutations_never_pass(change):
    answer = render_exam_statement([exam_chunk()])['answer']
    replacements = {'class': ('hạng A1', 'hạng A2'), 'duration': ('19 phút', '25 phút'),
                    'count': ('25 câu', '19 câu'), 'weight': ('mỗi câu 1 điểm', 'mỗi câu 2 điểm'),
                    'fatal_count': ('1 câu điểm liệt', '2 câu điểm liệt'),
                    'threshold': ('21/25', '22/25'), 'symbol': ('65/2024/TT-BCA', '65/2025/TT-BCA'),
                    'exception': (', nhưng nếu trả lời sai câu điểm liệt thì không đạt yêu cầu', '')}
    if change == 'extra':
        answer += ' Bạn chắc chắn được phục hồi giấy phép ngay.'
    else:
        a, b = replacements[change]
        assert a in answer
        answer = answer.replace(a, b)
    assert verify(answer)['verdict'] != 'passed_source_relative'


@pytest.mark.parametrize('answer', [FATAL.replace('22/25', '23/25'), FATAL.replace('hạng A1', 'hạng A2'),
                                  FATAL.replace('21/25', '22/25'), FATAL + ' Không cần thủ tục khác.',
                                  FATAL.replace('không được tính là đạt', 'được tính là đạt')])
def test_fatal_mutations_fail(answer):
    assert verify(answer, question=QUESTION, trusted_context=CONTEXT)['verdict'] != 'passed_source_relative'


@pytest.mark.parametrize('context', [[], CONTEXT * 2,
    [{'id': 'turn1', 'text': 'Tôi không có giấy phép hạng A1.'}],
    [{'id': 'turn1', 'text': CONTEXT[0]['text'].replace('A1', 'A2')}],
    [{'id': 'turn1', 'text': 'Nếu tôi có hạng A1 thì sao?'}],
    [{'id': 'turn1', 'text': '“' + CONTEXT[0]['text'] + '”'}],
    [{'id': 'question', 'text': CONTEXT[0]['text']}],
    [{'id': 'turn1', 'text': CONTEXT[0]['text'] + ' Không, tôi sửa lại là A2.'}],
])
def test_no_context_guess_or_cherry_pick(context):
    r = verify(FATAL, question=QUESTION, trusted_context=context)
    assert r['verdict'] != 'passed_source_relative'
    generated = render_exam_statement([exam_chunk()], question=QUESTION, trusted_context=context)
    if 'answer' in generated:
        assert not generated['answer'].startswith('Nếu hạng')
        assert not generated['question_coverage_verified']


@pytest.mark.parametrize('question', [QUESTION + ' Tôi phải làm gì nữa?', QUESTION.replace('22/25', '26/25'),
                                     QUESTION.replace('22/25', '22/35'), QUESTION.replace('sai câu', 'không sai câu'),
                                     'Bạn đã nói: ' + QUESTION])
def test_incomplete_or_negated_question_never_verified(question):
    assert not analyze_exam_question(question, CONTEXT, [exam_chunk()])['question_coverage_verified']
    assert verify(FATAL, question=question, trusted_context=CONTEXT)['verdict'] != 'passed_source_relative'


@pytest.mark.parametrize('mutation', ['wrong_doc', 'duplicate', 'extra_body', 'missing_exception', 'oversize', 'bad_type'])
def test_source_envelope_fail_closed(mutation):
    chunks = [exam_chunk()]
    if mutation == 'wrong_doc': chunks[0]['official_symbol'] = ''
    elif mutation == 'duplicate': chunks *= 2
    elif mutation == 'extra_body': chunks[0]['text'] += ' Mọi người đều được phục hồi điểm.'
    elif mutation == 'missing_exception': chunks[0]['text'] = chunks[0]['text'].split('Trường hợp')[0]
    elif mutation == 'oversize': chunks[0]['metadata'] = 'x' * 100000
    else: chunks = [None]
    assert render_exam_statement(chunks)['verdict'] == 'unknown'


def test_metamorphic_rule_not_hardcoded_threshold_class_or_document():
    c = exam_chunk()
    c['text'] = c['text'].replace('A1', 'C2').replace('19 phút', '30 phút').replace('25', '40').replace('21/', '37/')
    c.update(doc_id='TT-OTHER', official_symbol='88/2030/TT-BCA', chunk_id='new')
    r = render_exam_statement([c])
    assert r['proof']['verdict'] == 'passed_source_relative'
    assert 'hạng C2' in r['answer'] and '37/40' in r['answer'] and '30 phút' in r['answer']
    assert not r['question_coverage_verified']


def test_multiple_general_branches_are_not_claimed_complete_corpus():
    a, b = exam_chunk(), deepcopy(exam_chunk())
    b['text'] = b['text'].replace('A1', 'B1').replace('21/25', '23/25')
    b['chunk_id'] = 'B1'
    r = render_exam_statement([a, b])
    assert r['proof']['verdict'] == 'passed_source_relative'
    assert not r['question_coverage_verified']
    assert len(r['citations']) == 2


def test_source_mutation_requires_fresh_proof():
    c = exam_chunk()
    original = render_exam_statement([c])
    c['text'] = c['text'].replace('21/25', '23/25')
    assert verify_exam_statement(original['answer'], [c])['verdict'] != 'passed_source_relative'


def test_cached_complete_paraphrase_is_checked_by_roles():
    text = ('Theo quy định, người dự kiểm tra có giấy phép lái xe hạng A1 thực hiện bài kiểm tra lý thuyết trong thời gian 19 phút. '
            'Kết cấu bài kiểm tra gồm 25 câu hỏi trắc nghiệm, mỗi câu hỏi được tính 01 điểm và trong đó có 01 câu hỏi được tính là điểm liệt. '
            'Kết quả kiểm tra đạt yêu cầu khi đạt từ 21/25 điểm trở lên. Trường hợp đạt kết quả từ 21/25 điểm trở lên '
            'nhưng trả lời sai vào câu hỏi được tính là điểm liệt thì không đạt yêu cầu.')
    assert verify(text)['verdict'] == 'passed_source_relative'
    assert verify(text.replace('19 phút', '25 phút').replace('25 câu', '19 câu'))['verdict'] == 'rejected'


def test_unsupported_c1_source_variant_remains_unknown():
    c = exam_chunk()
    c['text'] = c['text'].replace('A1', 'C1').replace('Kết quả từ', 'Kết quả đạt từ')
    assert render_exam_statement([c])['verdict'] == 'unknown'


@pytest.mark.parametrize('question', [
    'Quy định về thời gian làm bài, số lượng câu hỏi và số điểm tối thiểu để đạt bài thi lý thuyết hạng A1?',
    'Thời gian và số lượng câu hỏi trong bài kiểm tra lý thuyết hạng A1 quy định thế nào?',
    'Bị trừ hết điểm bằng lái A1 thì thi lại lý thuyết mấy phút với bao nhiêu câu z?',
])
def test_explicit_class_rule_question_retains_purpose_ambiguity(question):
    r = render_exam_statement([exam_chunk()], question=question)
    assert not r['question_coverage_verified']
    assert r['proof']['interpretation']['class'] == 'A1'
    assert r['proof']['interpretation']['status'] == 'scoped_source_question'
    assert 'được trích trong nguồn' in r['answer']
    assert r['scope_notice']
    assert not r['current_validity_verified']
    if question.startswith('Bị trừ'):
        assert r['proof']['interpretation']['scope_notice']


@pytest.mark.parametrize('question', [
    'Quy định về thời gian làm bài, số lượng câu hỏi và số điểm tối thiểu để đạt bài thi lý thuyết hạng A2?',
    'Quy định về thời gian làm bài, số lượng câu hỏi và số điểm tối thiểu để đạt bài thi lý thuyết hạng A1? Và lệ phí bao nhiêu?',
    'Thời gian và số lượng câu hỏi trong bài kiểm tra lý thuyết hạng A1 quy định thế nào? Có được phục hồi điểm ngay không?',
])
def test_general_answer_does_not_claim_wrong_class_or_extra_intent_coverage(question):
    r = render_exam_statement([exam_chunk()], question=question)
    assert r['proof']['verdict'] == 'passed_source_relative'
    assert not r['question_coverage_verified']


@pytest.mark.parametrize('field', ['duration', 'count', 'threshold'])
def test_omitted_requested_field_is_not_covered(field):
    q = 'Quy định về thời gian làm bài, số lượng câu hỏi và số điểm tối thiểu để đạt bài thi lý thuyết hạng A1?'
    answer = render_exam_statement([exam_chunk()], question=q)['answer']
    remove = {'duration': 'có thời gian 19 phút, ', 'count': 'gồm 25 câu hỏi trắc nghiệm, ',
              'threshold': 'Kết quả từ 21/25 điểm trở lên là đạt yêu cầu, '}[field]
    assert remove in answer
    r = verify(answer.replace(remove, ''), question=q)
    assert r['verdict'] != 'passed_source_relative'
    assert not r['question_coverage_verified']


def test_explicit_class_query_with_conflicting_context_not_certified():
    q = 'Thời gian và số lượng câu hỏi trong bài kiểm tra lý thuyết hạng A1 quy định thế nào?'
    r = render_exam_statement([exam_chunk()], question=q,
                              trusted_context=[{'id': 'turn1', 'text': 'Tôi muốn hỏi hạng C1.'}])
    assert not r['question_coverage_verified']


@pytest.mark.parametrize('role', ['assistant', 'system', 'tool', None, False, 'USER'])
def test_context_explicit_nonuser_role_is_not_user_evidence(role):
    ctx = deepcopy(CONTEXT)
    ctx[0]['role'] = role
    r = verify(FATAL, question=QUESTION, trusted_context=ctx)
    assert r['verdict'] != 'passed_source_relative'
    assert not r['question_coverage_verified']


def test_context_explicit_user_role_preserves_conditional_interpretation():
    ctx = deepcopy(CONTEXT)
    ctx[0]['role'] = 'user'
    r = verify(FATAL, question=QUESTION, trusted_context=ctx)
    assert r['verdict'] == 'passed_source_relative'
    assert not r['question_coverage_verified']


RESTORATION_QUESTION = 'Thời gian, số lượng câu hỏi và điểm tối thiểu của bài kiểm tra lý thuyết phục hồi điểm giấy phép lái xe hạng A1 là bao nhiêu?'
PURPOSE_TITLE = ('Thông tư 65/2024/TT-BCA - Quy định kiểm tra kiến thức pháp luật về trật tự, '
                 'an toàn giao thông đường bộ để được phục hồi điểm giấy phép lái xe')


def test_explicit_restoration_requires_source_purpose_proof():
    c = exam_chunk()
    unknown = render_exam_statement([c], question=RESTORATION_QUESTION)
    assert not unknown['question_coverage_verified']
    assert unknown['scope_notice']
    c['title'] = PURPOSE_TITLE
    supported = render_exam_statement([c], question=RESTORATION_QUESTION)
    assert supported['question_coverage_verified']
    assert 'lý thuyết phục hồi điểm hạng A1' in supported['answer']
    assert supported['proof']['facts'][0]['purpose_evidence'] == [PURPOSE_TITLE]
    assert not supported['current_validity_verified']


@pytest.mark.parametrize('title', ['Thông tư 65/2024/TT-BCA', PURPOSE_TITLE.replace('65/2024', '88/2030'),
                                'Nếu được phê duyệt: ' + PURPOSE_TITLE,
                                PURPOSE_TITLE.replace('để được phục hồi điểm', 'không phải để được phục hồi điểm')])
def test_ambiguous_or_conflicting_source_purpose_metadata_not_verified(title):
    c = exam_chunk()
    c['title'] = title
    assert not render_exam_statement([c], question=RESTORATION_QUESTION)['question_coverage_verified']


def test_generic_question_not_disambiguated_by_available_restoration_source():
    c = exam_chunk()
    c['title'] = PURPOSE_TITLE
    q = 'Thời gian và số lượng câu hỏi trong bài kiểm tra lý thuyết hạng A1 quy định thế nào?'
    r = render_exam_statement([c], question=q)
    assert not r['question_coverage_verified']
    assert r['scope_notice']


def test_conditional_restoration_purpose_is_legal_source_fact_not_user_claim():
    restoration = exam_chunk()
    restoration['title'] = PURPOSE_TITLE
    initial = deepcopy(restoration)
    initial['title'] = 'Quy định sát hạch cấp giấy phép lái xe lần đầu'
    initial['doc_id'] = 'OTHER'
    initial['official_symbol'] = '88/2030/TT-BCA'
    for c, expected in [(restoration, True), (initial, False), (exam_chunk(), False)]:
        r = verify_exam_statement(FATAL, [c], question=QUESTION, trusted_context=CONTEXT)
        assert r['verdict'] == 'passed_source_relative'
        assert r['question_coverage_verified'] is expected
        assert r['interpretation']['source_purpose_verified'] is expected
        assert not r['user_circumstances_verified']


def scope_chunk():
    return {'chunk_id': 'scope', 'doc_id': 'TT-65', 'official_symbol': '65/2024/TT-BCA',
            'article_path': {'article': 'Điều 1', 'clause': None, 'point': None},
            'text': 'Thông tư này quy định kiểm tra kiến thức pháp luật về trật tự, an toàn giao thông đường bộ '
                    'đối với người có giấy phép lái xe bị trừ hết điểm để được phục hồi điểm giấy phép lái xe.'}


@pytest.mark.parametrize('question,context', [(QUESTION, CONTEXT), (RESTORATION_QUESTION, []),
    ('Bị trừ hết điểm bằng lái A1 thì thi lại lý thuyết mấy phút với bao nhiêu câu z?', [])])
def test_complete_scope_body_joins_rule_and_cites_both(question, context):
    r = render_exam_statement([exam_chunk()], question=question, trusted_context=context,
                              scope_chunks=[scope_chunk()])
    assert r['proof']['verdict'] == 'passed_source_relative'
    assert r['question_coverage_verified']
    assert r['citations'] == ['A1', 'scope']
    assert r['source_purpose_citations'] == ['scope']
    assert r['proof']['document_scope_bridge']['bindings'][0]['scope_chunk_id'] == 'scope'
    assert 'phục hồi điểm hạng A1' in r['answer']
    assert not r['user_circumstances_verified'] and not r['current_validity_verified']


@pytest.mark.parametrize('change', ['identity', 'initial_purpose', 'duplicate', 'unknown_extra', 'wrong_article', 'rule_id_overlap'])
def test_bad_scope_cannot_be_rescued_by_title(change):
    c = exam_chunk()
    c['title'] = PURPOSE_TITLE
    scope = [scope_chunk()]
    if change == 'identity': scope[0]['official_symbol'] = '88/2030/TT-BCA'
    elif change == 'initial_purpose': scope[0]['text'] = 'Thông tư này quy định sát hạch cấp giấy phép lái xe lần đầu.'
    elif change == 'duplicate': scope *= 2
    elif change == 'unknown_extra': scope[0]['text'] += ' Mọi người đều đương nhiên đủ điều kiện.'
    elif change == 'wrong_article': scope[0]['article_path']['article'] = 'Điều 2'
    else: scope[0]['chunk_id'] = 'A1'
    r = render_exam_statement([c], question=QUESTION, trusted_context=CONTEXT, scope_chunks=scope)
    assert not r['question_coverage_verified']
    assert r['source_purpose_citations'] == []
    assert 'phục hồi điểm hạng' not in r['answer']


def test_scope_source_mutation_changes_input_hash_and_requires_fresh_purpose_proof():
    c, scope = exam_chunk(), [scope_chunk()]
    original = render_exam_statement([c], question=QUESTION, trusted_context=CONTEXT, scope_chunks=scope)
    scope[0]['text'] = 'Thông tư này quy định sát hạch cấp giấy phép lái xe lần đầu.'
    checked = verify_exam_statement(original['answer'], [c], question=QUESTION,
                                    trusted_context=CONTEXT, scope_chunks=scope)
    assert checked['verdict'] != 'passed_source_relative'
    fresh = render_exam_statement([c], question=QUESTION, trusted_context=CONTEXT, scope_chunks=scope)
    assert original['proof']['input_sha256'] != fresh['proof']['input_sha256']
    assert not fresh['question_coverage_verified']


def test_general_exam_question_stays_ambiguous_even_with_scope_bridge():
    q = 'Quy định về thời gian làm bài, số lượng câu hỏi và số điểm tối thiểu để đạt bài thi lý thuyết hạng A1?'
    r = render_exam_statement([exam_chunk()], question=q, scope_chunks=[scope_chunk()])
    assert not r['question_coverage_verified']
    assert r['proof']['verdict'] == 'passed_source_relative'
    assert r['source_purpose_citations'] == ['scope']


def test_metamorphic_scope_join_is_not_bound_to_tt65_identifier():
    c, scope = exam_chunk(), scope_chunk()
    for item in [c, scope]:
        item['doc_id'] = 'NEW-DOC'
        item['official_symbol'] = '88/2030/TT-BCA'
    r = render_exam_statement([c], question=RESTORATION_QUESTION, scope_chunks=[scope])
    assert r['question_coverage_verified']
    assert '88/2030/TT-BCA' in r['answer']


def test_scope_envelope_budget_is_bounded_before_proof():
    scope = scope_chunk()
    scope['metadata'] = 'x' * 100000
    assert render_exam_statement([exam_chunk()], scope_chunks=[scope])['verdict'] == 'unknown'
