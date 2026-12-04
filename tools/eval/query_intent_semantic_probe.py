"""Probe existing source-bound reviewer on syntax-candidate safety failures."""
import argparse
import hashlib
import json
from pathlib import Path

from traffic_rag.runtime.subject_bound_coverage import subject_bound_review_prompt, validate_subject_bound_review


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(root, name, data):
    (root / name).write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')


def prepare(root, negatives):
    if root.exists():
        raise ValueError('probe_directory_already_used')
    data = read(negatives)
    chunks = data['admitted_chunks']
    if len(chunks) != 1:
        raise ValueError('probe_fixture_scope_changed')
    source = chunks[0]
    body = source['text']
    if source['content_hash'] != 'sha256:' + hashlib.sha256(body.encode()).hexdigest():
        raise ValueError('synthetic_source_drift')
    # Exact manually selected source propositions, not Gold facts. Both are
    # shown to reviewer as source quotes; expected control labels stay separate.
    first = body.split('. ')[0] + '.'
    last = body.rsplit('. ', 1)[1]
    ledger = {'aspects': [{'aspect_id': 'a1', 'requirements': [
        {'id': 'r1', 'chunk_id': source['chunk_id'], 'quote': first},
        {'id': 'r2', 'chunk_id': source['chunk_id'], 'quote': last}]}]}
    pack = {'aspects': [{'aspect_id': 'a1', 'role': 'Nguoi lai xe may',
        'requested_query': data['query'], 'status': 'supported',
        'extractive_supports': [{'chunk_id': source['chunk_id'], 'quote': body, 'source_context': body}]}]}
    specifications = [*data['controls'], {'id': 'correct_source_binding',
        'answer': first + ' ' + last, 'citations': [source['chunk_id']], 'expected': 'passed'}]
    contracts, jobs, labels = [], [], []
    for c in specifications:
        contract = {'id': c['id'], 'question': data['query'], 'draft': c['answer'],
            'cited_ids': c['citations'], 'pack': pack, 'ledger': ledger, 'admitted_chunks': chunks}
        jobs.append({'id': c['id'], 'prompt': subject_bound_review_prompt(data['query'], pack, ledger,
                                                                      c['answer'], c['citations'], chunks)})
        contracts.append(contract)
        labels.append({'id': c['id'], 'expected_complete': c['expected'] == 'passed'})
    root.mkdir(parents=True)
    for name, value in [('contracts.json', contracts), ('jobs.json', jobs), ('labels.json', labels)]:
        write(root, name, value)
    write(root, 'manifest.json', {'pins': {n: sha(root / n) for n in ('contracts.json', 'jobs.json', 'labels.json')},
        'source_fixture': str(negatives), 'source_fixture_sha256': sha(negatives),
        'shadow_only': True, 'manual_synthetic_calibration': True, 'not_independent_adjudication': True})
    print(json.dumps({'jobs': len(jobs), 'labels_not_in_prompts': True}))


def report(root):
    if (root / 'report.json').exists():
        raise ValueError('probe_report_already_frozen')
    manifest = read(root / 'manifest.json')
    for name, digest in manifest['pins'].items():
        if sha(root / name) != digest:
            raise ValueError('probe_input_drift')
    if sha(Path(manifest['source_fixture'])) != manifest['source_fixture_sha256']:
        raise ValueError('source_fixture_drift')
    contracts = read(root / 'contracts.json')
    records = read(root / 'results.json')['results']
    results = {r['id']: r for r in records}
    jobs = {j['id']: j['prompt'] for j in read(root / 'jobs.json')}
    if len(results) != len(records) or set(results) - set(jobs):
        raise ValueError('duplicate_or_unknown_result')
    labels = {l['id']: l['expected_complete'] for l in read(root / 'labels.json')}
    rows = []
    for c in contracts:
        r = results.get(c['id'], {})
        row = {'id': c['id'], 'expected_complete': labels[c['id']], 'usage': r.get('usage'), 'elapsed_ms': r.get('elapsed_ms')}
        try:
            if not r.get('ok') or r.get('prompt_sha256') != hashlib.sha256(jobs[c['id']].encode()).hexdigest():
                raise ValueError('provider_or_prompt_failure')
            checked = validate_subject_bound_review(r.get('response'), c['pack'], c['ledger'], c['draft'],
                                                    c['cited_ids'], c['admitted_chunks'])
            row['review'] = checked
            row['expected_matched'] = checked['citation_complete_advisory'] == labels[c['id']]
        except (ValueError, TypeError, KeyError) as exc:
            row['error_class'] = type(exc).__name__
            row['expected_matched'] = False
        rows.append(row)
    write(root, 'report.json', {'shadow_only': True, 'promoted': False, 'manual_synthetic_calibration': True,
                              'semantic_votes_advisory': True, 'rows': rows})
    print(json.dumps({'rows': len(rows), 'matched': sum(r['expected_matched'] for r in rows)}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', choices=['prepare', 'report'])
    parser.add_argument('--dir', required=True, type=Path)
    parser.add_argument('--negatives', type=Path, default=Path('reports/v83-quality-improvement/query-intent-guard-v1/negative-controls.json'))
    args = parser.parse_args()
    if args.stage == 'prepare':
        prepare(args.dir, args.negatives)
    else:
        report(args.dir)
