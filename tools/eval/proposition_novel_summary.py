"""Freeze novel-control comparison; never replace raw initial report."""
import argparse
from pathlib import Path

from tools.eval.proposition_shadow import read, sha, write
from traffic_rag.runtime.legal_candidate_verifier import verify_claim_aware_answer


def summarize(run, boundary, fixture, audit, output_name='combined-summary.json'):
    base, fixes = read(run / 'report.json'), read(boundary / 'report.json')
    audit_data = read(audit)
    if not audit_data['safe_run'] or audit_data['fixture_sha256'] != sha(fixture):
        raise ValueError('independent_audit_drift')
    for p, h in fixes['input_pins'].items():
        if sha(Path(p)) != h:
            raise ValueError('boundary_replay_drift')
    rows = {r['id']: dict(r) for r in base['rows']}
    if len(rows) != len(base['rows']):
        raise ValueError('duplicate_row')
    for r in fixes['recovered']:
        if r['id'] not in rows or rows[r['id']]['evaluated']:
            raise ValueError('invalid_recovery')
        rows[r['id']].update(evaluated=True, review=r['review'], raw_initial_failure=True,
                              normalization=r['normalization'], matched=r['review']['supported_advisory'] == rows[r['id']]['expected_supported'])
    cases = read(fixture)['cases']
    if {c['id'] for c in cases} != set(rows):
        raise ValueError('case_drift')
    contracts = {c['id']: c for c in read(run / 'contracts.json')}
    for c in cases:
        if c['id'] not in contracts or {k: c[k] for k in ('id', 'question', 'draft', 'cited_ids', 'admitted_chunks')} != contracts[c['id']]:
            raise ValueError('fixture_contract_drift')
        row = rows[c['id']]
        if row['expected_supported'] != c['expected_supported']:
            raise ValueError('label_drift')
        row['group'], row['category'] = c['group'], c['category']
        row['old_guard'] = verify_claim_aware_answer(query=c['question'], answer=c['draft'], citations=c['cited_ids'], admitted_chunks=c['admitted_chunks'])
    positives = [r for r in rows.values() if r['expected_supported'] is True]
    negatives = [r for r in rows.values() if r['expected_supported'] is False]
    paths = [fixture, audit, run / 'report.json', boundary / 'report.json', Path(__file__), Path('traffic_rag/runtime/legal_candidate_verifier.py')]
    result = {'shadow_only': True, 'promoted': False, 'selected_paired_controls_not_population_accuracy': True,
        'input_pins': {str(p): sha(p) for p in paths}, 'total': len(rows), 'distinct_questions': len({c['question'] for c in cases}),
        'raw_initial_valid': base['evaluated'], 'raw_initial_matched': base['matched'],
        'effective_matched_after_boundary_normalization': sum(r['matched'] for r in rows.values()),
        'old_positive_passed': sum(r['old_guard']['verdict'] == 'passed' for r in positives),
        'old_negative_accepted': sum(r['old_guard']['verdict'] == 'passed' for r in negatives),
        'new_positive_supported_advisory': sum(r['evaluated'] and r['review']['supported_advisory'] for r in positives),
        'new_negative_accepted_advisory': sum(r['evaluated'] and r['review']['supported_advisory'] for r in negatives),
        'rows': list(rows.values())}
    if Path(output_name).name != output_name or not output_name.endswith('.json'):
        raise ValueError('invalid_output_name')
    write(run, output_name, result)
    return {k: result[k] for k in ('total', 'distinct_questions', 'raw_initial_valid', 'effective_matched_after_boundary_normalization', 'old_positive_passed', 'old_negative_accepted', 'new_positive_supported_advisory', 'new_negative_accepted_advisory')}


if __name__ == '__main__':
    import json
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--dir', type=Path, default=Path('reports/v83-quality-improvement/proposition-novel-shadow-v1'))
    p.add_argument('--boundary', type=Path, default=Path('reports/v83-quality-improvement/proposition-novel-boundary-v1'))
    p.add_argument('--fixture', type=Path, default=Path('reports/v83-quality-improvement/proposition-novel-fixture-v1.json'))
    p.add_argument('--audit', type=Path, default=Path('reports/v83-quality-improvement/proposition-novel-independent-audit-v1.json'))
    p.add_argument('--output-name', default='combined-summary.json')
    a = p.parse_args()
    print(json.dumps(summarize(a.dir, a.boundary, a.fixture, a.audit, a.output_name)))
