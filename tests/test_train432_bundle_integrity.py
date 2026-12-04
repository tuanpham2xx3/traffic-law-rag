import hashlib
import json
import pytest
from tools.data.train432_bundle_runtime import verify_bundle


def test_unmanifested_file_prevents_bundle_acceptance(tmp_path):
    names = {'validation.jsonl', 'config.json', 'runtime.py', 'train.ipynb', 'tokenizer/tokenizer.json', 'base-model/config.json', 'base-model/model.safetensors', 'S150/train-pairs.jsonl', 'S300/train-pairs.jsonl', 'S431/train-pairs.jsonl'}
    hashes = {}
    for name in names:
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b'fixture')
        hashes[name] = hashlib.sha256(b'fixture').hexdigest()
    (tmp_path / 'manifest.json').write_text(json.dumps({'sha256': hashes}), encoding='utf-8')
    assert verify_bundle(tmp_path)['sha256'] == hashes
    (tmp_path / 'secret-test-labels.jsonl').write_text('not allowed', encoding='utf-8')
    with pytest.raises(ValueError, match='unmanifested'):
        verify_bundle(tmp_path)


def test_bundle_manifest_rejects_parent_path_escape(tmp_path):
    (tmp_path / 'manifest.json').write_text(json.dumps({'sha256': {'../outside': '0'*64}}), encoding='utf-8')
    with pytest.raises(ValueError, match='unsafe_path'):
        verify_bundle(tmp_path)
