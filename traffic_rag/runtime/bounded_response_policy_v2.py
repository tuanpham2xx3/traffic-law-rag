"""Scope-bound server-created hard decisions; no advisory-to-hard promotion.

The strict legacy verifier remains conservative and incomplete. These records
bind checks to input/version identity; they do not certify all legal truth.
No serving integration in this candidate module.
"""
from __future__ import annotations
from dataclasses import dataclass
import hashlib
import json

from traffic_rag.runtime import bounded_response_policy as v1
from traffic_rag.runtime.evidence_bound_answer import validate_answer
from traffic_rag.runtime.legal_candidate_verifier import verify_claim_aware_answer, VERIFIER_VERSION
from traffic_rag.runtime.role_aware_numeric_guard_v2 import apply_numeric_roles, VERSION as NUMBER_VERSION
from traffic_rag.runtime.conditional_contradiction_guard_v2 import apply_contradiction_guard, VERSION as CONTRADICTION_VERSION
from traffic_rag.runtime.semantic_coverage import CoverageContractError

VERSION = 'bounded-response-policy-candidate-v2-scope-records'
RULES = {'candidate': VERIFIER_VERSION, 'number': NUMBER_VERSION,
         'contradiction': CONTRADICTION_VERSION, 'policy': VERSION}


def digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
                                     separators=(',', ':'), allow_nan=False).encode('utf-8')).hexdigest()


@dataclass(frozen=True)
class HardUnitDecision:
    unit_id: str
    scope_sha256: str
    rules_sha256: str
    verdict: str
    report_sha256: str


def scope_identity(question, trusted_context, chunks, ledger, unit):
    # Complete admitted dictionaries: body, heading, document/symbol/locator,
    # effective dates, validity and any operative caller-added metadata.
    return digest({'question': question, 'trusted_context': trusted_context,
                   'ledger': ledger, 'unit': unit,
                   'admitted_sources': sorted(chunks, key=lambda c: c['chunk_id'])})


def verify_units(*, question, trusted_context, chunks, ledger, payload):
    """Only the trusted server adapter invokes this; no frontend decision input."""
    draft = validate_answer(payload, question, trusted_context, chunks, ledger)
    decisions, reports = [], []
    for unit, obligation in zip(draft['units'], ledger['obligations'], strict=True):
        uid = unit['obligation_id']
        if obligation['kind'] != 'legal' or unit['status'] not in ('answered', 'partial'):
            report = {'verdict': 'unknown', 'reason': 'no_legal_assertion_to_approve'}
        elif obligation['origin_id'] != 'question':
            report = {'verdict': 'unknown', 'reason': 'contextual_scope_requires_separate_verification'}
        else:
            cited = list(dict.fromkeys(b['chunk_id'] for b in unit['bindings']))
            # Exact original user span, not a model-rewritten legal request.
            report = verify_claim_aware_answer(query=obligation['origin_quote'], answer=unit['text'],
                                              citations=cited, admitted_chunks=chunks)
            report = apply_numeric_roles(report, answer=unit['text'], citations=cited, admitted_chunks=chunks)
            report = apply_contradiction_guard(report, answer=unit['text'], citations=cited, admitted_chunks=chunks)
        decisions.append(HardUnitDecision(uid, scope_identity(question, trusted_context, chunks, ledger, unit),
                                         digest(RULES), report['verdict'], digest(report)))
        reports.append({'unit_id': uid, 'report': report})
    return decisions, reports


def compose_response(*, question, trusted_context, chunks, ledger, payload, hard_unit_decisions):
    draft = validate_answer(payload, question, trusted_context, chunks, ledger)
    by_id = {u['obligation_id']: u for u in draft['units']}
    fresh, _ = verify_units(question=question, trusted_context=trusted_context,
                            chunks=chunks, ledger=ledger, payload=payload)
    fresh_by_id = {d.unit_id: d for d in fresh}
    if not isinstance(hard_unit_decisions, (list, tuple)):
        raise CoverageContractError('server_decision_type')
    seen, local = set(), []
    for d in hard_unit_decisions:
        if not isinstance(d, HardUnitDecision) or d.unit_id not in by_id or d.unit_id in seen:
            raise CoverageContractError('server_decision_type')
        if d.verdict not in ('passed', 'rejected', 'unknown'):
            raise CoverageContractError('server_decision_verdict')
        expected = scope_identity(question, trusted_context, chunks, ledger, by_id[d.unit_id])
        if d.scope_sha256 != expected or d.rules_sha256 != digest(RULES):
            raise CoverageContractError('server_decision_scope_drift')
        if d != fresh_by_id[d.unit_id]:
            raise CoverageContractError('server_decision_check_drift')
        seen.add(d.unit_id)
        local.append({'unit_id': d.unit_id, 'unit_sha256': v1.unit_digest(by_id[d.unit_id]),
                      'query_sha256': draft['query_sha256'], 'verdict': d.verdict,
                      'authority': 'hard_verifier'})
    result = v1.compose_response(question=question, trusted_context=trusted_context, chunks=chunks,
                                 ledger=ledger, payload=payload, hard_unit_decisions=local)
    return {**result, 'version': VERSION, 'decision_authority': 'server-created-hard-checks',
            'hard_rule_versions': dict(RULES)}
