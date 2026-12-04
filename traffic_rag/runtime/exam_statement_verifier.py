"""Bounded whole-statement exam proofs, not a free-prose or serving gate.

Only complete recognized statements are supported. Source validity, query
completeness and actual user circumstances are separate from source support.
"""
from __future__ import annotations

import re
import unicodedata

from traffic_rag.runtime.typed_effective_dates import _hash
from traffic_rag.runtime.typed_exam_rules import extract_exam_rule
from traffic_rag.runtime.document_scope_bridge import verify_exam_document_scope

VERSION = 'exam-statement-proof-shadow-v1'


def _norm(value):
    return ' '.join(unicodedata.normalize('NFC', value).split())


def _result(verdict, reason, **extra):
    return {'version': VERSION, 'shadow_only': True, 'verdict': verdict,
            'reason': reason, 'may_override_guard': False,
            'complete_proposition_coverage_verified': verdict == 'passed_source_relative',
            'question_coverage_verified': False, 'current_validity_verified': False,
            'user_circumstances_verified': False, **extra}


def _rules(chunks, scope_chunks=None):
    if not isinstance(chunks, list) or not 1 <= len(chunks) <= 4:
        return None
    try:
        _hash({'chunks': chunks, 'scope_chunks': scope_chunks})
        rules = [extract_exam_rule(c) for c in chunks]
    except (ValueError, TypeError, RecursionError):
        return None
    if any(r.get('status') != 'source_rule' for r in rules):
        return None
    if len({r['chunk_id'] for r in rules}) != len(rules):
        return None
    if len({r['class'] for r in rules}) != len(rules):
        return None
    if len({(r['document']['doc_id'], r['document']['official_symbol']) for r in rules}) != 1:
        return None
    # Identity is authoritative; titles are not used to manufacture aliases.
    if any(not re.fullmatch(r'\d+/\d{4}/TT-[A-Z]+', r['document']['official_symbol']) for r in rules):
        return None
    for chunk, rule in zip(chunks, rules):
        title = chunk.get('title')
        headings = chunk.get('heading_chain', [])
        values = ([title] if isinstance(title, str) else [])
        if isinstance(headings, list) and all(isinstance(h, str) for h in headings):
            values += headings
        purpose_evidence = [v for v in values if re.fullmatch(
            r'(?:Thông tư \d+/\d{4}/TT-[A-Z]+[ .:-]+)?(?:Quy định )?'
            r'kiểm tra kiến thức pháp luật về trật tự, an toàn giao thông đường bộ '
            r'để được phục hồi điểm giấy phép lái xe', _norm(v), re.I)
            and (not re.match(r'Thông tư ', _norm(v), re.I)
                 or re.match(r'Thông tư (\d+/\d{4}/TT-[A-Z]+)', _norm(v), re.I)[1].upper()
                 == rule['document']['official_symbol'].upper())]
        rule['purpose'] = 'points_restoration' if purpose_evidence else None
        rule['purpose_evidence'] = purpose_evidence
    if scope_chunks is not None:
        bridge = verify_exam_document_scope(chunks, scope_chunks)
        verified = (bridge.get('status') == 'verified_source_purpose'
                    and bridge.get('purpose') == 'licence_points_restoration')
        for rule in rules:
            # Supplied scope evidence takes precedence; conflicting/invalid
            # scope cannot be rescued by a descriptive title.
            rule['purpose'] = 'points_restoration' if verified else None
            rule['purpose_evidence'] = bridge.get('scope_sources', []) if verified else []
            rule['document_scope_bridge'] = bridge
    return rules


def _canonical(rule):
    t = rule['threshold']
    purpose = 'phục hồi điểm ' if rule.get('purpose') == 'points_restoration' else 'được trích trong nguồn '
    return (f"Theo Thông tư {rule['document']['official_symbol']}, bài kiểm tra lý thuyết {purpose}hạng {rule['class']} "
            f"có thời gian {rule['duration']['value']} phút, gồm {rule['question_count']} câu hỏi trắc nghiệm, "
            f"mỗi câu {rule['point_per_question']} điểm, trong đó có {rule['fatal_question_count']} câu điểm liệt. "
            f"Kết quả từ {t['numerator']}/{t['denominator']} điểm trở lên là đạt yêu cầu, "
            "nhưng nếu trả lời sai câu điểm liệt thì không đạt yêu cầu.")


# Full question grammar, not substring extraction.
SCENARIO = re.compile(
    r'Nếu đạt (\d+)/(\d+) điểm nhưng sai câu điểm liệt thì có được tính là đạt yêu cầu không\?', re.I)
