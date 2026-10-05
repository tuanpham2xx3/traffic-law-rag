"""Bounded, isolated current-parent legacy reference; never a production override."""
from __future__ import annotations

import hashlib
import json

from .legal_candidate_verifier import verify_claim_aware_answer
from .role_aware_numeric_guard_v2 import apply_numeric_roles
from .conditional_contradiction_guard import apply_contradiction_guard


def _hash(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
                                    separators=(',', ':'), allow_nan=False).encode('utf-8')).hexdigest()


def evaluate_legacy_reference(query, answer, citations, chunks):
    """Preserve exact JSON input identities and execute the three native checks.

    Bounds are adapter protections, not replacement semantic decisions. Invalid
    identities raise ValueError before any legacy decision is produced.
    """
    for name, value, limit in [('query', query, 16384), ('answer', answer, 65536)]:
        if not isinstance(value, str) or not value.strip() or len(value) > limit:
            raise ValueError(f'invalid {name}')
    if not isinstance(citations, list) or len(citations) > 128:
        raise ValueError('invalid citations')
    if any(not isinstance(c, str) or not c.strip() or len(c) > 512 for c in citations):
        raise ValueError('invalid citation identity')
    if len(set(citations)) != len(citations):
        raise ValueError('duplicate citations')
    if not isinstance(chunks, list) or len(chunks) > 256:
        raise ValueError('invalid source pack')
    ids = set()
    identities = set()
    for chunk in chunks:
        if not isinstance(chunk, dict):
            raise ValueError('invalid chunk')
        for field in ('chunk_id', 'doc_id', 'content_hash'):
            value = chunk.get(field)
            if not isinstance(value, str) or not value.strip() or len(value) > 512:
                raise ValueError(f'missing source identity: {field}')
        if chunk['chunk_id'] in ids:
            raise ValueError('duplicate chunk IDs')
        try:
            identity = _hash({'doc_id': chunk['doc_id'], 'content_hash': chunk['content_hash'],
                              'article_path': chunk.get('article_path')})
            if identity in identities:
                raise ValueError('duplicate source identity')
            identities.add(identity)
        except (TypeError, ValueError, RecursionError) as exc:
            raise ValueError('invalid source identity') from exc
        ids.add(chunk['chunk_id'])
    if not set(citations).issubset(ids):
        raise ValueError('citation outside source pack')
    try:
        pack_bytes = json.dumps(chunks, ensure_ascii=False, sort_keys=True,
                                separators=(',', ':'), allow_nan=False).encode('utf-8')
    except (TypeError, ValueError, RecursionError) as exc:
        raise ValueError('source pack must be finite JSON') from exc
    if len(pack_bytes) > 2_000_000:
        raise ValueError('source pack too large')
    # Round-trip makes a private copy while preserving all JSON chunk fields.
    private_chunks = json.loads(pack_bytes)
    report = verify_claim_aware_answer(query=query, answer=answer, citations=citations,
                                      admitted_chunks=private_chunks)
    numeric_report = apply_numeric_roles(report, answer=answer, citations=citations,
                                         admitted_chunks=private_chunks)
    final_report = apply_contradiction_guard(numeric_report, answer=answer,
                                            citations=citations, admitted_chunks=private_chunks)
    return {'referenceLabel': 'current-parent-legacy-reference', 'historicalParity': False,
            'shadowOnly': True, 'noOverride': True,
            'sourcePackHash': hashlib.sha256(pack_bytes).hexdigest(),
            'queryHash': _hash(query), 'citationHash': _hash(citations),
            'draftHash': _hash({'answer': answer, 'citations': citations}),
            'passed': final_report.get('verdict') == 'passed',
            'numericReport': numeric_report, 'report': final_report}
