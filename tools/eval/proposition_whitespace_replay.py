"""Deterministic blank-segment metadata normalization, never legal text repair."""
import argparse
import copy
import json
from pathlib import Path

from tools.eval.proposition_shadow import read, records, sha, valid_result, write
from traffic_rag.runtime.proposition_review import review_prompt, validate_partition, validate_review


def normalize_blank_metadata(payload):
    result = copy.deepcopy(payload)
    changed = []
    if not isinstance(result, dict) or not isinstance(result.get('segments'), list):
        return result, changed
    for i, s in enumerate(result['segments']):
        if not isinstance(s, dict) or s.get('kind') != 'nonlegal' or not isinstance(s.get('quote'), str) or not s['quote'] or not s['quote'].isspace():
            continue
        for k in ('subject', 'action', 'conditions'):
            if k in s and s[k] is None:
                s[k] = ''
                changed.append({'segment_index': i, 'field': k, 'from': None, 'to': ''})
    return result, changed


def prepare(parent, root):
    if root.exists():
        raise ValueError('replay_exists')
    manifest = read(parent / 'manifest.json')
    for n, h in manifest['pins'].items():
        if sha(parent / n) != h:
            raise ValueError('parent_input_drift')
    jobs = {j['id']: j['prompt'] for j in read(parent / 'extract-jobs.json')}
    results = records(parent, 'extract-results.json', jobs)
    labels = {r['id']: r['expected_supported'] for r in read(parent / 'labels.json')}
    parent_report = read(parent / 'report.json')
    failed = {r['id'] for r in parent_report['rows'] if not r['evaluated']}
    contracts, next_jobs = [], []
    for c in read(parent / 'contracts.json'):
        if c['id'] not in failed:
            continue
        payload = valid_result(results.get(c['id'], {}), jobs[c['id']])
        effective, changes = normalize_blank_metadata(payload)
        if not changes:
            continue
        p = validate_partition(effective, c['draft'])
        contracts.append({**c, 'partition': p, 'normalization': changes, 'expected_supported': labels[c['id']]})
        next_jobs.append({'id': c['id'], 'prompt': review_prompt(c['question'], c['draft'], c['cited_ids'], c['admitted_chunks'], p)})
    if not contracts:
        raise ValueError('no_safe_blank_normalization')
    root.mkdir(parents=True)
    write(root, 'contracts.json', contracts)
    write(root, 'jobs.json', next_jobs)
    paths = [parent / n for n in ('manifest.json', 'contracts.json', 'labels.json', 'extract-jobs.json', 'extract-results.json', 'report.json')]
    paths += [root / 'contracts.json', root / 'jobs.json', Path(__file__), Path('traffic_rag/runtime/proposition_review.py')]
    write(root, 'manifest.json', {'parent': str(parent), 'pins': {str(p): sha(p) for p in paths}, 'shadow_only': True})
    return {'recovered_partitions': len(contracts), 'review_jobs': len(next_jobs), 'additional_extraction_calls': 0}


def report(root):
    manifest = read(root / 'manifest.json')
    for n, h in manifest['pins'].items():
        if sha(Path(n)) != h:
            raise ValueError('input_drift')
    jobs = {j['id']: j['prompt'] for j in read(root / 'jobs.json')}
    outputs = records(root, 'results.json', jobs)
    rows = []
    for c in read(root / 'contracts.json'):
        row = {'id': c['id'], 'evaluated': False, 'matched': False, 'expected_supported': c['expected_supported'], 'normalization': c['normalization']}
        try:
            checked = validate_review(valid_result(outputs.get(c['id'], {}), jobs[c['id']]), c['draft'], c['cited_ids'], c['admitted_chunks'], c['partition'])
            row.update(evaluated=True, review=checked, matched=checked['supported_advisory'] == c['expected_supported'])
        except (ValueError, TypeError, KeyError) as exc:
            row['error_class'] = type(exc).__name__
        rows.append(row)
    write(root, 'report.json', {'shadow_only': True, 'promoted': False, 'parent_raw_report_unchanged': True, 'rows': rows})
    return {'recovered_final_reviews': sum(r['evaluated'] for r in rows), 'matched': sum(r['matched'] for r in rows)}


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('stage', choices=['prepare', 'report'])
    p.add_argument('--parent', type=Path, default=Path('reports/v83-quality-improvement/proposition-real-shadow-v1'))
    p.add_argument('--dir', type=Path, required=True)
    a = p.parse_args()
    print(json.dumps(prepare(a.parent, a.dir) if a.stage == 'prepare' else report(a.dir)))