CLASS_CONTEXT = re.compile(
    r'Tôi đang chuẩn bị tham gia bài kiểm tra lý thuyết phục hồi điểm cho giấy phép lái xe mô tô hạng ([A-Z]\d?)\.', re.I)
THEORY_QUERIES = [
    (re.compile(r'Quy định về thời gian làm bài, số lượng câu hỏi và số điểm tối thiểu để đạt bài thi lý thuyết hạng ([A-Z]\d?)\?', re.I),
     ['duration', 'question_count', 'threshold'], None),
    (re.compile(r'Thời gian và số lượng câu hỏi trong bài kiểm tra lý thuyết hạng ([A-Z]\d?) quy định thế nào\?', re.I),
     ['duration', 'question_count'], None),
    (re.compile(r'Bị trừ hết điểm bằng lái ([A-Z]\d?) thì thi lại lý thuyết mấy phút với bao nhiêu câu z\?', re.I),
     ['duration', 'question_count'], 'Only source-scoped theory timing/count are proved; restoration eligibility and retaking equivalence are not verified.'),
]
RESTORATION_QUERY = re.compile(
    r'Thời gian, số lượng câu hỏi và điểm tối thiểu của bài kiểm tra lý thuyết phục hồi điểm giấy phép lái xe hạng ([A-Z]\d?) là bao nhiêu\?', re.I)
PURPOSE_NOTICE = ('Thông tin dưới đây chỉ mô tả bài kiểm tra lý thuyết trong nguồn được dẫn. '
                  'Chưa xác minh đây là kỳ kiểm tra phục hồi điểm hay sát hạch cấp giấy phép lần đầu; '
                  'không suy ra điều kiện được phục hồi điểm.')


def analyze_exam_question(question, trusted_context, chunks, *, scope_chunks=None):
    """Identify complete explicit-class questions or one conditional scenario.

    Context grammar is an affirmative first-person class reference. Every
    context record must match, and exactly one is allowed; corrections,
    conflicting messages, assistant quotes and negations remain unknown.
    """
    rules = _rules(chunks, scope_chunks)
    if (rules is None or not isinstance(question, str) or len(question) > 4000
            or not isinstance(trusted_context, list) or len(trusted_context) > 8):
        return {'status': 'unknown', 'question_coverage_verified': False}
    try:
        _hash(trusted_context)
    except (ValueError, TypeError, RecursionError):
        return {'status': 'unknown', 'question_coverage_verified': False}
    # Explicit-class full questions need no inference from earlier turns. Do not
    # silently ignore context/corrections when certifying query interpretation.
    if trusted_context == []:
        restoration = RESTORATION_QUERY.fullmatch(_norm(question))
        if restoration:
            matching = [r for r in rules if r['class'] == restoration[1].upper()]
            if len(matching) == 1 and matching[0].get('purpose') == 'points_restoration':
                return {'status': 'theory_rule_question', 'class': restoration[1].upper(),
                        'requested_fields': ['duration', 'question_count', 'threshold'],
                        'scope_notice': None, 'question_coverage_verified': True,
                        'user_circumstances_verified': False, 'query_sha256': _hash(question),
                        'context_sha256': _hash(trusted_context), 'source_sha256': matching[0]['source_sha256'],
                        'current_applicability_verified': False}
            return {'status': 'scoped_source_question', 'question_coverage_verified': False,
                    'scope_notice': PURPOSE_NOTICE}
        for grammar, requested_fields, scope_notice in THEORY_QUERIES:
            m = grammar.fullmatch(_norm(question))
            if not m:
                continue
            matching = [r for r in rules if r['class'] == m[1].upper()]
            if len(matching) != 1:
                return {'status': 'unknown', 'question_coverage_verified': False}
            scope_verified = (matching[0].get('document_scope_bridge', {}).get('status')
                              == 'verified_source_purpose')
            loss_query_covered = bool(scope_notice and scope_verified)
            notice = ('Chỉ mô tả thời gian và số câu của bài kiểm tra phục hồi điểm trong nguồn; '
                      'không kết luận người hỏi đủ điều kiện được phục hồi điểm.') if loss_query_covered else PURPOSE_NOTICE
            return {'status': 'theory_rule_question' if loss_query_covered else 'scoped_source_question', 'class': m[1].upper(),
                    'requested_fields': requested_fields, 'scope_notice': notice,
                    'question_coverage_verified': loss_query_covered, 'user_circumstances_verified': False,
                    'query_sha256': _hash(question), 'context_sha256': _hash(trusted_context),
                    'source_sha256': matching[0]['source_sha256'],
                    'current_applicability_verified': False}
    if len(trusted_context) != 1:
        return {'status': 'unknown', 'question_coverage_verified': False}
    ctx = trusted_context[0]
    if (not isinstance(ctx, dict) or not isinstance(ctx.get('id'), str)
            or not ctx['id'] or ctx['id'] == 'question'
            or not isinstance(ctx.get('text'), str) or len(ctx['text']) > 2000):
        return {'status': 'unknown', 'question_coverage_verified': False}
    if 'role' in ctx and ctx['role'] != 'user':
        return {'status': 'unknown', 'question_coverage_verified': False}
    query = SCENARIO.fullmatch(_norm(question))
    class_match = CLASS_CONTEXT.fullmatch(_norm(ctx['text']))
    if not query or not class_match:
        return {'status': 'unknown', 'question_coverage_verified': False}
    numerator, denominator = map(int, query.groups())
    licence_class = class_match[1].upper()
    matching = [r for r in rules if r['class'] == licence_class]
    if len(matching) != 1 or not 0 <= numerator <= denominator or denominator != matching[0]['threshold']['denominator']:
        return {'status': 'unknown', 'question_coverage_verified': False}
    return {'status': 'conditional_scenario', 'class': licence_class,
            'numerator': numerator, 'denominator': denominator, 'wrong_fatal_question': True,
            'question_coverage_verified': matching[0].get('purpose') == 'points_restoration', 'user_circumstances_verified': False,
            'query_sha256': _hash(question), 'context_sha256': _hash(trusted_context),
            'context_binding': {'id': ctx['id'], 'text': ctx['text'], 'sha256': _hash(ctx)},
            'source_sha256': matching[0]['source_sha256'],
            'source_purpose_verified': matching[0].get('purpose') == 'points_restoration',
            'scope_notice': None if matching[0].get('purpose') == 'points_restoration' else PURPOSE_NOTICE}


