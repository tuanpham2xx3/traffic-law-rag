import hashlib
import json

import pytest

from tools.eval.proposition_shadow import main, records, valid_result


def fixture(tmp_path):
    path = tmp_path / 'fixture.json'
    path.write_text(json.dumps({'cases': [{'id': 'case', 'question': 'Question', 'draft': 'Fact.', 'cited_ids': ['c'], 'admitted_chunks': [{'chunk_id': 'c', 'text': 'Fact.'}], 'expected_supported': True, 'manual_reason': 'HIDDEN_LABEL'}]}))
    return path


def test_prepare_does_not_leak_labels_and_freezes(tmp_path):
    source = fixture(tmp_path)
    root = tmp_path / 'run'
    main('prepare', root, source)
    jobs = json.loads((root / 'extract-jobs.json').read_text())
    assert 'HIDDEN_LABEL' not in jobs[0]['prompt']
    assert 'expected_supported' not in jobs[0]['prompt']
    with pytest.raises(ValueError):
        main('prepare', root, source)


def test_missing_extraction_stays_in_denominator(tmp_path):
    source = fixture(tmp_path)
    root = tmp_path / 'run'
    main('prepare', root, source)
    (root / 'extract-results.json').write_text('{"results":[]}')
    main('review-prepare', root, source)
    (root / 'review-results.json').write_text('{"results":[]}')
    main('report', root, source)
    report = json.loads((root / 'report.json').read_text())
    assert report['total'] == 1 and report['evaluated'] == report['matched'] == 0
    assert report['rows'][0]['error']


def test_input_drift_blocks(tmp_path):
    source = fixture(tmp_path)
    root = tmp_path / 'run'
    main('prepare', root, source)
    source.write_text('{}')
    with pytest.raises(ValueError, match='input_drift'):
        main('review-prepare', root, source)


@pytest.mark.parametrize('rows', [[{'id': 'a'}, {'id': 'a'}], [{'id': 'unknown'}]])
def test_duplicate_unknown_result(tmp_path, rows):
    (tmp_path / 'results.json').write_text(json.dumps({'results': rows}))
    with pytest.raises(ValueError):
        records(tmp_path, 'results.json', {'a': 'prompt'})


@pytest.mark.parametrize('row', [{}, {'ok': False}, {'ok': True, 'prompt_sha256': 'wrong'}])
def test_invalid_provider_result(row):
    with pytest.raises(ValueError):
        valid_result(row, 'prompt')


def test_valid_result():
    assert valid_result({'ok': True, 'prompt_sha256': hashlib.sha256(b'prompt').hexdigest(), 'response': {}}, 'prompt') == {}


def test_unknown_label_is_not_a_negative(tmp_path):
    source = fixture(tmp_path)
    data = json.loads(source.read_text())
    data['cases'][0]['expected_supported'] = None
    source.write_text(json.dumps(data))
    root = tmp_path / 'run'
    main('prepare', root, source)
    assert json.loads((root / 'labels.json').read_text())[0]['expected_supported'] is None
    assert 'expected_supported' not in json.loads((root / 'extract-jobs.json').read_text())[0]['prompt']


def test_manifest_pins_code(tmp_path):
    source = fixture(tmp_path)
    root = tmp_path / 'run'
    main('prepare', root, source)
    manifest = json.loads((root / 'manifest.json').read_text())
    assert len(manifest['code_pins']) == 2
    for path, expected in manifest['code_pins'].items():
        from pathlib import Path
        assert hashlib.sha256(Path(path).read_bytes()).hexdigest() == expected


@pytest.mark.parametrize('label', ['true', 1, {}, []])
def test_invalid_label_rejected(tmp_path, label):
    source = fixture(tmp_path)
    data = json.loads(source.read_text())
    data['cases'][0]['expected_supported'] = label
    source.write_text(json.dumps(data))
    with pytest.raises(ValueError, match='invalid_expected_label'):
        main('prepare', tmp_path / 'run', source)
