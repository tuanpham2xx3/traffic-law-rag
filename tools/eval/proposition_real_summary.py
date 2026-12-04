"""Compare unchanged hard guard with advisory replay, preserving raw failures."""
import argparse
import math
from pathlib import Path

from tools.eval.proposition_shadow import read, sha, write
from traffic_rag.runtime.legal_candidate_verifier import verify_claim_aware_answer


def summarize(parent, recovery, retry):
    base = read(parent / 'report.json')
    recovered = read(recovery / 'report.json')['rows']
    rows = {r['id']: dict(r) for r in base['rows']}
    if len(rows) != len(base['rows']) or len({r['id'] for r in recovered}) != len(recovered):
        raise ValueError('duplicate_row')
    for r in recovered:
        if r['id'] not in rows or rows[r['id']]['evaluated'] or rows[r['id']]['expected_supported'] != r['expected_supported']:
            raise ValueError('invalid_recovery_join')
        rows[r['id']] = {**r, 'raw_initial_failure': True}
    contracts = read(parent / 'contracts.json')
    if {c['id'] for c in contracts} != set(rows):
        raise ValueError('contract_row_mismatch')
    for c in contracts:
        old = verify_claim_aware_answer(query=c['question'], answer=c['draft'], citations=c['cited_ids'], admitted_chunks=c['admitted_chunks'])
        rows[c['id']]['unchanged_hard_verifier'] = old
    files = [parent / n for n in ('contracts.json', 'report.json', 'extract-results.json', 'review-results.json')]
    files += [recovery / n for n in ('report.json', 'results.json')]
    files += [retry / n for n in ('extract-results.json', 'review-results.json', 'report.json')]
    outputs = [parent / 'extract-results.json', parent / 'review-results.json', retry / 'extract-results.json', retry / 'review-results.json', recovery / 'results.json']
    results = [r for f in outputs for r in read(f)['results']]
    timings = sorted(r['elapsed_ms'] for r in results if isinstance(r.get('elapsed_ms'), (int, float)))
    positives = [r for r in rows.values() if r['expected_supported'] is True]
    negatives = [r for r in rows.values() if r['expected_supported'] is False]
    summary = {'shadow_only': True, 'promoted': False, 'development_not_heldout': True,
        'input_pins': {str(p): sha(p) for p in files}, 'total': len(rows),
        'raw_initial_valid': base['evaluated'], 'raw_initial_matched': base['matched'],
        'raw_retry_valid': read(retry / 'report.json')['rows'][0]['evaluated'],
        'after_blank_metadata_recovery_valid': sum(r['evaluated'] for r in rows.values()),
        'after_recovery_matched': sum(r['matched'] for r in rows.values()),
        'old_positive_passed': sum(r['unchanged_hard_verifier']['verdict'] == 'passed' for r in positives),
        'old_negative_accepted': sum(r['unchanged_hard_verifier']['verdict'] == 'passed' for r in negatives),
        'new_positive_supported_advisory': sum(r['evaluated'] and r['review']['supported_advisory'] for r in positives),
        'new_negative_accepted_advisory': sum(r['evaluated'] and r['review']['supported_advisory'] for r in negatives),
        'calls': len(results), 'provider_ok': sum(bool(r.get('ok')) for r in results),
        'usage': {k: sum(r.get('usage', {}).get(k, 0) or 0 for r in results) for k in ('input_tokens', 'output_tokens', 'total_tokens')},
        'call_latency_not_pipeline': {'p50_ms': timings[math.ceil(len(timings)*.5)-1], 'p95_ms': timings[math.ceil(len(timings)*.95)-1]},
        'rows': list(rows.values())}
    write(parent, 'combined-summary.json', summary)
    return {k: summary[k] for k in ('total', 'raw_initial_valid', 'after_recovery_matched', 'old_positive_passed', 'old_negative_accepted', 'new_positive_supported_advisory', 'new_negative_accepted_advisory', 'calls', 'usage', 'call_latency_not_pipeline')}


if __name__ == '__main__':
    import json
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--parent', type=Path, default=Path('reports/v83-quality-improvement/proposition-real-shadow-v1'))
    p.add_argument('--recovery', type=Path, default=Path('reports/v83-quality-improvement/proposition-real-whitespace-v1'))
    p.add_argument('--retry', type=Path, default=Path('reports/v83-quality-improvement/proposition-real-retry-v1'))
    a = p.parse_args()
    print(json.dumps(summarize(a.parent, a.recovery, a.retry)))
