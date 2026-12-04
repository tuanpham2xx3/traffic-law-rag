"""Bounded shadow repair candidates; never silently approves old model prose.

Called only with server-admitted sources. Legacy output remains available verbatim.
Each repair requires independently recognized full query and complete new source
statement. Repairs and added citations have their own identities and metrics.
"""
from __future__ import annotations

from itertools import combinations
from traffic_rag.runtime import bounded_response_policy_v2 as legacy
from traffic_rag.runtime.evidence_bound_answer import validate_answer
from traffic_rag.runtime.source_excerpt_policy import _preflight
from traffic_rag.runtime.typed_effective_dates import _hash, extract_date_facts
from traffic_rag.runtime.typed_exam_rules import extract_exam_rule
from traffic_rag.runtime.typed_question_coverage import date_question_coverage
from traffic_rag.runtime.exam_statement_verifier import render_exam_statement

VERSION = 'typed-response-repair-shadow-v1'
NOTICE = ('Nội dung trên được đối chiếu với bản nguồn trong corpus. Chưa xác minh toàn bộ '
          'sửa đổi và hiệu lực hiện hành; không tự coi đây là kết luận cho hoàn cảnh riêng của bạn.')


def propose_typed_repair(*, question, trusted_context, chunks, document_aliases=None):
    """One bounded source-relative proposal, no model call or global gate bypass.

    Scans at most20 admitted chunks and at most8 recognized date/exam leaves.
    More than one matching bundle is ambiguous, not best-of selection.
    """
    if not isinstance(chunks, list) or len(chunks) > 20:
        return {'status': 'unknown', 'reason': 'repair_admission_budget'}
    try:
        _hash({'question': question, 'trusted_context': trusted_context, 'chunks': chunks})
        inv = extract_date_facts(chunks)
        date_ids = {f['chunk_id'] for f in inv['facts']}
        date_leaves = [c for c in chunks if isinstance(c, dict) and c.get('chunk_id') in date_ids]
        exam_leaves = [c for c in chunks if extract_exam_rule(c).get('status') == 'source_rule']
    except (ValueError, TypeError, KeyError, RecursionError):
        return {'status': 'unknown', 'reason': 'repair_input_contract'}
    if len(date_leaves) + len(exam_leaves) > 8:
        return {'status': 'unknown', 'reason': 'repair_candidate_budget'}
    candidates = []
    for pair in combinations(date_leaves, 2):
        r = date_question_coverage(question=question, chunks=list(pair), trusted_context=trusted_context,
                                   document_aliases=document_aliases)
        if r.get('status') == 'source_relative_query_covered':
            candidates.append({**r, 'proof_kind': 'date'})
    for c in exam_leaves:
        scopes = [s for s in chunks if isinstance(s, dict)
            and (s.get('doc_id'), s.get('official_symbol')) == (c.get('doc_id'), c.get('official_symbol'))
            and isinstance(s.get('article_path'), dict) and s['article_path'].get('article') == 'Điều 1']
        r = render_exam_statement([c], question=question, trusted_context=trusted_context,
                                   scope_chunks=scopes if scopes else None)
        if (r.get('status') == 'source_relative_generated_statement'
                and r.get('question_coverage_verified') and r['proof']['verdict'] == 'passed_source_relative'):
            candidates.append({**r, 'proof_kind': 'exam'})
    if len(candidates) != 1:
        return {'status': 'unknown', 'reason': 'no_unique_complete_typed_candidate',
                'candidate_count': len(candidates)}
    r = candidates[0]
    return {**r, 'status': 'typed_source_relative_repair', 'version': VERSION,
            'source_scope_sha256': _hash(chunks), 'query_sha256': _hash(question),
            'context_sha256': _hash(trusted_context), 'candidate_sha256': _hash(r),
            'current_validity_verified': False, 'may_override_guard': False}


def compose_response(*, question, trusted_context, chunks, ledger, payload, hard_unit_decisions,
                     document_aliases=None):
    _preflight(chunks, payload, ledger)
    kw = dict(question=question, trusted_context=trusted_context, chunks=chunks,
              ledger=ledger, payload=payload)
    # Fresh check rejects forged/stale server decisions before any repair.
    base = legacy.compose_response(**kw, hard_unit_decisions=hard_unit_decisions)
    draft = validate_answer(payload, question, trusted_context, chunks, ledger)
    known = {d.unit_id for d in hard_unit_decisions}
    repairs, parts = [], []
    # Independently parsing the ENTIRE query (not the model ledger) is the
    # omission gate. A composite supported query may have several model units;
    # the new whole-query answer replaces those units together, not piecemeal.
    repair = None
    if (base['gap_units'] and all(o['kind'] == 'legal' and o['origin_id'] == 'question'
            and o['id'] in known for o in ledger['obligations'])
            and all(u['status'] in ('answered', 'partial') for u in draft['units'])):
            repair = propose_typed_repair(question=question, trusted_context=trusted_context, chunks=chunks,
                                           document_aliases=document_aliases)
            if repair['status'] == 'typed_source_relative_repair':
                original = draft['citations']
                repairs.append({**repair, 'unit_id': 'whole_query',
                    'covered_unit_ids': [u['obligation_id'] for u in draft['units']],
                    'original_text_sha256': _hash(draft['answer']), 'original_citations': original,
                    'added_citations': sorted(set(repair['citations']) - set(original)),
                    'removed_citations': sorted(set(original) - set(repair['citations'])),
                    'original_model_prose_approved': False})
    if repairs:
        parts.append(repairs[0]['answer'])
        if repairs[0].get('scope_notice'):
            parts.append(repairs[0]['scope_notice'])
    if repairs:
        parts.append(NOTICE)
    display = '\n\n'.join(parts) if repairs else base['answer']
    return {'version': VERSION, 'shadow_only': True, 'promoted': False,
        'legacy': base, 'legacy_output_unchanged': True, 'repairs': repairs,
        'repair_attempts': int(repair is not None), 'model_calls': 0,
        'display_answer': display, 'display_sha256': _hash(display),
        'candidate_disposition': 'source_relative_repaired' if repairs else base['disposition'],
        'candidate_citations': repairs[0]['citations'] if repairs else base['citations'],
        'original_model_prose_approved_by_repair': False,
        'question_coverage_verified_for_repairs': bool(repairs),
        'current_validity_verified': False, 'may_override_guard': False,
        'end_session': False}
