import json
from tools.data.train432_readiness_artifacts import snapshot, verify_snapshot, encode


def test_status_only_snapshot_cannot_satisfy_dataset_contract(tmp_path):
    source = tmp_path / 'source.txt'
    source.write_text('pinned', encoding='utf-8')
    # Use project-local test fixture because production deliberately confines
    # snapshot references to the repository root.
    from tools.data.all33_answer_units import ROOT
    import tempfile
    with tempfile.TemporaryDirectory(dir=ROOT / 'reports', prefix='readiness-test-') as directory:
        from pathlib import Path
        fixture = Path(directory)
        input_path = fixture / 'input.txt'
        input_path.write_text('pinned', encoding='utf-8')
        out = fixture / 'output'
        snapshot(out, {'STATUS.json': encode({'gate': 'PASS'})}, [input_path])
        assert verify_snapshot(out) == []
        assert f'snapshot_output_set_mismatch:{out.name}' in verify_snapshot(out, {'STATUS.json', 'questions.jsonl'})


def test_malformed_snapshot_returns_hold_instead_of_crashing(tmp_path):
    (tmp_path / 'manifest.json').write_text('[]', encoding='utf-8')
    assert verify_snapshot(tmp_path) == [f'snapshot_schema_invalid:{tmp_path.name}']
    (tmp_path / 'manifest.json').write_text(json.dumps({'schema': 'train432-readiness-snapshot-v1', 'input_hashes': [], 'output_hashes': {}}), encoding='utf-8')
    assert verify_snapshot(tmp_path) == [f'snapshot_hash_map_invalid:{tmp_path.name}']
