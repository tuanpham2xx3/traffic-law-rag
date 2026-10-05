"""Complete, narrowly parsed date statements checked against typed source roles.

This proves only recognized source-relative propositions. It does not certify
question coverage, current applicability or permit a serving-gate override.
Unknown prose is not skipped; the ENTIRE answer must fit a supported grammar.
"""
from __future__ import annotations

from datetime import date
import re
import unicodedata

from traffic_rag.runtime.typed_effective_dates import _hash, extract_date_facts, render_date_source_summary

VERSION = 'date-statement-proof-shadow-v1'
D = r'(?P<{p}day>\d{{1,2}}) tháng (?P<{p}month>\d{{1,2}}) năm (?P<{p}year>\d{{4}})'


def _date_pattern(prefix):
    return D.format(p=prefix)


LAW = r'(?P<law>Luật [^.\n]+?)'
SUBJECT = r'khoản (?P<clause>\d+) Điều (?P<article>\d+)'
SPECIFIC = SUBJECT + r' của (?P<target_law>Luật này|Luật [^.\n]+?) có hiệu lực thi hành từ ngày ' + _date_pattern('specific_') + r'\.'
GENERAL = LAW + r' có hiệu lực thi hành từ ngày ' + _date_pattern('general_')
PATTERNS = [
    ('general_and_exception', re.compile(GENERAL + r', ngoại trừ trường hợp có quy định riêng\. '
        r'Đối với quy định riêng, ' + SPECIFIC, re.I)),
    ('later_than_baseline', re.compile(r'Có điều khoản có hiệu lực thi hành muộn hơn ngày '
        + _date_pattern('general_') + r'\. Cụ thể, ' + SPECIFIC, re.I)),
    ('explicit_governing_exception', re.compile(GENERAL
        + r', trừ trường hợp được quy định riêng tại khoản (?P<governing_clause>\d+) Điều (?P<governing_article>\d+) của Luật này\. '
        r'Quy định tại khoản (?P<repeat_clause>\d+) Điều (?P<repeat_article>\d+) không có cùng ngày hiệu lực chung nêu trên\. '
        r'Cụ thể, ' + SPECIFIC, re.I)),
]
CTX_DATE = r'(?:ngày )?(?:(?P<d>\d{1,2})/(?P<m>\d{1,2})/(?P<y>\d{4})|(?P<ld>\d{1,2}) tháng (?P<lm>\d{1,2}) năm (?P<ly>\d{4}))'
CONTEXT = re.compile(LAW + r' có hiệu lực(?: thi hành)? từ ' + CTX_DATE + r'(?: đúng không\?)?\.?', re.I)
LATER_QUERY = re.compile(r'(?:Thế còn|Còn|Có) (?:điều khoản|quy định)(?: nào)? có hiệu lực(?: thi hành)? '
                         r'(?:muộn hơn|sau) (?:ngày này|ngày đó|mốc này) không\?', re.I)


def _norm(text):
    return ' '.join(unicodedata.normalize('NFC', text).casefold().split())


def _parsed_date(match, prefix):
    try:
        return date(int(match[prefix + 'year']), int(match[prefix + 'month']), int(match[prefix + 'day'])).isoformat()
    except ValueError:
        return None


def _unknown(reason):
    return {'version': VERSION, 'shadow_only': True, 'verdict': 'unknown', 'reason': reason,
            'complete_proposition_coverage_verified': False,
            'question_coverage_verified': False, 'current_validity_verified': False,
            'may_override_guard': False}


