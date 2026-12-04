import hashlib

import pytest

from tools.eval.source_relation_shadow import read, write
from tools.eval import source_relation_control_drafts as driver
from traffic_rag.runtime.source_relation_obligations import relation_catalogue


def parent_fixture(root):
    def chunk(path, text):
        return {'chunk_id': 'TT-65-2024-BCA::' + path + '::0001',
                'doc_id': 'TT-65-2024-BCA', 'text': text}
    a = chunk('dieu_6::khoan_3::diem_a', 'Thời gian làm bài là 19 phút.\n')
    e = chunk('dieu_6::khoan_3::diem_e', 'Thời gian làm bài là 26 phút.\n')
    b = chunk('dieu_6::khoan_5::diem_a', 'Người lái mô tô phục hồi điểm theo điểm a khoản 3 Điều này.')
    c = chunk('dieu_6::khoan_5::diem_b', 'Người lái ô tô phục hồi điểm theo điểm e khoản 3 Điều này.')
    chunks = [a, e, b, c]
    catalogue = relation_catalogue(chunks, [a['chunk_id'], e['chunk_id']])
    contracts, labels, jobs, results = [], [], [], []
    for cid, bridge, target in [('a1_full_recovery', b, a), ('d1_full_recovery', c, e)]:
        relation = next(r for r in catalogue['relations'] if r['source_id'] == bridge['chunk_id'])
        question = 'Người lái xe phục hồi điểm như thế nào?'
        contracts.append({'id': cid, 'question': question, 'plan': {'aspects': [
            {'id': 'a1', 'role': 'người lái xe', 'query': question, 'source_span': question}]}})
        labels.append({'id': cid, 'expected_relations': [
            {'source_id': bridge['chunk_id'], 'target_ids': [target['chunk_id']]}]})
        jobs.append({'id': cid, 'prompt': 'frozen ' + cid})
        results.append({'id': cid, 'ok': True, 'prompt_sha256': hashlib.sha256(('frozen ' + cid).encode()).hexdigest(),
            'response': {'aspects': [{'aspect_id': 'a1', 'relations': [{
                'relation_id': relation['relation_id'], 'target_ids': [target['chunk_id']],
                'bridge_quote': bridge['text'], 'reason': 'Thiết lập nghĩa vụ phục hồi điểm.'}]}]}})
    files = {'sources.json': chunks, 'catalogue.json': catalogue, 'contracts.json': contracts,
             'control-labels.json': labels, 'jobs.json': jobs}
    for name, value in files.items():
        write(root, name, value)
    write(root, 'manifest.json', {'pins': {n: hashlib.sha256((root / n).read_bytes()).hexdigest() for n in files}})
    write(root, 'results.json', {'results': results})


def test_prepare_freezes_eight_jobs_preserves_raw_source_whitespace(tmp_path):
    parent = tmp_path / 'parent'
    parent.mkdir()
    parent_fixture(parent)
    out = tmp_path / 'out'
    driver.prepare(out, parent)
    assert len(read(out / 'jobs.json')) == 8
    contracts = read(out / 'contracts.json')
    assert all(c['reference_obligations']['citation_obligations'] for c in contracts)
    assert all(c['pack']['aspects'][0]['extractive_supports'][0]['source_context'].endswith('\n') for c in contracts)
    assert all('expected_relations' not in j['prompt'] for j in read(out / 'jobs.json'))
    with pytest.raises(ValueError, match='directory_already_used'):
        driver.prepare(out, parent)


@pytest.mark.parametrize('change', ['prompt', 'missing', 'duplicate', 'wrong_relation'])
def test_cached_review_must_match_before_any_artifact(tmp_path, change):
    parent = tmp_path / 'parent'
    parent.mkdir()
    parent_fixture(parent)
    records = read(parent / 'results.json')
    if change == 'prompt':
        records['results'][0]['prompt_sha256'] = 'changed'
    elif change == 'missing':
        records['results'][0]['ok'] = False
    elif change == 'duplicate':
        records['results'].append(records['results'][0])
    else:
        records['results'][0]['response']['aspects'][0]['relations'] = []
    write(parent, 'results.json', records)
    out = tmp_path / 'out'
    with pytest.raises(ValueError):
        driver.prepare(out, parent)
    assert not out.exists()


def test_malformed_draft_keeps_all_eight_rows_and_report_cannot_be_overwritten(tmp_path):
    parent = tmp_path / 'parent'
    parent.mkdir()
    parent_fixture(parent)
    out = tmp_path / 'out'
    driver.prepare(out, parent)
    jobs = read(out / 'jobs.json')
    write(out, 'results.json', {'results': [{'id': jobs[0]['id'], 'ok': True,
        'prompt_sha256': hashlib.sha256(jobs[0]['prompt'].encode()).hexdigest(),
        'response': {}}]})
    driver.report(out)
    result = read(out / 'report.json')
    assert len(result['rows']) == 8
    assert all('error_class' in row for row in result['rows'])
    before = (out / 'report.json').read_bytes()
    with pytest.raises(ValueError, match='report_already_exists'):
        driver.report(out)
    assert (out / 'report.json').read_bytes() == before
