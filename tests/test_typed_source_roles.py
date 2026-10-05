from copy import deepcopy

import pytest

from traffic_rag.runtime.typed_effective_dates import (
    extract_date_facts, check_date_claims, render_date_source_summary,
)
from traffic_rag.runtime.typed_exam_rules import extract_exam_rule, compare_score_under_assumptions


def date_chunks():
    common = {'doc_id': 'LAW-X', 'official_symbol': '36/2024/QH15',
              'effective_date': '2025-01-01', 'heading_chain': ['Điều 88. Hiệu lực thi hành']}
    return [
        {**common, 'chunk_id': 'general', 'article_path': {'article': 'Điều 88', 'clause': '1'},
         'text': '1. Luật này có hiệu lực thi hành từ ngày 01 tháng 01 năm 2025, trừ trường hợp quy định tại khoản 2 Điều này.'},
        {**common, 'chunk_id': 'exception', 'article_path': {'article': 'Điều 88', 'clause': '2'},
         'text': '2. Khoản 3 Điều 10 của Luật này có hiệu lực thi hành từ ngày 01 tháng 01 năm 2026.'},
    ]


def claims(chunks):
    keys = ('document', 'role', 'target', 'date', 'exception', 'chunk_id', 'source_sha256')
    return [{k: f[k] for k in keys} for f in extract_date_facts(chunks)['facts']]


def exam_chunk():
    return {'doc_id': 'TT-65', 'official_symbol': '65/2024/TT-BCA', 'chunk_id': 'A1',
            'text': '3. Thời gian, kết cấu bài kiểm tra và kết quả kiểm tra lý thuyết kiến thức pháp luật đạt yêu cầu:\n\n'
                    'a) Người dự kiểm tra có giấy phép lái xe hạng A1 làm bài kiểm tra trong thời gian 19 phút. '
                    'Kết cấu bài kiểm tra gồm 25 câu hỏi trắc nghiệm, mỗi câu hỏi được tính 01 điểm, '
                    'trong đó có 01 câu hỏi được tính là điểm liệt. Kết quả từ 21/25 điểm trở lên là đạt yêu cầu. '
                    'Trường hợp kết quả từ 21/25 điểm trở lên nhưng trả lời sai vào câu hỏi được tính là điểm liệt '
                    'thì không đạt yêu cầu;'}


def test_date_target_is_not_governing_provision_or_metadata_date():
    src = date_chunks()
    inv = extract_date_facts(src)
    assert inv['facts'][1]['target'] == {'kind': 'provision', 'article': '10', 'clause': '3'}
    assert inv['facts'][1]['date'] == '2026-01-01'
    assert inv['facts'][1]['date'] != src[1]['effective_date']
    assert all(src[i]['text'][f['source_start']:f['source_end']] == f['source_quote']
               for i, f in enumerate(inv['facts']))
    r = check_date_claims(claims(src), src)
    assert all(x['status'] == 'source_relative_consistent' for x in r['rows'])
    assert r['shadow_only'] and not r['may_override_guard']
    assert not r['complete_answer_coverage_verified'] and not r['current_validity_verified']


@pytest.mark.parametrize('mutation', ['swap_dates', 'article', 'clause', 'governing', 'document',
                                     'symbol', 'role', 'erase_exception', 'new_exception'])
def test_date_role_mutations_cannot_match(mutation):
    src = date_chunks()
    proposal = claims(src)
    if mutation == 'swap_dates':
        proposal[0]['date'], proposal[1]['date'] = proposal[1]['date'], proposal[0]['date']
    elif mutation == 'article': proposal[1]['target']['article'] = '11'
    elif mutation == 'clause': proposal[1]['target']['clause'] = '2'
    elif mutation == 'governing': proposal[1]['target'] = {'kind': 'provision', 'article': '88', 'clause': '2'}
    elif mutation == 'document': proposal[1]['document']['doc_id'] = 'LAW-Y'
    elif mutation == 'symbol': proposal[1]['document']['official_symbol'] = '35/2024/QH15'
    elif mutation == 'role': proposal[1]['role'] = 'general_start'
    elif mutation == 'erase_exception': proposal[0]['exception'] = None
    elif mutation == 'new_exception': proposal[0]['exception']['clause'] = '3'
    assert any(r['status'] == 'inconsistent' for r in check_date_claims(proposal, src)['rows'])


@pytest.mark.parametrize('field', ['text', 'heading_chain', 'effective_date', 'article_path'])
def test_stale_date_records_do_not_survive_source_mutation(field):
    src = date_chunks()
    proposal = claims(src)
    src[1][field] = {'article': 'Điều 89', 'clause': '2'} if field == 'article_path' else 'changed'
    assert check_date_claims(proposal, src)['rows'][1]['status'] == 'unknown'


@pytest.mark.parametrize('body', [
    '', '2. Khoản 3 Điều 10 không có hiệu lực thi hành từ ngày 01 tháng 01 năm 2026.',
    'Nếu được phê duyệt, Luật này có hiệu lực thi hành từ ngày 01 tháng 01 năm 2025.',
    '1. Luật này có hiệu lực thi hành từ ngày 31 tháng 02 năm 2025.',
    '1. Luật này có hiệu lực thi hành từ ngày 01 tháng 01 năm 2025. Trừ trường hợp khác.',
    'Sửa thành: “Luật này có hiệu lực thi hành từ ngày 01 tháng 01 năm 2025.”',
])
def test_unsupported_date_grammar_is_not_inferred_from_metadata(body):
    c = date_chunks()[1]
    c['text'] = body
    c['enriched_text'] = 'Khoản 3 Điều 10 có hiệu lực thi hành từ ngày 01 tháng 01 năm 2026.'
    c['validity_note'] = c['enriched_text']
    assert not extract_date_facts([c])['facts']


