"""Source-bound document purpose, not query interpretation or current validity.

The full Article 1 body is recognized; topics, titles and document numbers do
not manufacture purpose. Every supplied scope leaf must be understood. The
join uses complete document identity and pins both original source envelopes.
"""
from __future__ import annotations

import hashlib
import re
import unicodedata

from traffic_rag.runtime.typed_effective_dates import _hash
from traffic_rag.runtime.typed_exam_rules import extract_exam_rule

VERSION = 'document-scope-bridge-shadow-v1'
PURPOSE = 'licence_points_restoration'
SCOPE = re.compile(
    r'(?:#{1,6} Điều 1\. Phạm vi điều chỉnh )?'
    r'Thông tư này quy định kiểm tra kiến thức pháp luật về trật tự, an toàn giao thông đường bộ '
    r'đối với người có giấy phép lái xe bị trừ hết điểm để được phục hồi điểm giấy phép lái xe\.', re.I)


def _unknown(reason):
    return {'version': VERSION, 'status': 'unknown', 'reason': reason,
            'shadow_only': True, 'may_override_guard': False,
            'question_coverage_verified': False, 'current_validity_verified': False}


def verify_exam_document_scope(rule_chunks, scope_chunks):
    """Prove only the same-document purpose of 1..4 recognized theory rules.

    A verified bridge does not establish that the user means restoration rather
    than initial licensing, nor that a later amendment leaves the rules intact.
    One complete scope source is required; extra or conflicting scope sources
    remain unknown rather than being silently ignored.
    """
    if (not isinstance(rule_chunks, list) or not 1 <= len(rule_chunks) <= 4
            or not isinstance(scope_chunks, list) or not 1 <= len(scope_chunks) <= 4):
        return _unknown('source_count_or_shape')
    try:
        _hash({'rule_chunks': rule_chunks, 'scope_chunks': scope_chunks})
        rules = [extract_exam_rule(c) for c in rule_chunks]
    except (ValueError, TypeError, RecursionError):
        return _unknown('source_envelope_or_rule_contract')
    if any(r.get('status') != 'source_rule' for r in rules):
        return _unknown('unrecognized_exam_rule')
    identities = {(r['document']['doc_id'], r['document']['official_symbol']) for r in rules}
    if len(identities) != 1:
        return _unknown('mixed_rule_documents')
    doc_id, symbol = next(iter(identities))
    if not re.fullmatch(r'\d+/\d{4}/TT-[A-Z]+', symbol):
        return _unknown('official_symbol_shape')
    rule_ids = [r['chunk_id'] for r in rules]
    if len(set(rule_ids)) != len(rule_ids) or len({r['class'] for r in rules}) != len(rules):
        return _unknown('duplicate_rule_identity_or_class')
    seen = set(rule_ids)
    provenance = []
    for c in scope_chunks:
        if not isinstance(c, dict):
            return _unknown('scope_source_shape')
        cid, body, path = c.get('chunk_id'), c.get('text'), c.get('article_path')
        if (not isinstance(cid, str) or not cid or cid in seen
                or not isinstance(body, str) or not 1 <= len(body) <= 8000):
            return _unknown('scope_source_identity_or_body')
        seen.add(cid)
        if (c.get('doc_id'), c.get('official_symbol')) != (doc_id, symbol):
            return _unknown('scope_document_mismatch')
        if (not isinstance(path, dict) or path.get('article') != 'Điều 1'
                or any(path.get(k) is not None for k in ('clause', 'point', 'appendix', 'table'))
                or c.get('level', 'article') != 'article'):
            return _unknown('scope_article_locator')
        normalized = ' '.join(unicodedata.normalize('NFC', body).split())
        if not SCOPE.fullmatch(normalized):
            return _unknown('unrecognized_complete_scope_body')
        start = len(body) - len(body.lstrip())
        quote = body.strip()
        provenance.append({'chunk_id': cid, 'source_sha256': _hash(c),
                           'body_sha256': hashlib.sha256(body.encode('utf-8')).hexdigest(),
                           'source_start': start, 'source_end': start + len(quote),
                           'source_quote': quote, 'article_path': dict(path)})
    if len(provenance) != 1:
        return _unknown('ambiguous_scope_sources')
    scope = provenance[0]
    bindings = [{'rule_chunk_id': r['chunk_id'], 'rule_source_sha256': r['source_sha256'],
                 'scope_chunk_id': scope['chunk_id'], 'scope_source_sha256': scope['source_sha256'],
                 'document': dict(r['document']), 'licence_class': r['class'], 'purpose': PURPOSE}
                for r in rules]
    return {'version': VERSION, 'status': 'verified_source_purpose', 'purpose': PURPOSE,
            'document': {'doc_id': doc_id, 'official_symbol': symbol},
            'bindings': bindings, 'scope_sources': provenance,
            'citations': [*rule_ids, scope['chunk_id']],
            'sourcehashes': {**{r['chunk_id']: r['source_sha256'] for r in rules},
                             scope['chunk_id']: scope['source_sha256']},
            'input_sha256': _hash({'rule_chunks': rule_chunks, 'scope_chunks': scope_chunks}),
            'shadow_only': True, 'may_override_guard': False,
            'question_coverage_verified': False, 'user_purpose_verified': False,
            'current_validity_verified': False}