def _scenario_sentence(scenario):
    return (f"Nếu hạng {scenario['class']} đạt {scenario['numerator']}/{scenario['denominator']} điểm "
            "nhưng sai câu điểm liệt thì không đạt yêu cầu.")


# Complete source-rule paraphrases observed in development drafts. Numeric
# captures are role checked; no discarded tail or keyword-only acceptance.
RULE_PARAPHRASES = [re.compile(pattern, re.I) for pattern in (
    r'Người dự kiểm tra có giấy phép lái xe hạng ([A-Z]\d?) làm bài kiểm tra lý thuyết kiến thức pháp luật trong thời gian (\d+) phút\. '
    r'Kết cấu bài kiểm tra gồm (\d+) câu hỏi trắc nghiệm, mỗi câu hỏi được tính (\d+) điểm, trong đó có (\d+) câu hỏi được tính là điểm liệt\. '
    r'Kết quả đạt yêu cầu là từ (\d+)/(\d+) điểm trở lên, nhưng nếu trả lời sai câu hỏi điểm liệt thì bị coi là không đạt yêu cầu dù đạt từ (\d+)/(\d+) điểm trở lên\.',
    r'Theo quy định, người dự kiểm tra có giấy phép lái xe hạng ([A-Z]\d?) thực hiện bài kiểm tra lý thuyết trong thời gian (\d+) phút\. '
    r'Kết cấu bài kiểm tra gồm (\d+) câu hỏi trắc nghiệm, mỗi câu hỏi được tính (\d+) điểm và trong đó có (\d+) câu hỏi được tính là điểm liệt\. '
    r'Kết quả kiểm tra đạt yêu cầu khi đạt từ (\d+)/(\d+) điểm trở lên\. '
    r'Trường hợp đạt kết quả từ (\d+)/(\d+) điểm trở lên nhưng trả lời sai vào câu hỏi được tính là điểm liệt thì không đạt yêu cầu\.',
)]
FATAL_PARAPHRASE = re.compile(
    r'Trường hợp đạt (\d+)/(\d+) điểm nhưng trả lời sai câu hỏi được tính là điểm liệt thì không được tính là đạt yêu cầu\. '
    r'Đối với người dự kiểm tra có giấy phép lái xe hạng ([A-Z]\d?), kết quả từ (\d+)/(\d+) điểm trở lên là đạt yêu cầu, '
    r'tuy nhiên trường hợp kết quả từ (\d+)/(\d+) điểm trở lên nhưng trả lời sai vào câu hỏi được tính là điểm liệt thì không đạt yêu cầu\.', re.I)


