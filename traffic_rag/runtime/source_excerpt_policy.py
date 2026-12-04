"""Candidate display fallback, not legal-answer authorization.

Trusted server-admitted corpus sources only. Authority is an adapter boundary,
not something established by self-asserted metadata or the hashes below.
Legacy accepted answer/citations/gaps are unchanged. Failed model prose is never
displayed; separately labelled exact source excerpts may be useful meanwhile.
No serving integration. Context persistence/PDF resolution are not certified.
"""
from __future__ import annotations

from traffic_rag.runtime import bounded_response_policy_v2 as legacy
from traffic_rag.runtime.evidence_bound_answer import validate_answer
from traffic_rag.runtime.semantic_coverage import CoverageContractError
from traffic_rag.runtime.typed_effective_dates import _hash, render_date_source_summary
from traffic_rag.runtime.typed_exam_rules import extract_exam_rule

VERSION = 'source-excerpt-display-candidate-v1'
INTRO = 'Trích đoạn nguồn để bạn tham khảo, chưa phải kết luận cho trường hợp riêng của bạn:'
NOTICE = ('Chưa xác minh đầy đủ mức độ phù hợp với câu hỏi, các điều kiện áp dụng, '
          'sửa đổi và hiệu lực tại thời điểm áp dụng. Bạn có thể hỏi tiếp để làm rõ.')
MAX_OUTPUT_SOURCE_CHARS = 8000


def _preflight(chunks, payload, ledger):
    """Bound inputs BEFORE legacy complete-scope hashing or verification."""
    if not isinstance(chunks, list) or len(chunks) > 20:
        raise CoverageContractError('excerpt_admission_budget')
    if (not isinstance(payload, dict) or not isinstance(payload.get('units'), list)
            or len(payload['units']) > 8
            or not isinstance(ledger, dict) or not isinstance(ledger.get('obligations'), list)
            or len(ledger['obligations']) > 8):
        raise CoverageContractError('excerpt_unit_budget')
    envelopes, ids = 0, set()
    for chunk in chunks:
        if not isinstance(chunk, dict) or not isinstance(chunk.get('chunk_id'), str):
            raise CoverageContractError('excerpt_source_shape')
        cid = chunk['chunk_id']
        if not cid or cid in ids:
            raise CoverageContractError('excerpt_source_identity')
        ids.add(cid)
        try:
            _hash(chunk)  # Shared bounded complete-envelope validation.
        except (ValueError, TypeError, RecursionError):
            raise CoverageContractError('excerpt_source_envelope') from None
        headings = chunk.get('heading_chain', [])
        if (not isinstance(headings, list) or len(headings) > 16
                or any(not isinstance(h, str) or len(h) > 2000 for h in headings)):
            raise CoverageContractError('excerpt_heading_budget')
        envelopes += len(chunk.get('text', '')) if isinstance(chunk.get('text'), str) else 0
        envelopes += sum(map(len, headings))
    if envelopes > 100000:
        raise CoverageContractError('excerpt_admission_budget')


def _excerpt_bundle(selected):
    """No binding expansion to convenient unbound admitted sources."""
    date_summary = render_date_source_summary(selected)
    if date_summary['status'] == 'source_excerpt':
        # All selected bodies must be recognized, not ignored unrelated leaves.
        if {x['chunk_id'] for x in date_summary['items']} == {c['chunk_id'] for c in selected}:
            return 'effective_date', date_summary['items']
    if len(selected) == 1:
        rule = extract_exam_rule(selected[0])
        if rule['status'] == 'source_rule':
            return 'theory_exam', [{'quote': rule['source_quote'], 'chunk_id': rule['chunk_id'],
                                   'source_sha256': rule['source_sha256']}]
    return None, []


