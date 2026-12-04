"""Window cache tests use deterministic fake tokenizers/models, no inference."""
import json
from pathlib import Path

import numpy as np
import pytest

from tools.eval import build_body_window_cache as window


class Tokenizer:
    is_fast = True
    def __call__(self, text, **kwargs):
        offsets = [(i, i + 1) for i, c in enumerate(text) if not c.isspace()]
        result = {'input_ids': list(range(len(offsets) + (2 if kwargs.get('add_special_tokens') else 0)))}
        if kwargs.get('return_offsets_mapping'):
            result['offset_mapping'] = offsets
        return result


@pytest.mark.parametrize('length, expected', [(1, 1), (384, 1), (385, 2), (704, 2), (705, 3)])
def test_exact_body_windows_stride_and_coverage(length, expected):
    body = ' \n' + 'ắ' * length + '\n '
    rows, inputs = window.windows({'chunk_id': 'c', 'text': body, 'enriched_text': 'FORBIDDEN'}, Tokenizer())
    assert len(rows) == expected
    assert [r['body_token_start'] for r in rows] == list(range(0, expected * 320, 320))
    covered = set()
    for row, text in zip(rows, inputs):
        piece = body[row['start']:row['end']]
        assert text == 'passage: ' + piece
        assert row['window_sha256'] == window.base.digest(piece)
        assert row['input_sha256'] == window.base.digest(text)
        assert row['body_token_count'] <= 384
        assert row['formatted_token_count'] <= 512
        assert 'FORBIDDEN' not in text
        covered.update(range(row['start'], row['end']))
    assert all(i in covered for i, c in enumerate(body) if not c.isspace())


def test_64_window_cap_fails_without_tail_discard():
    with pytest.raises(ValueError, match='window_cap_no_tail_discard'):
        window.windows({'chunk_id': 'c', 'text': 'a' * (320 * 64 + 385)}, Tokenizer())


def test_slow_or_invalid_offsets_fail():
    class Slow(Tokenizer): is_fast = False
    with pytest.raises(ValueError, match='fast_tokenizer_required'):
        window.windows({'chunk_id': 'c', 'text': 'law'}, Slow())
    class Invalid(Tokenizer):
        def __call__(self, text, **kwargs):
            return {'input_ids': [1], 'offset_mapping': [(0, len(text) + 1)]}
    with pytest.raises(ValueError, match='body_token_offsets'):
        window.windows({'chunk_id': 'c', 'text': 'law'}, Invalid())


def test_retokenized_formatted_over512_fails_no_truncation():
    class LongPrefix(Tokenizer):
        def __call__(self, text, **kwargs):
            x = super().__call__(text, **kwargs)
            if text.startswith('passage: '): x['input_ids'] = [1] * 513
            return x
    with pytest.raises(ValueError, match='window_retokenized_limit_no_truncation'):
        window.windows({'chunk_id': 'c', 'text': 'law'}, LongPrefix())


def test_midword_retoken_shrink_preserves_terminal_tail_on_next_grid():
    class SubwordBoundary(Tokenizer):
        def __call__(self, text, **kwargs):
            result = super().__call__(text, **kwargs)
            if not kwargs.get('return_offsets_mapping') and text.startswith('x'):
                result['input_ids'].append(999)
            return result
    body = '^' + 'x' * 703
    rows, inputs = window.windows({'chunk_id': 'terminal', 'text': body}, SubwordBoundary())
    assert len(rows) == 3
    assert [r['body_token_start'] for r in rows] == [0, 320, 640]
    assert rows[1]['nominal_body_token_end'] == 704
    assert rows[1]['body_token_end'] == 703
    assert rows[1]['end_shrink_token_count'] == 1
    assert rows[2]['body_token_end'] == 704
    assert rows[-1]['end'] == len(body)
    assert all(r['body_token_count'] <= 384 for r in rows)
    assert inputs[1] == 'passage: ' + body[320:703]


