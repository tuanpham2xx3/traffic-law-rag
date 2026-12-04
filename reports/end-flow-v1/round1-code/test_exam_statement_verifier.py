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
    assert r['question_coverage_verified']
    assert not r['user_circumstances_verified']
    assert r['interpretation']['class'] == 'A1'
    assert r['interpretation']['context_binding']['text'] == CONTEXT[0]['text']
    generated = render_exam_statement([exam_chunk()], question=QUESTION, trusted_context=CONTEXT)
    assert generated['question_coverage_verified']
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
def test_explicit_class_rule_question_full_coverage(question):
    r = render_exam_statement([exam_chunk()], question=question)
    assert r['question_coverage_verified']
    assert r['proof']['interpretation']['class'] == 'A1'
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
