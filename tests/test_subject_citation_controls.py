import hashlib
import json

import pytest

from tools.eval import subject_citation_controls as controls


def fixture_corpus(tmp_path, monkeypatch):
    body = ('Người lái xe phải đáp ứng sức khỏe theo quy định của pháp luật. '
            'Khi tham gia giao thông phải mang: Giấy phép lái xe phù hợp với loại xe đang điều khiển.')
    corpus = tmp_path / 'corpus.jsonl'
    rows = [{'chunk_id': cid, 'text': body} for cid in (controls.A, controls.B, controls.C, controls.R)]
    corpus.write_text('\n'.join(json.dumps(r, ensure_ascii=False) for r in rows), encoding='utf-8')
    monkeypatch.setattr(controls, 'PIN', hashlib.sha256(corpus.read_bytes()).hexdigest())
    return corpus


def test_six_controls_preserve_actual_citation_variants_and_no_prompt_labels(tmp_path, monkeypatch):
    corpus = fixture_corpus(tmp_path, monkeypatch)
    out = tmp_path / 'out'
    controls.prepare(out, corpus)
    contracts = json.loads((out / 'contracts.json').read_text(encoding='utf-8'))
    assert len(contracts) == 6
    assert sum(not c['cited_ids'] for c in contracts) == 1
    assert all('expected' not in c for c in contracts)
    assert contracts[0]['cited_ids'] == [controls.A]
    assert contracts[1]['cited_ids'] == [controls.R]
    assert contracts[3]['cited_ids'] == [controls.B]
    labels = json.loads((out / 'cases.json').read_text())
    assert sum(c['expected'] == 'covered' for c in labels) == 3
    original = corpus.read_bytes()
    with pytest.raises(ValueError, match='directory_already_used'):
        controls.prepare(out, corpus)
    assert corpus.read_bytes() == original


def test_hash_or_missing_source_quote_fails_before_output_creation(tmp_path, monkeypatch):
    corpus = fixture_corpus(tmp_path, monkeypatch)
    corpus.write_bytes(corpus.read_bytes() + b'\n')
    with pytest.raises(ValueError, match='corpus_hash_drift'):
        controls.prepare(tmp_path / 'out', corpus)
    assert not (tmp_path / 'out').exists()