def verify_date_statement(*, answer, chunks, question='', trusted_context=None):
    if not isinstance(answer, str) or not 1 <= len(answer) <= 8000:
        return _unknown('answer_budget')
    if not isinstance(question, str) or len(question) > 4000:
        return _unknown('question_budget')
    trusted_context = [] if trusted_context is None else trusted_context
    if (not isinstance(trusted_context, list) or len(trusted_context) > 8
            or any(not isinstance(c, dict) or not isinstance(c.get('id'), str)
                   or not isinstance(c.get('text'), str) or len(c['text']) > 2000 for c in trusted_context)):
        return _unknown('context_budget_or_shape')
    if (any(not c['id'] or c['id'] == 'question' for c in trusted_context)
            or len({c['id'] for c in trusted_context}) != len(trusted_context)):
        return _unknown('context_identity')
    try:
        for c in trusted_context:
            _hash(c)
    except (ValueError, TypeError, RecursionError):
        return _unknown('context_envelope_budget')
    if not isinstance(chunks, list) or len(chunks) != 2:
        return _unknown('exact_two_date_sources_required')
    try:
        inv = extract_date_facts(chunks)
        summary = render_date_source_summary(chunks)
    except (ValueError, TypeError, RecursionError):
        return _unknown('source_contract')
    if len(inv['facts']) != 2 or inv['unresolved'] or summary['status'] != 'source_excerpt':
        return _unknown('source_scope_or_exception_link')
    by_role = {f['role']: f for f in inv['facts']}
    if set(by_role) != {'general_start', 'provision_start'}:
        return _unknown('source_roles')
    general, specific = by_role['general_start'], by_role['provision_start']
    if not general['exception']:
        return _unknown('explicit_exception_required')
    symbol = re.fullmatch(r'\d+/(\d{4})/QH\d+', general['document']['official_symbol'])
    titles = {c.get('title') for c in chunks if isinstance(c.get('title'), str)}
    if len(titles) != 1 or not symbol:
        return _unknown('trusted_title_or_symbol_missing')
    title = next(iter(titles))
    suffix = re.search(r' - phần (\d+)$', title, re.I)
    if suffix:
        if not general['document']['doc_id'].endswith('-P' + suffix[1]):
            return _unknown('source_part_identity_conflict')
        title = title[:suffix.start()]
    if not title.startswith('Luật '):
        return _unknown('source_title_shape')
    title_year = re.search(r'(?: năm)? (\d{4})$', title)
    if title_year:
        stem = title[:title_year.start()].rstrip()
        if title_year[1] != symbol[1] or re.search(r'\b\d{4}$', stem):
            return _unknown('title_year_identity_conflict')
        aliases = {_norm(title), _norm(stem), _norm(stem + ' ' + symbol[1])}
    else:
        aliases = {_norm(title), _norm(title + ' ' + symbol[1])}
    text = ' '.join(answer.split())
    matches = [(kind, p.fullmatch(text)) for kind, p in PATTERNS]
    found = [(kind, m) for kind, m in matches if m]
    if len(found) != 1:
        return _unknown('unparsed_or_extra_prose')
    kind, m = found[0]
    problems = []
    if _parsed_date(m, 'general_') != general['date']:
        problems.append('general_date_mismatch')
    if _parsed_date(m, 'specific_') != specific['date']:
        problems.append('provision_date_mismatch')
    if {'kind': 'provision', 'article': m['article'], 'clause': m['clause']} != specific['target']:
        problems.append('target_provision_mismatch')
    if 'law' in m.groupdict() and _norm(m['law']) not in aliases:
        problems.append('document_title_mismatch')
    if _norm(m['target_law']) != 'luật này' and _norm(m['target_law']) not in aliases:
        problems.append('target_document_mismatch')
    if kind == 'explicit_governing_exception':
        if {'article': 'Điều ' + m['governing_article'], 'clause': m['governing_clause']} != general['exception']:
            problems.append('governing_exception_mismatch')
        if (m['repeat_clause'], m['repeat_article']) != (m['clause'], m['article']):
            problems.append('repeated_target_mismatch')
        if general['date'] == specific['date']:
            problems.append('dates_are_not_different')
    context_binding = None
    if kind == 'later_than_baseline':
        if not specific['date'] > general['date']:
            problems.append('exception_not_later')
        # Initial scope: explicit full same-law date references, not arbitrary
        # digit membership. Query/context conflicts and competing context are
        # unknown, even if one date happens to make the comparison true.
        references = []
        if not (LATER_QUERY.fullmatch(' '.join(question.split()))
                or CONTEXT.fullmatch(' '.join(question.split()))):
            return _unknown('relative_question_scope_unparsed')
        for c in [{'id': 'question', 'text': question}, *trusted_context]:
            parsed = CONTEXT.fullmatch(' '.join(c['text'].split()))
            if parsed:
                if _norm(parsed['law']) not in aliases:
                    return _unknown('baseline_other_document')
                try:
                    value = date(int(parsed['y'] or parsed['ly']), int(parsed['m'] or parsed['lm']),
                                 int(parsed['d'] or parsed['ld'])).isoformat()
                except ValueError:
                    return _unknown('invalid_context_date')
                references.append((c, value))
            elif c['id'] != 'question':
                # Do not cherry-pick an affirmative reference from a mixed,
                # negated/corrected/conditional conversation history.
                return _unknown('unparsed_competing_context')
        if len(references) != 1 or references[0][1] != general['date']:
            return _unknown('baseline_missing_ambiguous_or_conflicting')
        c, value = references[0]
        context_binding = {'id': c['id'], 'quote': c['text'], 'sha256': _hash(c),
                           'date': value, 'role': 'user_reference_confirmed_against_general_source'}
    if problems:
        return {**_unknown('typed_statement_contradiction'), 'verdict': 'rejected', 'problems': problems}
    return {'version': VERSION, 'shadow_only': True, 'verdict': 'passed_source_relative',
            'grammar': kind, 'answer_sha256': _hash(answer), 'facts': [general, specific],
            'context_binding': context_binding, 'complete_proposition_coverage_verified': True,
            'question_coverage_verified': False, 'current_validity_verified': False,
            'may_override_guard': False}


