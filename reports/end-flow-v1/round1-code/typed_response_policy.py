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


def propose_typed_repair(*, question, trusted_context, chunks):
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
        r = date_question_coverage(question=question, chunks=list(pair), trusted_context=trusted_context)
        if r.get('status') == 'source_relative_query_covered':
            candidates.append({**r, 'proof_kind': 'date'})
    for c in exam_leaves:
        r = render_exam_statement([c], question=question, trusted_context=trusted_context)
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


def compose_response(*, question, trusted_context, chunks, ledger, payload, hard_unit_decisions):
    _preflight(chunks, payload, ledger)
    kw = dict(question=question, trusted_context=trusted_context, chunks=chunks,
              ledger=ledger, payload=payload)
    # Fresh check rejects forged/stale server decisions before any repair.
    base = legacy.compose_response(**kw, hard_unit_decisions=hard_unit_decisions)
    draft = validate_answer(payload, question, trusted_context, chunks, ledger)
    known = {d.unit_id for d in hard_unit_decisions}
    repairs, parts = [], []
    # Models can omit query obligations. Only a single full-current-question
    # unit can be repaired with an independent complete-query grammar.
    repair = None
    if len(ledger['obligations']) == 1:
        obligation, unit = ledger['obligations'][0], draft['units'][0]
        if (obligation['id'] in base['gap_units'] and obligation['id'] in known
                and obligation['kind'] == 'legal' and obligation['origin_id'] == 'question'
                and obligation['origin_quote'] == question
                and unit['status'] in ('answered', 'partial')):
            repair = propose_typed_repair(question=question, trusted_context=trusted_context, chunks=chunks)
            if repair['status'] == 'typed_source_relative_repair':
                original = list(dict.fromkeys(b['chunk_id'] for b in unit['bindings']))
                repairs.append({**repair, 'unit_id': obligation['id'],
                    'original_text_sha256': _hash(unit['text']), 'original_citations': original,
                    'added_citations': sorted(set(repair['citations']) - set(original)),
                    'removed_citations': sorted(set(original) - set(repair['citations'])),
                    'original_model_prose_approved': False})
    repaired = {r['unit_id']: r for r in repairs}
    for unit in draft['units']:
        uid = unit['obligation_id']
        if uid in repaired:
            parts.append(repaired[uid]['answer'])
            if repaired[uid].get('scope_notice'):
                parts.append(repaired[uid]['scope_notice'])
        elif uid in base['accepted_units']:
            parts.append(unit['text'])
        else:
            parts.append('Phần này chưa đủ chứng cứ để kết luận. Bạn có thể hỏi tiếp để làm rõ.')
    if repairs:
        parts.append(NOTICE)
    display = '\n\n'.join(parts) if repairs else base['answer']
    return {'version': VERSION, 'shadow_only': True, 'promoted': False,
        'legacy': base, 'legacy_output_unchanged': True, 'repairs': repairs,
        'repair_attempts': int(repair is not None), 'model_calls': 0,
        'display_answer': display, 'display_sha256': _hash(display),
        'candidate_disposition': 'source_relative_repaired' if repairs else base['disposition'],
        'candidate_citations': list(dict.fromkeys([*base['citations'],
            *(cid for r in repairs for cid in r['citations'])])),
        'original_model_prose_approved_by_repair': False,
        'question_coverage_verified_for_repairs': bool(repairs),
        'current_validity_verified': False, 'may_override_guard': False,
        'end_session': False}
