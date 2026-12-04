"""Probe-only replay: never converts a hypothetical coverage gain into a pass."""
from dataclasses import replace
from pathlib import Path
from collections import Counter

from tools.eval.proposition_shadow import read, write, sha
from tools.eval.claim_citation_failure_audit import assessments
from traffic_rag.runtime.legal_claims import build_evidence_claim_plan
from traffic_rag.runtime.referred_location_probe import probe_referred_location

ROOT = Path('reports/claim-citation-next-v1/reference-probe90')


def main():
    if ROOT.exists():
        raise ValueError('immutable_run_exists')
    audit_path = Path('reports/claim-citation-next-v1/audit90/report.json')
    contracts_path = Path('reports/answer-evidence-v1/candidate/contracts.json')
    contracts = {c['id']: c for c in read(contracts_path)}
    rows = []
    for row in read(audit_path)['rows']:
        contract = contracts[row['id']]
        chunks = {c['chunk_id']: c for c in contract['admitted_chunks']}
        plan = {c.claim_id: c for c in build_evidence_claim_plan(row['question']).required_claims}
        for item in row['claims']:
            claim = plan[item['claim']['claim_id']]
            candidates = []
            for cid in row['cited_ids']:
                chunk = chunks[cid]
                probe = probe_referred_location(claim, chunk, row['question'])
                hypothetical = assessments(replace(claim, legal_location_hints=()), [chunk], row['question'])[0]
                candidates.append({'chunk_id': cid, 'probe': probe,
                                   'would_cover_if_target_role_resolved': probe['target_resolved'] and hypothetical['covers_claim'],
                                   'remaining_nonlocation_assessment': hypothetical})
            rows.append({'id': row['id'], 'claim_id': claim.claim_id, 'candidates': candidates,
                         'may_override_guard': False, 'semantic_support_verified': False})
    summary = {'shadow_only': True, 'provider_calls': 0, 'may_override_guard': False,
               'claims_audited': len(rows),
               'claims_with_exact_target_resolution': sum(any(c['probe']['target_resolved'] for c in r['candidates']) for r in rows),
               'claims_with_hypothetical_coverage_gain': sum(any(c['would_cover_if_target_role_resolved'] for c in r['candidates']) for r in rows),
               'guard_pass_before': 69, 'guard_pass_after': 69,
               'status': 'diagnostic_only_not_promoted'}
    ROOT.mkdir(parents=True)
    write(ROOT, 'report.json', {**summary, 'rows': rows})
    paths = [audit_path, contracts_path, Path(__file__), Path('traffic_rag/runtime/referred_location_probe.py')]
    write(ROOT, 'manifest.json', {'pins': {str(p): sha(p) for p in paths}, 'provider_calls': 0})
    print(summary)


if __name__ == '__main__':
    main()