def render_date_statement(chunks):
    """Server-rendered source-relative conclusion, then rechecked in full.

    No arbitrary model prose/request plan is accepted here. Query coverage and
    current applicability are separate, so this is NOT an automatic answer API.
    """
    try:
        inventory = extract_date_facts(chunks)
        facts = {f['role']: f for f in inventory['facts']}
        if len(inventory['facts']) != 2 or set(facts) != {'general_start', 'provision_start'}:
            return _unknown('renderer_date_roles')
        title = chunks[0].get('title')
        if not isinstance(title, str):
            return _unknown('renderer_title')
        title = re.sub(r' - phần \d+$', '', title, flags=re.I)
        symbol = re.fullmatch(r'\d+/(\d{4})/QH\d+', facts['general_start']['document']['official_symbol'])
        if not symbol:
            return _unknown('renderer_symbol')
        if not re.search(r'\d{4}$', title):
            title += ' ' + symbol[1]
        def display(value):
            y, m, d = value.split('-')
            return f'{d} tháng {m} năm {y}'
        general, specific = facts['general_start'], facts['provision_start']
        target = specific['target']
        answer = (f'{title} có hiệu lực thi hành từ ngày {display(general["date"])}, '
                  'ngoại trừ trường hợp có quy định riêng. Đối với quy định riêng, '
                  f'khoản {target["clause"]} Điều {target["article"]} của Luật này có hiệu lực thi hành '
                  f'từ ngày {display(specific["date"])}.')
        proof = verify_date_statement(answer=answer, chunks=chunks)
    except (ValueError, TypeError, KeyError, RecursionError):
        return _unknown('renderer_source_contract')
    if proof['verdict'] != 'passed_source_relative':
        return proof
    return {'version': VERSION, 'shadow_only': True, 'status': 'source_relative_generated_statement',
            'answer': answer, 'citations': [f['chunk_id'] for f in inventory['facts']],
            'proof': proof, 'question_coverage_verified': False,
            'current_validity_verified': False, 'may_override_guard': False}
