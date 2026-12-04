import json
from pathlib import Path

import pytest

from tools.eval import final_acceptance_prepare as mod


def test_freeze_create_only_and_no_remote(tmp_path):
    root = tmp_path / 'freeze'
    result = mod.prepare(root, 'test-sandbox', remote=False)
    data = json.loads((root / 'manifest.json').read_text(encoding='utf-8'))
    assert result['live_verified'] is False
    assert data['gates_full90']['citation_id_recall_min'] == .90
    assert data['budget']['answer_repair_max'] == 1
    assert data['credentials_included'] is False
    assert data['promoted'] is False
    assert data['inputs']
    assert all(len(v) == 64 for v in data['inputs'].values())
    assert not any('.env' in p or '.pem' in p for p in data['inputs'])
    before = (root / 'manifest.json').read_bytes()
    with pytest.raises(ValueError, match='immutable_run_exists'):
        mod.prepare(root, 'test-sandbox', remote=False)
    assert before == (root / 'manifest.json').read_bytes()


def test_safe_error_class_no_sdk_text(monkeypatch):
    from tools.deploy import daytona_fs
    def fail():
        raise RuntimeError('secret credential MUST NOT APPEAR')
    monkeypatch.setattr(daytona_fs, '_client', fail)
    result = mod.live_inventory('sandbox')
    assert result == {'verified': False, 'sandbox_id': 'sandbox', 'error_class': 'RuntimeError'}