def verify_exam_statement(answer, chunks, *, question='', trusted_context=None, scope_chunks=None):
    rules = _rules(chunks, scope_chunks)
    if rules is None or not isinstance(answer, str) or not 1 <= len(answer) <= 8000:
        return _result('unknown', 'invalid_or_unsupported_source_or_answer')
    if not isinstance(question, str) or len(question) > 4000:
        return _result('unknown', 'invalid_question')
    context = [] if trusted_context is None else trusted_context
    if not isinstance(context, list) or len(context) > 8:
        return _result('unknown', 'invalid_context')
    try:
        input_sha = _hash({'answer': answer, 'question': question, 'context': context, 'chunks': chunks,
                          'scope_chunks': scope_chunks})
    except (ValueError, TypeError, RecursionError):
        return _result('unknown', 'invalid_input_envelope')
    text = _norm(answer)
    canonical = ' '.join(_canonical(r) for r in rules)
    scenario = analyze_exam_question(question, context, chunks, scope_chunks=scope_chunks)
    extras = {'input_sha256': input_sha, 'facts': rules, 'answer_sha256': _hash(answer),
              'document_scope_bridge': rules[0].get('document_scope_bridge')}
    if text == canonical:
        covered = scenario['status'] == 'theory_rule_question'
        return _result('passed_source_relative', 'complete_general_rule',
                       interpretation=scenario, question_coverage_verified=covered, **extras)
    if scenario['status'] == 'conditional_scenario' and text == _scenario_sentence(scenario) + ' ' + canonical:
        return _result('passed_source_relative', 'complete_conditional_scenario_and_rule',
                       interpretation=scenario, question_coverage_verified=scenario['question_coverage_verified'], **extras)
    if len(rules) != 1:
        return _result('unknown', 'outside_supported_complete_statement_grammar')
    r = rules[0]
    t = r['threshold']
    for grammar in RULE_PARAPHRASES:
        m = grammar.fullmatch(text)
        if m:
            values = (m[1].upper(), *map(int, m.groups()[1:]))
            expected = (r['class'], r['duration']['value'], r['question_count'],
                        r['point_per_question'], r['fatal_question_count'],
                        t['numerator'], t['denominator'], t['numerator'], t['denominator'])
            return _result('passed_source_relative' if values == expected else 'rejected',
                           'complete_rule_role_comparison', interpretation=scenario,
                           question_coverage_verified=values == expected and scenario['status'] == 'theory_rule_question', **extras)
    m = FATAL_PARAPHRASE.fullmatch(text)
    if m:
        if scenario['status'] != 'conditional_scenario':
            return _result('unknown', 'unverified_conditional_scenario')
        values = (int(m[1]), int(m[2]), m[3].upper(), *map(int, m.groups()[3:]))
        expected = (scenario['numerator'], scenario['denominator'], scenario['class'],
                    t['numerator'], t['denominator'], t['numerator'], t['denominator'])
        return _result('passed_source_relative' if values == expected else 'rejected',
                       'complete_fatal_scenario_role_comparison', interpretation=scenario,
                       question_coverage_verified=values == expected and scenario['question_coverage_verified'], **extras)
    return _result('unknown', 'outside_supported_complete_statement_grammar')


def render_exam_statement(chunks, *, question='', trusted_context=None, scope_chunks=None):
    """Emit source-scoped branches when class/score is missing; do not assume.

    Every provided chunk must be a recognized rule. This is not proof that all
    statutory classes were retrieved, and branches never certify query coverage.
    """
    rules = _rules(chunks, scope_chunks)
    if rules is None:
        return _result('unknown', 'invalid_or_unsupported_source')
    context = [] if trusted_context is None else trusted_context
    scenario = analyze_exam_question(question, context, chunks, scope_chunks=scope_chunks)
    answer = ' '.join(_canonical(r) for r in rules)
    if scenario['status'] == 'conditional_scenario':
        answer = _scenario_sentence(scenario) + ' ' + answer
    proof = verify_exam_statement(answer, chunks, question=question, trusted_context=context, scope_chunks=scope_chunks)
    if proof['verdict'] != 'passed_source_relative':
        return proof
    bridge = rules[0].get('document_scope_bridge', {})
    purpose_citations = ([s['chunk_id'] for s in bridge['scope_sources']]
                         if bridge.get('status') == 'verified_source_purpose' else [])
    return {'version': VERSION, 'shadow_only': True, 'status': 'source_relative_generated_statement',
            'answer': answer, 'citations': [r['chunk_id'] for r in rules] + purpose_citations,
            'source_purpose_citations': purpose_citations, 'proof': proof,
            'question_coverage_verified': proof['question_coverage_verified'],
            'scope_notice': scenario.get('scope_notice'),
            'current_validity_verified': False, 'may_override_guard': False,
            'user_circumstances_verified': False}