def compose_response(*, question, trusted_context, chunks, ledger, payload, hard_unit_decisions):
    _preflight(chunks, payload, ledger)
    kwargs = dict(question=question, trusted_context=trusted_context, chunks=chunks,
                  ledger=ledger, payload=payload)
    # Validates fresh real server decisions, including forged/stale check hashes.
    base = legacy.compose_response(**kwargs, hard_unit_decisions=hard_unit_decisions)
    draft = validate_answer(payload, question, trusted_context, chunks, ledger)
    decisions = {d.unit_id: d for d in hard_unit_decisions}
    by_id = {c['chunk_id']: c for c in chunks}
    excerpts, diagnostics, cost, count = [], [], 0, 0
    for unit, obligation in zip(draft['units'], ledger['obligations'], strict=True):
        uid = unit['obligation_id']
        if uid not in base['gap_units']:
            continue
        # Absence of a decision is never a shortcut; contextual obligations need
        # separate interpretation before even selecting a relevant source.
        if (uid not in decisions or decisions[uid].verdict == 'passed'
                or obligation['origin_id'] != 'question'
                or unit['status'] not in ('answered', 'partial') or not unit['bindings']):
            diagnostics.append({'unit_id': uid, 'reason': 'no_eligible_source_fallback'})
            continue
        bound = list(dict.fromkeys(b['chunk_id'] for b in unit['bindings']))
        selected = [by_id[cid] for cid in bound]
        role, items = _excerpt_bundle(selected)
        if not items:
            diagnostics.append({'unit_id': uid, 'reason': 'unsupported_source_grammar_or_scope'})
            continue
        new_cost = sum(len(i['quote']) + sum(map(len, by_id[i['chunk_id']].get('heading_chain', [])))
                       for i in items)
        if count + len(items) > 8 or cost + new_cost > MAX_OUTPUT_SOURCE_CHARS:
            diagnostics.append({'unit_id': uid, 'reason': 'combined_excerpt_budget'})
            continue
        cost += new_cost
        count += len(items)
        for item in items:
            source = by_id[item['chunk_id']]
            body = source['text']
            start = len(body) - len(body.lstrip())
            if body[start:start + len(item['quote'])] != item['quote']:
                raise CoverageContractError('excerpt_body_provenance')
            excerpts.append({**item, 'unit_id': uid, 'role': role, 'renderer_version': VERSION,
                             'source_start': start, 'source_end': start + len(item['quote']),
                             'doc_id': source['doc_id'], 'official_symbol': source['official_symbol'],
                             'heading_chain': list(source.get('heading_chain', [])),
                             'heading_sha256': _hash(source.get('heading_chain', [])),
                             'page_start': source.get('page_start'), 'page_end': source.get('page_end'),
                             'relevance_verified': False, 'current_validity_verified': False,
                             'pdf_resolution_verified': False})
    parts = [{'kind': 'legacy_policy_output', 'text': base['answer']}]
    if excerpts:
        parts.append({'kind': 'server_template', 'template_id': 'excerpt_intro', 'text': INTRO})
        parts.extend({'kind': 'exact_source_excerpt', 'text': x['quote'],
                      'unit_id': x['unit_id'], 'chunk_id': x['chunk_id'],
                      'source_sha256': x['source_sha256']} for x in excerpts)
        parts.append({'kind': 'server_template', 'template_id': 'excerpt_notice', 'text': NOTICE})
    cursor = 0
    for part in parts:
        part.update(start=cursor, end=cursor + len(part['text']))
        cursor += len(part['text']) + 2
    display = '\n\n'.join(p['text'] for p in parts)
    disposition = base['disposition']
    if excerpts:
        disposition = 'partial_with_source_excerpt' if base['accepted_units'] else 'source_excerpt'
    return {**base, 'version': VERSION, 'shadow_only': True,
            'legacy_disposition': base['disposition'], 'disposition': disposition,
            'answer': base['answer'], 'display_answer': display, 'display_parts': parts,
            'display_sha256': legacy.digest(display), 'source_excerpts': excerpts,
            'source_excerpt_citations': list(dict.fromkeys(x['chunk_id'] for x in excerpts)),
            'excerpt_diagnostics': diagnostics,
            'fully_answered': base['disposition'] == 'answered',
            'complete_proposition_coverage_verified': False,
            'source_excerpt_relevance_verified': False, 'current_validity_verified': False,
            'session_persistence_tested': False, 'may_override_guard': False}
