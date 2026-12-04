"""Pinned two-stage whole-answer calibration; never changes serving behavior."""
import argparse
import hashlib
import json
from pathlib import Path

from traffic_rag.runtime.proposition_review import extraction_prompt, review_prompt, validate_partition, validate_review


def read(p):
    return json.loads(p.read_text(encoding='utf-8'))


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def write(root, name, value):
    p = root / name
    if p.exists():
        raise ValueError('immutable_output_exists')
    p.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')


def records(root, name, jobs):
    rows = read(root / name)['results']
    result = {r['id']: r for r in rows}
    if len(result) != len(rows) or set(result) - set(jobs):
        raise ValueError('duplicate_unknown_results')
    return result


def valid_result(r, prompt):
    if not r.get('ok') or r.get('prompt_sha256') != hashlib.sha256(prompt.encode()).hexdigest():
        raise ValueError('provider_or_prompt_failure')
    return r['response']


def main(stage, root, fixture):
    if stage == 'prepare':
        if root.exists():
            raise ValueError('run_exists')
        cases = read(fixture)['cases']
        if len({c['id'] for c in cases}) != len(cases):
            raise ValueError('duplicate_cases')
        contracts = [{k: c[k] for k in ('id', 'question', 'draft', 'cited_ids', 'admitted_chunks')} for c in cases]
        jobs = [{'id': c['id'], 'prompt': extraction_prompt(c['question'], c['draft'], c['cited_ids'], c['admitted_chunks'])} for c in contracts]
        root.mkdir(parents=True)
        write(root, 'contracts.json', contracts)
        if any(c['expected_supported'] is not None and type(c['expected_supported']) is not bool for c in cases):
            raise ValueError('invalid_expected_label')
        write(root, 'labels.json', [{'id': c['id'], 'expected_supported': c['expected_supported']} for c in cases])
        write(root, 'extract-jobs.json', jobs)
        write(root, 'manifest.json', {'shadow_only': True, 'fixture': str(fixture), 'fixture_sha256': sha(fixture), 'pins': {n: sha(root / n) for n in ('contracts.json', 'labels.json', 'extract-jobs.json')}, 'code_pins': {str(p): sha(p) for p in (Path(__file__), Path('traffic_rag/runtime/proposition_review.py'))}})
        print(json.dumps({'extraction_jobs': len(jobs)}))
        return
    manifest = read(root / 'manifest.json')
    if sha(Path(manifest['fixture'])) != manifest['fixture_sha256'] or any(sha(root / n) != h for n, h in manifest['pins'].items()):
        raise ValueError('input_drift')
    if any(sha(Path(n)) != h for n, h in manifest.get('code_pins', {}).items()):
        raise ValueError('code_drift')
    contracts = read(root / 'contracts.json')
    jobs = {j['id']: j['prompt'] for j in read(root / 'extract-jobs.json')}
    results = records(root, 'extract-results.json', jobs)
    if stage == 'review-prepare':
        partitions, next_jobs, errors = [], [], []
        for c in contracts:
            try:
                p = validate_partition(valid_result(results.get(c['id'], {}), jobs[c['id']]), c['draft'])
                partitions.append({'id': c['id'], 'partition': p})
                next_jobs.append({'id': c['id'], 'prompt': review_prompt(c['question'], c['draft'], c['cited_ids'], c['admitted_chunks'], p)})
            except (ValueError, KeyError, TypeError):
                errors.append({'id': c['id'], 'error': 'extraction_failure'})
        write(root, 'partitions.json', partitions)
        write(root, 'extract-errors.json', errors)
        write(root, 'review-jobs.json', next_jobs)
        write(root, 'review-manifest.json', {'pins': {n: sha(root / n) for n in ('partitions.json', 'extract-errors.json', 'review-jobs.json', 'extract-results.json')}})
        print(json.dumps({'review_jobs': len(next_jobs), 'extraction_errors': len(errors)}))
        return
    if any(sha(root / n) != h for n, h in read(root / 'review-manifest.json')['pins'].items()):
        raise ValueError('review_input_drift')
    partitions = {p['id']: p['partition'] for p in read(root / 'partitions.json')}
    rjobs = {j['id']: j['prompt'] for j in read(root / 'review-jobs.json')}
    reviews = records(root, 'review-results.json', rjobs)
    labels = {l['id']: l['expected_supported'] for l in read(root / 'labels.json')}
    rows = []
    for c in contracts:
        row = {'id': c['id'], 'expected_supported': labels[c['id']], 'evaluated': False, 'matched': False}
        try:
            checked = validate_review(valid_result(reviews.get(c['id'], {}), rjobs[c['id']]), c['draft'], c['cited_ids'], c['admitted_chunks'], partitions[c['id']])
            row.update(review=checked, evaluated=True, matched=labels[c['id']] is not None and checked['supported_advisory'] == labels[c['id']])
        except (ValueError, KeyError, TypeError) as exc:
            row['error'] = 'extraction_or_review_failure'
            row['error_class'] = type(exc).__name__
        rows.append(row)
    write(root, 'report.json', {'shadow_only': True, 'promoted': False, 'calibration_not_population_accuracy': True, 'total': len(rows), 'labelled': sum(r['expected_supported'] is not None for r in rows), 'evaluated': sum(r['evaluated'] for r in rows), 'matched': sum(r['matched'] for r in rows), 'false_accepts': sum(r['evaluated'] and r['expected_supported'] is False and r['review']['supported_advisory'] for r in rows), 'rows': rows})
    print(json.dumps({k: read(root / 'report.json')[k] for k in ('total', 'evaluated', 'matched', 'false_accepts')}))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('stage', choices=['prepare', 'review-prepare', 'report'])
    p.add_argument('--dir', type=Path, required=True)
    p.add_argument('--fixture', type=Path, default=Path('reports/v83-quality-improvement/proposition-controls-v1.json'))
    args = p.parse_args()
    main(args.stage, args.dir, args.fixture)
