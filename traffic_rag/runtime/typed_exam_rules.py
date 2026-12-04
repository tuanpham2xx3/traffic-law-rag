"""Exact source grammar plus explicit arithmetic assumptions, shadow only.

The input score is not a statutory threshold. The fatal-question exception is
part of the rule, never discarded. This function does not extract intent, claim
that assumptions describe the user, approve arbitrary prose, or certify current
applicability. Unrecognized rules/classes/denominators remain unknown.
"""
from __future__ import annotations

import re
from traffic_rag.runtime.typed_effective_dates import _hash

VERSION = 'typed-exam-rule-shadow-v1'
RULE = re.compile(
    r'(?:\d+\. Thời gian, kết cấu bài kiểm tra và kết quả kiểm tra lý thuyết kiến thức pháp luật đạt yêu cầu:\s*)?'
    r'(?:[a-zđ]\)\s*)?Người dự kiểm tra có giấy phép lái xe hạng ([A-Z]\d?) '
    r'làm bài kiểm tra trong thời gian (\d+) phút\. Kết cấu bài kiểm tra gồm (\d+) câu hỏi trắc nghiệm, '
    r'mỗi câu hỏi được tính (\d+) điểm, trong đó có (\d+) câu hỏi được tính là điểm liệt\. '
    r'Kết quả từ (\d+)/(\d+) điểm trở lên là đạt yêu cầu\. '
    r'Trường hợp kết quả từ (\d+)/(\d+) điểm trở lên nhưng trả lời sai vào câu hỏi được tính là điểm liệt '
    r'thì không đạt yêu cầu[;.]?', re.I)


def extract_exam_rule(chunk):
    if not isinstance(chunk, dict):
        raise ValueError('exam_source_shape')
    source_hash = _hash(chunk)
    text = chunk.get('text')
    if not isinstance(text, str) or len(text) > 20000:
        return {'status': 'unknown', 'reason': 'exam_source_shape'}
    if not all(isinstance(chunk.get(k), str) and chunk[k]
               for k in ('doc_id', 'official_symbol', 'chunk_id')):
        return {'status': 'unknown', 'reason': 'exam_identity_missing'}
    m = RULE.fullmatch(text.strip())
    if not m:
        return {'status': 'unknown', 'reason': 'outside_supported_exam_grammar'}
    minutes, count, weight, fatal_count, minimum, total, repeated_min, repeated_total = map(int, m.groups()[1:])
    if not (minutes > 0 and count > 0 and weight == 1 and fatal_count == 1
            and 0 < minimum <= total and total == count
            and (minimum, total) == (repeated_min, repeated_total)):
        return {'status': 'unknown', 'reason': 'inconsistent_exam_rule'}
    start = len(text) - len(text.lstrip())
    return {'version': VERSION, 'shadow_only': True, 'status': 'source_rule',
            'document': {'doc_id': chunk['doc_id'], 'official_symbol': chunk['official_symbol']},
            'class': m[1].upper(), 'test_kind': 'theory',
            'duration': {'value': minutes, 'unit': 'minute'},
            'question_count': count, 'point_per_question': weight, 'fatal_question_count': fatal_count,
            'threshold': {'role': 'statutory_minimum', 'unit': 'point',
                          'numerator': minimum, 'denominator': total, 'comparator': 'ge'},
            'exception': {'condition': 'wrong_fatal_question', 'result': 'not_pass'},
            'chunk_id': chunk['chunk_id'], 'source_sha256': source_hash,
            'source_start': start, 'source_end': start + len(text.strip()),
            'source_quote': text.strip(), 'may_override_guard': False,
            'current_validity_verified': False}


def compare_score_under_assumptions(chunk, *, licence_class, numerator, denominator, wrong_fatal_question):
    """Compute from caller assumptions; NOT a validated chat interpretation.

    Re-extract source facts rather than trusting a caller-provided rule object.
    No negative/absent fatal fact is inferred, and bool is not accepted as score.
    """
    rule = extract_exam_rule(chunk)
    if rule['status'] != 'source_rule':
        return rule
    unknown = {'version': VERSION, 'shadow_only': True, 'status': 'unknown',
               'may_override_guard': False, 'user_assumptions_verified': False}
    if (type(numerator) is not int or type(denominator) is not int
            or type(wrong_fatal_question) is not bool
            or not isinstance(licence_class, str)):
        return {**unknown, 'reason': 'missing_or_invalid_scenario'}
    threshold = rule['threshold']
    if licence_class.upper() != rule['class'] or denominator != threshold['denominator']:
        return {**unknown, 'reason': 'class_or_denominator_mismatch'}
    if not 0 <= numerator <= denominator:
        return {**unknown, 'reason': 'invalid_score_range'}
    result = 'not_pass' if wrong_fatal_question or numerator < threshold['numerator'] else 'pass'
    return {'version': VERSION, 'shadow_only': True, 'status': 'calculated_under_assumptions',
            'result': result, 'scenario_score': {'role': 'user_assumption', 'numerator': numerator,
                                               'denominator': denominator, 'unit': 'point'},
            'wrong_fatal_question_assumed': wrong_fatal_question,
            'statutory_threshold': threshold, 'licence_class': rule['class'],
            'source_sha256': rule['source_sha256'], 'chunk_id': rule['chunk_id'],
            'user_assumptions_verified': False, 'complete_answer_coverage_verified': False,
            'current_validity_verified': False, 'may_override_guard': False}
