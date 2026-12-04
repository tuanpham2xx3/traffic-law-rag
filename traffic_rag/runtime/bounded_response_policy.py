"""Pure response-policy candidate; never upgrades a model review to legal proof.

Only units approved by a caller's HARD verifier can be rendered as legal text.
Decisions are bound to the query and complete unit (including source bindings).
This is not wired into serving. Its end_session=False is a policy instruction,
not evidence that session persistence or conversational memory was exercised.
"""
from __future__ import annotations

import hashlib
import json
from typing import Any

from traffic_rag.runtime.evidence_bound_answer import validate_answer
from traffic_rag.runtime.semantic_coverage import CoverageContractError

VERSION = 'bounded-response-policy-candidate-v1'
GAP = 'Phần này hiện chưa có đủ căn cứ đã kiểm chứng để kết luận. Bạn vẫn có thể hỏi tiếp để làm rõ.'
CONVERSATION = 'Được, bạn cứ hỏi tiếp về giao thông đường bộ. Tôi sẽ giải thích phần có căn cứ và nói rõ phần còn thiếu.'


def unit_digest(unit: dict) -> str:
    return hashlib.sha256(json.dumps(unit, ensure_ascii=False, sort_keys=True,
                                     separators=(',', ':')).encode('utf-8')).hexdigest()


def compose_response(*, question: str, trusted_context: list[dict], chunks: list[dict],
                     ledger: dict, payload: dict, hard_unit_decisions: list[dict]) -> dict[str, Any]:
    """Render checked legal units; gaps are SERVER templates, never model prose.

    This caller-only decision contract cannot be populated from frontend/user
    fields. A hash proves identity, NOT entailment; the upstream hard verifier
    remains responsible for truth/scope/date/exception checks.
    """
    draft = validate_answer(payload, question, trusted_context, chunks, ledger)
    if not isinstance(hard_unit_decisions, list):
        raise CoverageContractError('hard_decision_schema')
    by_id = {u['obligation_id']: u for u in draft['units']}
    decisions = {}
    for d in hard_unit_decisions:
        if (not isinstance(d, dict) or set(d) != {'unit_id', 'unit_sha256', 'query_sha256', 'verdict', 'authority'}
                or not isinstance(d['unit_id'], str) or d['unit_id'] not in by_id
                or d['unit_id'] in decisions or d['verdict'] not in ('passed', 'rejected', 'unknown')
                or d['authority'] != 'hard_verifier'):
            raise CoverageContractError('hard_decision_schema')
        if d['query_sha256'] != draft['query_sha256'] or d['unit_sha256'] != unit_digest(by_id[d['unit_id']]):
            raise CoverageContractError('hard_decision_drift')
        decisions[d['unit_id']] = d['verdict']
    paragraphs, citations, accepted, gaps = [], [], [], []
    legal_count = sum(o['kind'] == 'legal' for o in ledger['obligations'])
    has_partial = False
    for unit, obligation in zip(draft['units'], ledger['obligations'], strict=True):
        uid = unit['obligation_id']
        if obligation['kind'] != 'legal':
            # Never expose arbitrary model text labelled "conversational".
            continue
        if unit['status'] in ('answered', 'partial') and decisions.get(uid) == 'passed':
            paragraphs.append(unit['text'])
            accepted.append(uid)
            has_partial |= unit['status'] == 'partial'
            for b in unit['bindings']:
                if b['chunk_id'] not in citations:
                    citations.append(b['chunk_id'])
        else:
            gaps.append(uid)
    if not legal_count:
        disposition = 'conversational'
        paragraphs = [CONVERSATION]
    elif not accepted:
        disposition = 'evidence_gap'
        paragraphs = [GAP]
    elif gaps or has_partial:
        disposition = 'partial'
        paragraphs.append(GAP)
    else:
        disposition = 'answered'
    return {'version': VERSION, 'promoted': False, 'disposition': disposition,
            'answer': '\n\n'.join(paragraphs), 'citations': citations,
            'accepted_units': accepted, 'gap_units': gaps, 'end_session': False,
            'semantic_support_certified_by_policy': False}
