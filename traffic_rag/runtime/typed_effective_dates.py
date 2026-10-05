"""Bound effective-date facts, not free-text entailment or current validity.

Only a small, explicit statutory grammar is recognized. Facts are keyed by
document identity AND target provision, rather than membership in a year set.
Structured claims are untrusted input. Passing this checker cannot authorize
the rest of an answer. No serving integration or legacy-gate override.
"""
from __future__ import annotations

from datetime import date
import hashlib
import json
import re

VERSION = 'typed-effective-dates-shadow-v1'
DATE = r'ngày\s+(\d{1,2})\s+tháng\s+(\d{1,2})\s+năm\s+(\d{4})'
GENERAL = re.compile(
    r'(?:\d+\.\s*)?Luật này có hiệu lực thi hành từ ' + DATE
    + r'(?:, trừ trường hợp quy định tại khoản (\d+) Điều này)?\.', re.I)
TARGET = re.compile(
    r'(?:\d+\.\s*)?Khoản (\d+) Điều (\d+) của Luật này có hiệu lực thi hành từ '
    + DATE + r'\.', re.I)


def _hash(value):
    # Bound the complete envelope, not just the normative body. Caller-added
    # metadata is pinned but is not allowed unlimited depth/serialization work.
    nodes, characters = 0, 0

    def visit(v, depth=0):
        nonlocal nodes, characters
        nodes += 1
        if depth > 12 or nodes > 5000:
            raise ValueError('source_envelope_budget')
        if isinstance(v, str):
            characters += len(v)
            if characters > 65536:
                raise ValueError('source_envelope_budget')
        elif isinstance(v, dict):
            if len(v) > 500 or any(not isinstance(k, str) for k in v):
                raise ValueError('source_envelope_shape')
            for k, x in v.items():
                visit(k, depth + 1)
                visit(x, depth + 1)
        elif isinstance(v, list):
            if len(v) > 1000:
                raise ValueError('source_envelope_budget')
            for x in v:
                visit(x, depth + 1)
        elif v is not None and type(v) not in (int, float, bool):
            raise ValueError('source_envelope_shape')

    visit(value)
    encoded = json.dumps(value, ensure_ascii=False, sort_keys=True,
                         separators=(',', ':'), allow_nan=False).encode()
    if len(encoded) > 131072:
        raise ValueError('source_envelope_budget')
    return hashlib.sha256(encoded).hexdigest()


def _identity(chunk):
    doc, symbol = chunk.get('doc_id'), chunk.get('official_symbol')
    # Do not infer or merge identities from a fuzzy title or a shared date.
    if not isinstance(doc, str) or not doc or not isinstance(symbol, str) or not symbol:
        return None
    return {'doc_id': doc, 'official_symbol': symbol}


def _date(parts):
    try:
        day, month, year = map(int, parts)
        return date(year, month, day).isoformat()
    except (ValueError, TypeError):
        return None


def extract_date_facts(chunks):
    if not isinstance(chunks, list) or len(chunks) > 64:
        raise ValueError('date_source_budget')
    facts, unresolved, seen = [], [], set()
    for chunk in chunks:
        if not isinstance(chunk, dict):
            raise ValueError('date_source_shape')
        cid = chunk.get('chunk_id')
        if not isinstance(cid, str) or not cid or cid in seen:
            raise ValueError('date_source_identity')
        seen.add(cid)
        source_hash = _hash(chunk)
        text = chunk.get('text')
        ident = _identity(chunk)
        if not isinstance(text, str) or len(text) > 20000 or ident is None:
            unresolved.append({'chunk_id': cid, 'reason': 'source_shape_or_identity'})
            continue
        # Full body recognition prevents consuming a date from another sentence,
        # an amendment quotation, metadata, conditional or a hidden exception.
        body = text.strip()
        path = chunk.get('article_path')
        if path is not None and not isinstance(path, dict):
            unresolved.append({'chunk_id': cid, 'reason': 'governing_path_shape'})
            continue
        path = path or {}
        prefix = re.match(r'^(\d+)\.\s*', body)
        if prefix and str(path.get('clause')) != prefix[1]:
            unresolved.append({'chunk_id': cid, 'reason': 'body_governing_clause_conflict'})
            continue
        match, role, target, exception = None, None, None, None
        general, specific = GENERAL.fullmatch(body), TARGET.fullmatch(body)
        if general:
            match, role, target = general, 'general_start', {'kind': 'whole_document'}
            value = _date(general.group(1, 2, 3))
            if general[4]:
                article = path.get('article')
                if not isinstance(article, str) or not re.fullmatch(r'Điều \d+', article):
                    unresolved.append({'chunk_id': cid, 'reason': 'exception_governing_article_missing'})
                    continue
                exception = {'article': article, 'clause': general[4]}
        elif specific:
            match, role = specific, 'provision_start'
            target = {'kind': 'provision', 'article': specific[2], 'clause': specific[1]}
            value = _date(specific.group(3, 4, 5))
        else:
            if re.search(r'hiệu lực', text, re.I):
                unresolved.append({'chunk_id': cid, 'reason': 'outside_supported_date_grammar'})
            continue
        if value is None:
            unresolved.append({'chunk_id': cid, 'reason': 'invalid_calendar_date'})
            continue
        # Offsets refer to the original body; provenance pins all metadata too.
        start = len(text) - len(text.lstrip())
        facts.append({'document': ident, 'role': role, 'target': target,
                      'date': value, 'exception': exception,
                      'chunk_id': cid, 'source_sha256': source_hash,
                      'source_start': start, 'source_end': start + len(body),
                      'source_quote': body, 'current_validity_verified': False})
    return {'version': VERSION, 'shadow_only': True, 'facts': facts, 'unresolved': unresolved,
            'may_override_guard': False}


