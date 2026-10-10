"""Create isolated review batches or merge them without hiding missing attempts."""
import argparse
import hashlib
import json
from pathlib import Path


MODELS = {
    '3.1-pro-low': 'review-local-pro-low-results.json',
    '3.8-flash-high': 'review-local-38-high-results.json',
}


def load(path):
    return json.loads(path.read_text(encoding='utf-8'))


def digest(job):
    return hashlib.sha256(job['prompt'].encode('utf-8')).hexdigest()


def jobs_at(root, stage='review'):
    jobs = load(root / f'{stage}-jobs.json')
    count = 20 if stage == 'author' else 50
    if len(jobs) != count or len({j['id'] for j in jobs}) != count:
        raise ValueError(f'expected_{count}_unique_jobs')
    return jobs


def create_partitions(root, stage='review'):
    jobs = jobs_at(root, stage)
    dirs = [root / f'{stage}-part-{i:02}' for i in range(1, 4)]
    if any(path.exists() for path in dirs):
        raise ValueError('partition_already_exists')
    for i, path in enumerate(dirs):
        path.mkdir()
        with (path / f'{stage}-jobs.json').open('x', encoding='utf-8') as stream:
            json.dump(jobs[i::3], stream, ensure_ascii=False, indent=2)
    return [len(jobs[i::3]) for i in range(3)]


def merge_results(root, model, stage='review'):
    jobs = jobs_at(root, stage)
    filename = MODELS[model].replace('review-', f'{stage}-', 1)
    destination = root / filename
    if destination.exists():
        raise ValueError('merged_result_already_exists')
    expected_model = 'ag/gemini-' + model
    merged = {}
    for i in range(3):
        part = root / f'{stage}-part-{i+1:02}'
        assigned = jobs[i::3]
        if load(part / f'{stage}-jobs.json') != assigned:
            raise ValueError('changed_partition_jobs')
        path = part / filename
        if not path.exists():
            continue
        payload = load(path)
        if payload.get('model') != expected_model:
            raise ValueError('model_mismatch')
        scope = {job['id']: job for job in assigned}
        for result in payload['results']:
            job_id = result['id']
            if job_id in merged:
                raise ValueError('duplicate_result_id')
            if job_id not in scope:
                raise ValueError('result_outside_partition')
            if result.get('prompt_sha256') != digest(scope[job_id]):
                raise ValueError('changed_prompt_hash')
            merged[job_id] = {**result, 'merge_provenance': str(path)}
    missing = [job['id'] for job in jobs if job['id'] not in merged]
    rows = [merged.get(job['id'], {
        'id': job['id'], 'ok': False, 'error_class': 'MissingResult',
        'prompt_sha256': digest(job), 'missing_result': True,
    }) for job in jobs]
    payload = {'provider': '9router-antigravity', 'model': expected_model,
               'results': rows, 'missing_ids': missing,
               'observed_results': len(merged), 'expected_results': len(jobs)}
    with destination.open('x', encoding='utf-8') as stream:
        json.dump(payload, stream, ensure_ascii=False, indent=2)
    return payload


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--draft-dir', type=Path, required=True)
    parser.add_argument('--stage', choices=['review', 'author'], default='review')
    parser.add_argument('--merge-model', choices=MODELS)
    args = parser.parse_args()
    if args.merge_model:
        output = merge_results(args.draft_dir, args.merge_model, args.stage)
        print(json.dumps({'observed': output['observed_results'], 'missing': output['missing_ids']}))
    else:
        print(json.dumps({'partition_sizes': create_partitions(args.draft_dir, args.stage)}))


if __name__ == '__main__':
    main()
