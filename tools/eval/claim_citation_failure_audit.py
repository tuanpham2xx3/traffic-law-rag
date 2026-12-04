"""Frozen guard diagnosis. All lexical probes are non-authorizing hypotheses."""
from __future__ import annotations

import argparse
from collections import Counter
from pathlib import Path
from typing import Any

from tools.eval.proposition_shadow import read, sha, write
from traffic_rag.runtime.legal_candidate_selector import _assess_claim, _body_text
from traffic_rag.runtime.legal_claims import build_evidence_claim_plan
from traffic_rag.runtime.source_reference_closure import build_source_reference_closure

CODE = "legal_candidate_claim_citation_missing"


def assessments(claim: Any, chunks: list[dict], query: str) -> list[dict]:
    return [_assess_claim(claim, c, rank_by_id={}, score_by_id={}, query=query).as_dict()
            for c in chunks]


def diagnose(contract: dict, draft: dict, report: dict) -> dict:
    """No answer editing, evidence expansion, approval or serving side effects."""
    query = contract['question']
    plan = build_evidence_claim_plan(query)
    admitted = contract['admitted_chunks']
    by_id = {c['chunk_id']: c for c in admitted}
    if len(by_id) != len(admitted):
        raise ValueError('duplicate_admission')
    ids = draft['citations']
    if any(cid not in by_id for cid in ids):
        raise ValueError('citation_outside_admission')
    cited = [by_id[cid] for cid in dict.fromkeys(ids)]
    claims = {c.claim_id: c for c in plan.required_claims}
    failed = [i['message'].split()[2] for i in report['issues'] if i['code'] == CODE]
    if any(cid not in claims for cid in failed):
        raise ValueError('unknown_failed_claim')
    # Explicit edges are inspected only within already cited sources. Absence
    # here is not proof that no bridge exists elsewhere in the corpus.
    closure = build_source_reference_closure(
        [{**c, 'text': _body_text(c)} for c in cited], ids) if cited else {}
    rows = []
    for cid in failed:
        claim = claims[cid]
        ca = assessments(claim, cited, query)
        aa = assessments(claim, admitted, query)
        # Deliberately UNSCOPED lexical upper-bound diagnostic. It must never
        # be consumed as an admission decision: subject/exception mixing is
        # possible, and legal-location metadata belongs to the first source.
        union = None
        if cited:
            composite = {**cited[0], 'text': '\n\n'.join(_body_text(c) for c in cited)}
            composite.pop('content', None)
            composite.pop('excerpt', None)
            union = assessments(claim, [composite], query)[0]
        any_cited = any(a['covers_claim'] for a in ca)
        any_admitted = any(a['covers_claim'] for a in aa)
        if any_cited:
            bucket = 'selection_or_mapping_requires_inspection'
        elif any_admitted:
            bucket = 'support_in_admission_but_not_cited'
        elif union and union['covers_claim']:
            bucket = 'lexical_union_only_scope_unverified'
        else:
            bucket = 'lexical_gap_persists_in_cited_union'
        rows.append({'claim': claim.as_dict(include_text=True), 'diagnostic_bucket': bucket,
                     'cited_assessments': ca, 'admitted_covering_ids': [a['chunk_id'] for a in aa if a['covers_claim']],
                     'unscoped_union_probe': union, 'may_override_guard': False,
                     'semantic_support_verified': False})
    return {'id': contract['id'], 'question': query, 'answer': draft['answer'],
            'answer_sha256': draft['answer_sha256'] if 'answer_sha256' in draft else None,
            'cited_ids': ids, 'guard_verdict': report['verdict'], 'claims': rows,
            'cited_reference_closure': closure, 'may_override_guard': False}


def main(root: Path) -> None:
    paths = [Path('reports/role-aware-guard-v1/replay90-v2/report.json'),
             Path('reports/answer-evidence-v1/recovery-v1/report.json'),
             Path('reports/answer-evidence-v1/candidate/contracts.json')]
    guards = read(paths[0])
    drafts = {r['id']: r['draft'] for r in read(paths[1])['rows']}
    contracts = {r['id']: r for r in read(paths[2])}
    if len(guards['rows']) != 90 or set(contracts) != set(drafts):
        raise ValueError('frozen_scope_drift')
    rows = [diagnose(contracts[r['id']], drafts[r['id']], r['after'])
            for r in guards['rows'] if any(i['code'] == CODE for i in r['after']['issues'])]
    if root.exists():
        raise ValueError('immutable_run_exists')
    root.mkdir(parents=True)
    code = [Path(__file__), Path('traffic_rag/runtime/legal_candidate_selector.py'),
            Path('traffic_rag/runtime/legal_claims.py'), Path('traffic_rag/runtime/source_reference_closure.py')]
    write(root, 'manifest.json', {'shadow_only': True, 'provider_calls': 0,
                                 'pins': {str(p): sha(p) for p in paths + code}})
    summary = {'shadow_only': True, 'may_override_guard': False, 'provider_calls': 0,
               'total_cases': len(rows), 'issue_occurrences': sum(len(r['claims']) for r in rows),
               'diagnostic_buckets': dict(Counter(c['diagnostic_bucket'] for r in rows for c in r['claims']))}
    write(root, 'report.json', {**summary, 'rows': rows})
    print(summary)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', type=Path, default=Path('reports/claim-citation-next-v1/audit90'))
    main(parser.parse_args().root)
