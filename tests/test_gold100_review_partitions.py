import json

import pytest

from tools.eval.partition_gold100_reviews import create_partitions, digest, load, merge_results


def fixture(root):
    jobs = [{'id': f'review_{i:02}', 'prompt': f'Pinned source {i}'} for i in range(50)]
    (root / 'review-jobs.json').write_text(json.dumps(jobs), encoding='utf-8')
    create_partitions(root)
    return jobs


def results(root, index, rows, model='ag/gemini-3.8-flash-high'):
    path = root / f'review-part-{index:02}' / 'review-local-38-high-results.json'
    path.write_text(json.dumps({'model': model, 'results': rows}), encoding='utf-8')


def record(job, ok=True):
    return {'id': job['id'], 'prompt_sha256': digest(job), 'ok': ok, 'error_class': None if ok else 'TimeoutError'}


def test_roundrobin_50_unique_create_only(tmp_path):
    jobs = fixture(tmp_path)
    groups = [load(tmp_path / f'review-part-{i:02}/review-jobs.json') for i in range(1, 4)]
    assert [len(group) for group in groups] == [17, 17, 16]
    assert len({job['id'] for group in groups for job in group}) == 50
    assert groups[1] == jobs[1::3]
    with pytest.raises(ValueError, match='partition_already_exists'):
        create_partitions(tmp_path)


def test_merge_preserves_failures_and_missing_ids(tmp_path):
    jobs = fixture(tmp_path)
    results(tmp_path, 1, [record(jobs[0], False), record(jobs[3])])
    output = merge_results(tmp_path, '3.8-flash-high')
    assert len(output['results']) == 50 and output['observed_results'] == 2
    assert output['results'][0]['error_class'] == 'TimeoutError'
    assert output['results'][1]['error_class'] == 'MissingResult'
    assert len(output['missing_ids']) == 48
    with pytest.raises(ValueError, match='merged_result_already_exists'):
        merge_results(tmp_path, '3.8-flash-high')


@pytest.mark.parametrize('fault, expected', [('model', 'model_mismatch'), ('hash', 'changed_prompt_hash'), ('duplicate', 'duplicate_result_id'), ('scope', 'result_outside_partition')])
def test_merge_rejects_corrupt_results(tmp_path, fault, expected):
    jobs = fixture(tmp_path)
    row = record(jobs[0])
    rows = [row]
    model = 'ag/gemini-3.8-flash-high'
    if fault == 'model': model = 'ag/gemini-3.1-pro-low'
    if fault == 'hash': row['prompt_sha256'] = '0' * 64
    if fault == 'duplicate': rows.append(dict(row))
    if fault == 'scope': rows = [record(jobs[1])]
    results(tmp_path, 1, rows, model)
    with pytest.raises(ValueError, match=expected):
        merge_results(tmp_path, '3.8-flash-high')


def test_changed_partition_prompt_rejected(tmp_path):
    fixture(tmp_path)
    path = tmp_path / 'review-part-01/review-jobs.json'
    jobs = load(path)
    jobs[0]['prompt'] = 'Changed'
    path.write_text(json.dumps(jobs), encoding='utf-8')
    with pytest.raises(ValueError, match='changed_partition_jobs'):
        merge_results(tmp_path, '3.8-flash-high')


def test_author_partition_merge_preserves_failed_job(tmp_path):
    jobs = [{'id': f'author_{i:02}', 'prompt': f'Pinned author source {i}'} for i in range(20)]
    (tmp_path/'author-jobs.json').write_text(json.dumps(jobs), encoding='utf-8')
    assert create_partitions(tmp_path, 'author') == [7, 7, 6]
    for index in range(3):
        assigned=load(tmp_path/f'author-part-{index+1:02}/author-jobs.json')
        rows=[record(job, ok=job['id']!=jobs[0]['id']) for job in assigned]
        path=tmp_path/f'author-part-{index+1:02}/author-local-38-high-results.json'
        path.write_text(json.dumps({'model':'ag/gemini-3.8-flash-high','results':rows}), encoding='utf-8')
    result=merge_results(tmp_path, '3.8-flash-high', 'author')
    assert result['observed_results']==20 and result['missing_ids']==[]
    assert result['results'][0]['error_class']=='TimeoutError'
    assert result['results'][0]['prompt_sha256']==digest(jobs[0])
    assert (tmp_path/'author-local-38-high-results.json').exists()