def test_rendered_excerpt_keeps_both_targets_and_exception():
    src = date_chunks()
    out = render_date_source_summary(src)
    assert out['status'] == 'source_excerpt' and not out['fully_answered']
    assert [x['quote'] for x in out['items']] == [c['text'] for c in src]
    assert not out['may_override_guard']


@pytest.mark.parametrize('mutation', ['missing_exception', 'wrong_governing', 'mixed_doc', 'duplicate'])
def test_incomplete_summary_fails_closed(mutation):
    src = date_chunks()
    if mutation == 'missing_exception': src = src[:1]
    if mutation == 'wrong_governing': src[1]['article_path']['article'] = 'Điều 89'
    if mutation == 'mixed_doc': src[1]['doc_id'] = 'LAW-Y'
    if mutation == 'duplicate':
        src.append(deepcopy(src[1])); src[-1]['chunk_id'] = 'duplicate'
    assert render_date_source_summary(src)['status'] == 'unknown'


def test_structured_date_match_does_not_claim_unparsed_prose_coverage():
    src = date_chunks()
    subset = claims(src)[:1]
    r = check_date_claims(subset, src)
    assert r['rows'][0]['status'] == 'source_relative_consistent'
    assert not r['complete_answer_coverage_verified']
    assert check_date_claims([{'verdict': 'supported'}], src)['rows'][0]['status'] == 'unknown'


def test_duplicate_source_ids_rejected():
    src = date_chunks()
    with pytest.raises(ValueError, match='identity'):
        extract_date_facts([src[0], src[0]])


@pytest.mark.parametrize('prefix', ['3. Khoản', '3.Khoản'])
def test_governing_body_ordinal_cannot_be_overridden_by_metadata(prefix):
    src = date_chunks()
    src[1]['text'] = src[1]['text'].replace('2. Khoản', prefix)
    assert render_date_source_summary(src)['status'] == 'unknown'
    assert extract_date_facts(src)['unresolved'][0]['reason'] == 'body_governing_clause_conflict'


def test_conflicting_fact_inventory_is_unknown_even_if_one_record_matches():
    src = date_chunks()
    proposal = claims(src)
    extra = deepcopy(src[1])
    extra['chunk_id'] = 'conflict'
    extra['text'] = extra['text'].replace('2026', '2027')
    src.append(extra)
    assert check_date_claims(proposal, src)['rows'][1]['reason'] == 'conflicting_source_records'


def test_malformed_source_shapes_fail_deliberately():
    with pytest.raises(ValueError, match='source_shape'):
        extract_date_facts([None])
    src = date_chunks()
    src[1]['article_path'] = 'malformed'
    assert extract_date_facts(src)['unresolved'][0]['reason'] == 'governing_path_shape'


@pytest.mark.parametrize('kind', ['large', 'deep'])
@pytest.mark.parametrize('extractor', ['date', 'exam'])
def test_complete_source_metadata_budget(kind, extractor):
    src = date_chunks()[0] if extractor == 'date' else exam_chunk()
    metadata = 'x' * 65537 if kind == 'large' else 'x'
    if kind == 'deep':
        for _ in range(14): metadata = {'next': metadata}
    src['metadata'] = metadata
    with pytest.raises(ValueError, match='envelope_budget'):
        extract_date_facts([src]) if extractor == 'date' else extract_exam_rule(src)


def test_exam_roles_keep_scope_units_and_exception():
    rule = extract_exam_rule(exam_chunk())
    assert rule['class'] == 'A1'
    assert rule['threshold'] == {'role': 'statutory_minimum', 'unit': 'point',
                                 'numerator': 21, 'denominator': 25, 'comparator': 'ge'}
    assert rule['duration'] == {'value': 19, 'unit': 'minute'}
    assert rule['exception']['result'] == 'not_pass'


@pytest.mark.parametrize(('score', 'fatal', 'result'), [(20, False, 'not_pass'), (21, False, 'pass'),
                                                      (22, True, 'not_pass'), (25, True, 'not_pass')])
def test_scenario_score_does_not_change_statutory_minimum(score, fatal, result):
    out = compare_score_under_assumptions(exam_chunk(), licence_class='A1', numerator=score,
                                        denominator=25, wrong_fatal_question=fatal)
    assert out['result'] == result
    assert out['statutory_threshold']['numerator'] == 21
    assert out['scenario_score']['role'] == 'user_assumption'
    assert not out['user_assumptions_verified'] and not out['may_override_guard']


@pytest.mark.parametrize(('cls', 'num', 'den', 'fatal'), [('B', 22, 25, True), ('A1', 34, 40, True),
    ('A1', 26, 25, False), ('A1', -1, 25, False), ('A1', True, 25, False), ('A1', 22, 25, None)])
def test_unknown_scenario_is_not_personalized_ruling(cls, num, den, fatal):
    out = compare_score_under_assumptions(exam_chunk(), licence_class=cls, numerator=num,
                                        denominator=den, wrong_fatal_question=fatal)
    assert out['status'] == 'unknown' and not out['may_override_guard']


@pytest.mark.parametrize(('old', 'new'), [('trở lên', 'trở xuống'), ('thì không đạt', 'thì đạt'),
                                        ('19 phút', '19 giây'), ('01 điểm', '02 điểm'),
                                        ('Trường hợp kết quả từ 21/25', 'Trường hợp kết quả từ 20/25')])
def test_changed_exam_operator_unit_exception_remains_unknown(old, new):
    src = exam_chunk()
    src['text'] = src['text'].replace(old, new)
    assert extract_exam_rule(src)['status'] == 'unknown'
