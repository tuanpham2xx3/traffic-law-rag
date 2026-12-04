"""Experimental question-intent decomposition; not wired into serving.

Changes query grammar only, never source/draft polarity or guard thresholds.
Syntax repair is not legal entailment. Retain original guard output beside it.
"""
from __future__ import annotations

from dataclasses import replace
import re

from traffic_rag.runtime.legal_claims import (
    EvidenceClaim, EvidenceClaimPlan, build_evidence_claim_plan,
    _distinctive_terms, _required_phrases, _legal_hints, _numeric_constraints,
    _claim_type, _polarity,
)
from traffic_rag.runtime.source_verification import normalize_text

VERSION = 'query-intent-claims-shadow-v1'
_ATTRIBUTE = re.compile(
    r'^(?:nguong dat|nguong diem|so cau|so cau hoi|thoi gian|ket qua dat|'
    r'muc phat|muc tien phat|thoi han)'
    r'(?:\s+(?:the nao|nhu the nao|bao nhieu|bao lau|la gi))?$')
_BLOCK_MODAL = re.compile(
    r'\b(?:khong|cam|toi da|toi thieu|it nhat|khong qua|neu|khi|truong hop)\b')
_WH = re.compile(r'\b(?:gi|nao|bao nhieu|bao lau|nhu the nao|the nao)\b')
_SUBTRACTION = re.compile(r'\b(?:bi\s+)?tru\s+(?:het\s+)?(?:diem|\d+(?:[.,]\d+)?\s+diem)\b')
_REAL_EXCEPTION = re.compile(r'\b(?:ngoai tru|ngoai le|tru truong hop|tru khi|tru nguoi|tru xe|tru cac|tru viec)\b')


def _make(text, original, changes):
    folded = normalize_text(text)
    modality = None
    # Open requests for information are not assertions that an obligation is
    # established. Leave yes/no validation, negative premises and conditions
    # unchanged. At most one modal per fragment to avoid nested scope guessing.
    raw_modals = [m for m in re.finditer(r'(?<!\w)(?:phải|phai)(?!\w)', text, re.IGNORECASE)
                  if not re.search(r'\b(?:ben|phia|tay)\s+$', normalize_text(text[:m.start()]) + ' ')]
    if len(raw_modals) == 1 and not _BLOCK_MODAL.search(folded):
        raw_modal = raw_modals[0]
        if _WH.search(normalize_text(text[raw_modal.end():])):
            if raw_modal:
                text = (text[:raw_modal.start()] + text[raw_modal.end():]).strip()
                text = ' '.join(text.split())
                folded = normalize_text(text)
                modality = 'open_question_modal_not_assertion'
                changes.append({'claim_id': original.claim_id, 'code': modality})
    kind = _claim_type(text)
    if kind == 'exception' and _SUBTRACTION.search(folded) and not _REAL_EXCEPTION.search(folded):
        # Mask only the subtraction phrase for classification. Keep original
        # words/numbers in all semantic fields and in the original query trace.
        masked = _SUBTRACTION.sub('', folded)
        candidate_kind = _claim_type(masked)
        if candidate_kind != 'exception':
            kind = candidate_kind
            changes.append({'claim_id': original.claim_id, 'code': 'point_subtraction_not_exception'})
    relation, parent = original.relation, original.related_claim_id
    if kind != 'exception' and original.claim_type == 'exception' and relation == 'exception_to':
        relation, parent = 'independent', None
    return EvidenceClaim(claim_id=original.claim_id, text_span=text,
        normalized_text=folded, claim_type=kind, normalized_terms=_distinctive_terms(text),
        required_phrases=_required_phrases(text), legal_location_hints=_legal_hints(text),
        numeric_constraints=_numeric_constraints(text), polarity='affirmative' if modality else _polarity(text),
        relation=relation, related_claim_id=parent,
        required=original.required, decomposition_version=VERSION)


def _build(query):
    old = build_evidence_claim_plan(query)
    if old.disposition != 'claims':
        return old, []
    changes, claims = [], []
    for original in old.claims:
        text = original.text_span
        if claims and _ATTRIBUTE.fullmatch(normalize_text(text)):
            previous = claims.pop()
            merged = previous.text_span + ', và ' + text
            changes.append({'claim_id': original.claim_id, 'code': 'attribute_inherits_previous_subject',
                            'parent_claim_id': previous.claim_id})
            claims.append(_make(merged, previous, changes))
        else:
            claims.append(_make(text, original, changes))
    if not changes:
        return old, []
    # Preserve stable serial IDs/relations after merging rather than retaining a
    # dangling parent ID. Only the immediately preceding attribute may merge.
    id_map = {claim.claim_id: f'claim_{i}' for i, claim in enumerate(claims, 1)}
    candidate = tuple(replace(c, claim_id=id_map[c.claim_id],
        related_claim_id=id_map.get(c.related_claim_id, c.related_claim_id)) for c in claims)
    return EvidenceClaimPlan(claims=candidate, disposition=old.disposition,
                            reason_codes=old.reason_codes, decomposition_version=VERSION), changes


def build_query_intent_plan(query):
    return _build(query)[0]


def query_intent_diagnostics(query):
    candidate, changes = _build(query)
    return {'version': VERSION, 'shadow_only': True,
            'original_plan': build_evidence_claim_plan(query).as_dict(include_text=True),
            'candidate_plan': candidate.as_dict(include_text=True), 'changes': changes}
