"""Independent complete-query grammar for narrowly typed date statements.

This is not a general natural-language scope router. Unknown queries retain the
legacy flow; model obligations and model votes cannot certify query coverage.
"""
from __future__ import annotations

import re
import unicodedata
from traffic_rag.runtime.typed_effective_dates import _hash, extract_date_facts
from traffic_rag.runtime.date_statement_verifier import (
    LATER_QUERY, render_date_statement, verify_date_statement,
)
from traffic_rag.runtime.pinned_document_aliases import PinnedDocumentAliases

VERSION = 'typed-date-query-coverage-shadow-v1'
LAW = r'(?P<law>Luật .+?)'
TARGET = r'khoản (?P<clause>\d+) Điều (?P<article>\d+)'
PATTERNS = [
    re.compile(r'Thời điểm có hiệu lực chung của ' + LAW + r' và thời điểm riêng của '
        + TARGET + r' quy định ra sao\?', re.I),
    re.compile(LAW + r' có hiệu lực chung từ ngày nào, và quy định tại ' + TARGET
        + r' có cùng ngày hiệu lực không\?', re.I),
    re.compile(r'(?:Theo )?' + LAW + r',? ngày hiệu lực chung và ngày hiệu lực riêng của '
        + TARGET + r' là khi nào\?', re.I),
]


def _norm(text):
    return ' '.join(unicodedata.normalize('NFC', text).casefold().split())


def _unknown(reason):
    return {'version': VERSION, 'shadow_only': True, 'status': 'unknown', 'reason': reason,
        'question_coverage_verified': False, 'current_validity_verified': False,
        'may_override_guard': False}


def date_question_coverage(*, question, chunks, trusted_context=None, document_aliases=None):
    if not isinstance(question, str) or not 1 <= len(question) <= 4000:
        return _unknown('question_budget')
    trusted_context = [] if trusted_context is None else trusted_context
    if (not isinstance(trusted_context, list) or len(trusted_context) > 8
            or any(not isinstance(c, dict) or not isinstance(c.get('id'), str)
                   or not c['id'] or c['id'] == 'question'
                   or not isinstance(c.get('text'), str) or len(c['text']) > 2000
                   for c in trusted_context)
            or len({c['id'] for c in trusted_context}) != len(trusted_context)):
        return _unknown('context_shape_or_identity')
    # Calling the source renderer binds every identity/year/exception link.
    rendered = render_date_statement(chunks)
    if rendered.get('status') != 'source_relative_generated_statement':
        return _unknown('unverified_date_bundle')
    try:
        _hash(trusted_context)
        facts = {f['role']: f for f in extract_date_facts(chunks)['facts']}
        title = chunks[0]['title']
        part = re.search(r' - phần \d+$', title, re.I)
        title = title[:part.start()] if part else title
        year = facts['general_start']['document']['official_symbol'].split('/')[1]
        title = re.sub(r'(?: năm)? \d{4}$', '', title)
        # Initials are NOT a unique document identity. Abbreviations require a
        # separately trusted corpus-wide resolver; admission alone is not one.
        aliases = {_norm(title), _norm(title + ' ' + year), _norm(title + ' năm ' + year)}
    except (ValueError, KeyError, TypeError, RecursionError):
        return _unknown('source_or_context_contract')
    q = ' '.join(question.split())
    resolved = False
    if LATER_QUERY.fullmatch(q):
        general, specific = facts['general_start'], facts['provision_start']
        def display(value):
            y, m, d = value.split('-')
            return f'{d} tháng {m} năm {y}'
        target = specific['target']
        canonical_title = title + ' ' + year
        answer = (f'Có điều khoản có hiệu lực thi hành muộn hơn ngày {display(general["date"])}. '
            f'Cụ thể, khoản {target["clause"]} Điều {target["article"]} của {canonical_title} '
            f'có hiệu lực thi hành từ ngày {display(specific["date"])}.')
        proof = verify_date_statement(answer=answer, chunks=chunks, question=question,
                                      trusted_context=trusted_context)
        if proof['verdict'] != 'passed_source_relative':
            return _unknown('relative_context_or_comparison_unverified')
        intent = 'later_provision_relative_to_confirmed_baseline'
    else:
        # Earlier context does not license extra, unparsed current-turn intents.
        if trusted_context:
            return _unknown('context_not_supported_for_explicit_query')
        matched = [m for p in PATTERNS if (m := p.fullmatch(q))]
        if len(matched) != 1:
            return _unknown('complete_query_not_recognized')
        m = matched[0]
        resolved = (isinstance(document_aliases, PinnedDocumentAliases)
            and document_aliases.resolves(m['law'], chunks[0]['title'],
                facts['general_start']['document']['official_symbol']))
        if _norm(m['law']) not in aliases and not resolved:
            return _unknown('query_other_document_or_edition')
        if {'kind': 'provision', 'article': m['article'], 'clause': m['clause']} != facts['provision_start']['target']:
            return _unknown('query_target_not_covered')
        answer = rendered['answer']
        proof = rendered['proof']
        if PATTERNS[1].fullmatch(q):
            g, s = facts['general_start'], facts['provision_start']
            if g['date'] == s['date']:
                return _unknown('equal_date_comparison_not_supported')
            def display(value):
                y, mo, d = value.split('-')
                return f'{d} tháng {mo} năm {y}'
            target, governing = s['target'], g['exception']
            answer = (f'{title} {year} có hiệu lực thi hành từ ngày {display(g["date"])}, '
                f'trừ trường hợp được quy định riêng tại khoản {governing["clause"]} {governing["article"]} của Luật này. '
                f'Quy định tại khoản {target["clause"]} Điều {target["article"]} không có cùng ngày hiệu lực chung nêu trên. '
                f'Cụ thể, khoản {target["clause"]} Điều {target["article"]} của {title} {year} '
                f'có hiệu lực thi hành từ ngày {display(s["date"])}.')
            proof = verify_date_statement(answer=answer, chunks=chunks, question=question)
            if proof['verdict'] != 'passed_source_relative':
                return _unknown('comparison_proof_failed')
        intent = 'general_and_target_effective_dates'
    return {'version': VERSION, 'shadow_only': True, 'status': 'source_relative_query_covered',
        'intent': intent, 'answer': answer, 'citations': rendered['citations'], 'proof': proof,
        'question_sha256': _hash(question), 'context_sha256': _hash(trusted_context),
        'sources_sha256': _hash(chunks), 'question_coverage_verified': True,
        'alias_registry_sha256': document_aliases.corpus_sha256 if resolved else None,
        'current_validity_verified': False, 'may_override_guard': False}