@pytest.fixture
def prepared(tmp_path, monkeypatch):
    model = tmp_path / window.base.MODEL_REL
    model.mkdir(parents=True)
    (model / 'model.safetensors').write_bytes(b'fake-local-weight')
    monkeypatch.setattr(window.base, 'WEIGHT_SHA', window.base.sha(model / 'model.safetensors'))
    modelpins = {str((model / 'model.safetensors').resolve()): window.base.sha(model / 'model.safetensors')}
    chunks = [{'chunk_id': 'a', 'text': 'Original body', 'enriched_text': 'WRONG GENERATED TEXT'},
              {'chunk_id': 'b', 'text': 'ắ' * 705}]
    monkeypatch.setattr(window, 'sources', lambda root: chunks)
    monkeypatch.setattr(window.base, 'BASE_PINS', {})
    for name in (window.PROTOCOL, 'traffic_eval/retrieval/embedding_vector_ablation.py',
                 'traffic_corpus/chunking/bm25.py'):
        p = tmp_path / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text('frozen fixture', encoding='utf-8')
    cache = tmp_path / 'old'
    cache.mkdir()
    q = np.zeros((90, 768), dtype=np.float32)
    q[:, 0] = 1
    np.save(cache / 'query-vectors.npy', q, allow_pickle=False)
    old = {'model_pins': modelpins, 'dimension': 768, 'model_revision': 'pinned',
           'query_rows': [{'id': f'q{i}', 'question': f'Original {i}', 'as_of_date': None,
                           'question_sha256': window.base.digest(f'Original {i}'),
                           'input_sha256': window.base.digest(f'query: Original {i}')} for i in range(90)]}
    oldpins = {str((cache / 'query-vectors.npy').resolve()): window.base.sha(cache / 'query-vectors.npy')}
    monkeypatch.setattr(window, 'old_query_proof', lambda *args: (old, oldpins))
    dest = tmp_path / 'new'
    result = window.prepare(tmp_path, dest, cache, lambda model: Tokenizer())
    return dest, result['preencode_manifest_sha256'], chunks, old, cache


def test_manifest_pins_original_body_offsets_and_query_identity(prepared):
    dest, pin, chunks, old, _ = prepared
    m, inputs = window.verify(dest, pin, lambda model: Tokenizer())
    assert m['query_rows'] == old['query_rows']
    assert m['old_passage_vector_reuse'] is False
    assert m['labels_used_for_encoding'] is False
    assert len(inputs) == 4
    assert [r['window_index'] for r in m['window_rows']] == list(range(4))
    assert m['parent_rows'][1]['window_indices'] == [1, 2, 3]
    assert 'WRONG GENERATED TEXT' not in ''.join(inputs)
    assert m['parent_rows'][0]['body_sha256'] == window.base.digest(chunks[0]['text'])


def test_encode_only_windows_byte_identical_query_reuse(prepared):
    dest, pin, _, _, cache = prepared
    calls = []
    class Model:
        tokenizer = Tokenizer()
        def __init__(self, model, **kwargs):
            assert kwargs == {'device': 'cuda', 'local_files_only': True, 'trust_remote_code': False}
        def encode(self, texts, **kwargs):
            calls.append((texts, kwargs))
            x = np.zeros((len(texts), 768), dtype=np.float32)
            x[:, 0] = 1
            return x
    report = window.encode(dest, pin, model_factory=Model, tokenizer_factory=lambda model: Tokenizer())
    assert len(calls) == 1
    assert all(s.startswith('passage: ') for s in calls[0][0])
    assert calls[0][1]['show_progress_bar'] is True
    assert calls[0][1]['batch_size'] == 4
    assert (dest / 'query-vectors.npy').read_bytes() == (cache / 'query-vectors.npy').read_bytes()
    assert report['new_query_encoding_calls'] == report['provider_calls'] == 0
    assert report['query_vectors_byte_identical'] is True
    assert report['truncated_inputs'] == 0
    with pytest.raises(ValueError, match='immutable_encoding_outputs'):
        window.encode(dest, pin, model_factory=Model, tokenizer_factory=lambda model: Tokenizer())


def test_source_drift_after_prepare(prepared):
    dest, pin, chunks, _, _ = prepared
    chunks[0]['text'] += ' CHANGED'
    with pytest.raises(ValueError, match='window_source_offset_drift'):
        window.verify(dest, pin, lambda model: Tokenizer())