def check_date_claims(claims, chunks):
    """Check exact structured roles only; NEVER claim complete prose coverage."""
    if not isinstance(claims, list) or not 1 <= len(claims) <= 32:
        raise ValueError('date_claim_budget')
    inventory = extract_date_facts(chunks)
    fields = {'document', 'role', 'target', 'date', 'exception', 'chunk_id', 'source_sha256'}
    rows = []
    for claim in claims:
        if not isinstance(claim, dict) or set(claim) != fields:
            rows.append({'status': 'unknown', 'reason': 'date_claim_shape'})
            continue
        bound = [f for f in inventory['facts']
                 if f['chunk_id'] == claim['chunk_id'] and f['source_sha256'] == claim['source_sha256']]
        same = [f for f in bound if all(f[k] == claim[k] for k in fields)]
        conflicts = [f for f in inventory['facts'] if same
                     and f['document'] == claim['document'] and f['role'] == claim['role']
                     and f['target'] == claim['target']
                     and (f['date'], f['exception']) != (claim['date'], claim['exception'])]
        rows.append({'status': 'unknown' if conflicts else 'source_relative_consistent' if same else
                     ('inconsistent' if bound else 'unknown'),
                     'reason': 'conflicting_source_records' if conflicts else 'exact_role_bound_match' if same else
                     ('date_target_or_exception_mismatch' if bound else 'unbound_source')})
    return {'version': VERSION, 'shadow_only': True, 'rows': rows, 'unresolved_sources': inventory['unresolved'],
            'complete_answer_coverage_verified': False, 'may_override_guard': False,
            'current_validity_verified': False}


def render_date_source_summary(chunks):
    """Server-built excerpt with no arbitrary model prose and no personalized ruling.

    Requires every general exception to link to the actual governing clause.
    Missing/contradictory/duplicate identities fail closed. This is an optional
    source-summary fallback, NOT a fully answered/effective-today decision.
    """
    inv = extract_date_facts(chunks)
    facts = inv['facts']
    if not facts or inv['unresolved']:
        return {'status': 'unknown', 'reason': 'incomplete_date_inventory'}
    if len({_hash(f['document']) for f in facts}) != 1:
        return {'status': 'unknown', 'reason': 'mixed_document_scope'}
    keys = [(_hash(f['target']), f['role']) for f in facts]
    if len(set(keys)) != len(keys):
        return {'status': 'unknown', 'reason': 'duplicate_or_conflicting_target'}
    by_id = {c['chunk_id']: c for c in chunks}
    for f in facts:
        if f['exception']:
            matches = [s for s in facts if s['role'] == 'provision_start'
                       and (by_id[s['chunk_id']].get('article_path') or {}).get('article') == f['exception']['article']
                       and str((by_id[s['chunk_id']].get('article_path') or {}).get('clause')) == f['exception']['clause']]
            if len(matches) != 1:
                return {'status': 'unknown', 'reason': 'exception_link_unresolved'}
    return {'version': VERSION, 'shadow_only': True, 'status': 'source_excerpt',
            'intro': 'Các đoạn văn bản được truy xuất quy định như sau:',
            'items': [{'quote': f['source_quote'], 'chunk_id': f['chunk_id'],
                       'source_sha256': f['source_sha256']} for f in facts],
            'notice': 'Đây là trích đoạn nguồn; chưa xác minh toàn bộ sửa đổi và hiệu lực tại thời điểm áp dụng.',
            'fully_answered': False, 'may_override_guard': False,
            'current_validity_verified': False}
