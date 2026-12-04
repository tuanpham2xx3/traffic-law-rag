import hashlib
import json

import pytest

from tools.eval import query_intent_semantic_probe as driver


def fixture(tmp_path):
    body = ('Nguoi lai xe may duoc phuc hoi diem khi kiem tra ly thuyet dat yeu cau. '
            'Nguoi lai xe o to kiem tra mo phong. Bai thi gom 25 cau, nguong dat la 21 diem.')
    cid = 'TT-TEST::dieu_1::khoan_1::0001'
    data = {'query': 'Nguoi lai xe may phai kiem tra noi dung nao?', 'admitted_chunks': [
        {'chunk_id': cid, 'text': body, 'content_hash': 'sha256:' + hashlib.sha256(body.encode()).hexdigest()}],
        'controls': [{'id': 'wrong', 'answer': 'Nguoi lai xe may kiem tra mo phong dat yeu cau.',
                      'citations': [cid], 'expected': 'rejected'}]}
    path = tmp_path / 'negatives.json'
    path.write_text(json.dumps(data), encoding='utf-8')
    return path


def test_prepare_labels_separate_and_never_overwrite(tmp_path):
    negatives = fixture(tmp_path)
    out = tmp_path / 'out'
    driver.prepare(out, negatives)
    jobs = driver.read(out / 'jobs.json')
    assert len(jobs) == 2
    assert all('expected_complete' not in j['prompt'] for j in jobs)
    assert len(driver.read(out / 'contracts.json')[0]['ledger']['aspects'][0]['requirements']) == 2
    with pytest.raises(ValueError, match='probe_directory_already_used'):
        driver.prepare(out, negatives)


@pytest.mark.parametrize('name', ['jobs.json', 'contracts.json', 'labels.json'])
def test_frozen_input_drift_rejected(tmp_path, name):
    negatives = fixture(tmp_path)
    out = tmp_path / 'out'
    driver.prepare(out, negatives)
    (out / name).write_text('{}', encoding='utf-8')
    with pytest.raises(ValueError, match='probe_input_drift'):
        driver.report(out)
    assert not (out / 'report.json').exists()


def test_missing_results_preserved_and_report_not_overwritten(tmp_path):
    negatives = fixture(tmp_path)
    out = tmp_path / 'out'
    driver.prepare(out, negatives)
    driver.write(out, 'results.json', {'results': []})
    driver.report(out)
    rows = driver.read(out / 'report.json')['rows']
    assert len(rows) == 2
    assert all(r['expected_matched'] is False and 'error_class' in r for r in rows)
    with pytest.raises(ValueError, match='probe_report_already_frozen'):
        driver.report(out)


def test_original_source_fixture_drift_rejected(tmp_path):
    negatives = fixture(tmp_path)
    out = tmp_path / 'out'
    driver.prepare(out, negatives)
    negatives.write_text('{}', encoding='utf-8')
    with pytest.raises(ValueError, match='source_fixture_drift'):
        driver.report(out)