@pytest.mark.parametrize('group', ['code_pins', 'model_pins', 'input_pins', 'old_query_cache_pins'])
def test_hash_guard_every_dependency(prepared, group):
    dest, _, _, _, _ = prepared
    manifest = window.base.read(dest / 'preencode-manifest.json')
    first = next(iter(manifest[group]))
    manifest[group][first] = '0' * 64
    (dest / 'preencode-manifest.json').write_text(json.dumps(manifest), encoding='utf-8')
    with pytest.raises(ValueError, match=group + '_drift'):
        window.verify(dest, window.base.sha(dest / 'preencode-manifest.json'), lambda model: Tokenizer())


def test_drift_during_encode_prevents_outputs(prepared):
    dest, pin, chunks, _, _ = prepared
    class Model:
        tokenizer = Tokenizer()
        def __init__(self, *args, **kwargs): pass
        def encode(self, texts, **kwargs):
            chunks[0]['text'] += ' drift'
            x = np.zeros((len(texts), 768), dtype=np.float32)
            x[:, 0] = 1
            return x
    with pytest.raises(ValueError, match='window_source_offset_drift'):
        window.encode(dest, pin, model_factory=Model, tokenizer_factory=lambda model: Tokenizer())
    assert not (dest / 'window-vectors.npy').exists()
    assert not (dest / 'build-manifest.json').exists()


@pytest.mark.parametrize('bad', ['shape', 'nan', 'norm'])
def test_bad_vectors_never_publish(prepared, bad):
    dest, pin, _, _, _ = prepared
    class Model:
        tokenizer = Tokenizer()
        def __init__(self, *args, **kwargs): pass
        def encode(self, texts, **kwargs):
            x = np.zeros((len(texts), 767 if bad == 'shape' else 768), dtype=np.float32)
            if bad == 'nan': x[:, 0] = np.nan
            return x
    with pytest.raises(ValueError):
        window.encode(dest, pin, model_factory=Model, tokenizer_factory=lambda model: Tokenizer())
    assert not (dest / 'window-vectors.npy').exists()


def test_manifest_policy_and_hash_guard(prepared):
    dest, pin, _, _, _ = prepared
    with pytest.raises(ValueError, match='preencode_manifest_drift'):
        window.verify(dest, '0' * 64, lambda model: Tokenizer())
    manifest = window.base.read(dest / 'preencode-manifest.json')
    manifest['stride'] = 321
    (dest / 'preencode-manifest.json').write_text(json.dumps(manifest), encoding='utf-8')
    with pytest.raises(ValueError, match='window_policy_drift'):
        window.verify(dest, window.base.sha(dest / 'preencode-manifest.json'), lambda model: Tokenizer())


@pytest.mark.parametrize('mutation', ['none', 'float64', 'hash', 'normalize', 'query_input', 'old_reuse'])
def test_reused_query_proof_rejects_unsupported_cache(tmp_path, monkeypatch, mutation):
    old = {'normalize_embeddings': mutation != 'normalize', 'dtype': 'float32',
           'max_seq_length': 512, 'query_prefix': 'query: ', 'query_rows': [{'id': 'original'}]}
    (tmp_path / 'preencode-manifest.json').write_text('{}', encoding='utf-8')
    q = np.zeros((90, 768), dtype=np.float64 if mutation == 'float64' else np.float32)
    q[:, 0] = 1
    np.save(tmp_path / 'query-vectors.npy', q, allow_pickle=False)
    build = {'version': 'fresh-e5-cache-build-v1', 'dimension': 768, 'query_count': 90,
             'preencode_manifest_sha256': window.base.sha(tmp_path / 'preencode-manifest.json'),
             'old_vector_reuse': mutation == 'old_reuse',
             'output_pins': {'query-vectors.npy': ('0' * 64 if mutation == 'hash' else
                                                 window.base.sha(tmp_path / 'query-vectors.npy'))}}
    window.base.write(tmp_path / 'build-manifest.json', build)
    monkeypatch.setattr(window.base, 'verify', lambda *args: (old, ([], [], [],
                        [{'id': 'different'}] if mutation == 'query_input' else old['query_rows'])))
    if mutation == 'none':
        m, pins = window.old_query_proof(tmp_path)
        assert m == old
        assert len(pins) == 3
    else:
        with pytest.raises(ValueError):
            window.old_query_proof(tmp_path)
