"""Isolated CPU profile contract tests; no model or provider execution."""
import json
import sys
from types import SimpleNamespace

import numpy as np
import pytest

from tools.eval import measure_dense_query_cpu as profile


@pytest.fixture
def prepared(tmp_path, monkeypatch):
    cache = tmp_path / 'cache'
    cache.mkdir()
    model = tmp_path / 'model'
    model.mkdir()
    weight = model / 'model.safetensors'
    weight.write_bytes(b'isolated fake model weights')
    rows = []
    inputs = []
    for i in range(90):
        question = f'Cau hoi goc {i}'
        text = 'query: ' + question
        inputs.append(text)
        rows.append({'id': f'q{i:03}', 'question': question, 'as_of_date': '2026-10-04',
                     'question_sha256': profile.builder.digest(question),
                     'input_sha256': profile.builder.digest(text)})
    pre = {'model_directory': str(model), 'model_pins': {str(weight): profile.builder.sha(weight)},
           'query_rows': rows}
    profile.builder.write(cache / 'preencode-manifest.json', pre)
    for name, count in [('passage-vectors.npy', 5613), ('query-vectors.npy', 90)]:
        matrix = np.zeros((count, 768), dtype=np.float32)
        matrix[:, 0] = 1
        np.save(cache / name, matrix, allow_pickle=False)
    build = {'version': 'fresh-e5-cache-build-v1',
             'preencode_manifest_sha256': profile.builder.sha(cache / 'preencode-manifest.json'),
             'old_vector_reuse': False, 'passage_count': 5613, 'query_count': 90,
             'output_pins': {n: profile.builder.sha(cache / n)
                             for n in ['passage-vectors.npy', 'query-vectors.npy']}}
    profile.builder.write(cache / 'build-manifest.json', build)
    monkeypatch.setattr(profile.builder, 'verify', lambda *args: (pre, ([], inputs)))
    destination = tmp_path / 'profile'
    pin = profile.prepare(cache, destination)['measurement_request_sha256']
    return cache, destination, pin, pre, inputs, weight


def fake_torch(monkeypatch):
    state = {'threads': None, 'interop': None}
    def set_value(key, value):
        state[key] = value
    monkeypatch.setitem(sys.modules, 'torch', SimpleNamespace(
        set_num_threads=lambda x: set_value('threads', x),
        set_num_interop_threads=lambda x: set_value('interop', x),
        get_num_threads=lambda: state['threads'],
        get_num_interop_threads=lambda: state['interop']))
    return state


def test_first30_frozen_original_queries_only(prepared):
    _, dest, pin, pre, inputs, _ = prepared
    request, _ = profile.request_verify(dest, pin)
    assert request['query_rows'] == pre['query_rows'][:30]
    assert request['formatted_queries'] == inputs[:30]
    assert request['warmup'] == {'id': 'q000', 'count': 1}
    assert request['device'] == 'cpu'
    assert request['retry_count'] == request['provider_calls'] == 0
    assert all(set(r) == {'id', 'question', 'as_of_date', 'question_sha256', 'input_sha256'}
               for r in request['query_rows'])
    assert 'not actual Daytona' in request['limits'][0]


def test_measure_exact31_single_encodes_and_local_limits(prepared, monkeypatch):
    _, dest, pin, pre, inputs, _ = prepared
    state = fake_torch(monkeypatch)
    calls = []
    constructors = []
    class Model:
        def __init__(self, path, **kwargs):
            constructors.append((path, kwargs))
        def encode(self, texts, **kwargs):
            calls.append((texts, kwargs))
            matrix = np.zeros((1, 768), dtype=np.float32)
            matrix[0, 0] = 1
            return matrix
    report = profile.measure(dest, pin, model_factory=Model)
    assert constructors == [(pre['model_directory'], {'device': 'cpu', 'local_files_only': True,
                                                     'trust_remote_code': False})]
    assert state == {'threads': 4, 'interop': 1}
    assert [x[0] for x in calls] == [[inputs[0]]] + [[x] for x in inputs[:30]]
    assert all(x[1] == {'batch_size': 1, 'normalize_embeddings': True,
                        'convert_to_numpy': True, 'show_progress_bar': False} for x in calls)
    assert len(report['rows']) == 30
    assert report['p95_ms'] >= report['p50_ms'] >= 0
    assert report['actual_daytona_throughput_measured'] is False
    assert report['concurrency_measured'] is False
    assert report['provider_calls'] == report['retry_count'] == 0
    assert np.load(dest / 'single-query-vectors.npy').shape == (30, 768)
    with pytest.raises(ValueError, match='immutable_measurement_outputs'):
        profile.measure(dest, pin, model_factory=Model)


@pytest.mark.parametrize('group', ['input_pins', 'code_pins', 'model_pins'])
def test_pin_drift_blocks_measurement(prepared, monkeypatch, group):
    _, dest, _, _, _, _ = prepared
    request = profile.builder.read(dest / 'measurement-request.json')
    request[group][next(iter(request[group]))] = '0' * 64
    (dest / 'measurement-request.json').write_text(json.dumps(request), encoding='utf-8')
    pin = profile.builder.sha(dest / 'measurement-request.json')
    with pytest.raises(ValueError, match=group + '_drift'):
        profile.request_verify(dest, pin)


def test_request_hash_drift(prepared):
    _, dest, _, _, _, _ = prepared
    with pytest.raises(ValueError, match='measurement_request_drift'):
        profile.request_verify(dest, '0' * 64)


@pytest.mark.parametrize('mutation', ['order', 'warmup', 'device'])
def test_rehashed_request_cannot_change_frozen_policy(prepared, mutation):
    _, dest, _, _, _, _ = prepared
    request = profile.builder.read(dest / 'measurement-request.json')
    if mutation == 'order':
        request['query_rows'].reverse()
        request['formatted_queries'].reverse()
    elif mutation == 'warmup':
        request['warmup']['count'] = 2
    else:
        request['device'] = 'cuda'
    (dest / 'measurement-request.json').write_text(json.dumps(request), encoding='utf-8')
    with pytest.raises(ValueError):
        profile.request_verify(dest, profile.builder.sha(dest / 'measurement-request.json'))


@pytest.mark.parametrize('bad', ['shape', 'nan', 'norm'])
def test_invalid_vectors_preserve_absent_outputs(prepared, monkeypatch, bad):
    _, dest, pin, _, _, _ = prepared
    fake_torch(monkeypatch)
    class Model:
        def __init__(self, *args, **kwargs): pass
        def encode(self, *args, **kwargs):
            x = np.zeros((1, 767 if bad == 'shape' else 768), dtype=np.float32)
            if bad == 'nan': x[0, 0] = np.nan
            return x
    with pytest.raises(ValueError):
        profile.measure(dest, pin, model_factory=Model)
    assert not (dest / 'measurement-report.json').exists()
    assert not (dest / 'single-query-vectors.npy').exists()


def test_model_drift_during_encoding_blocks_publication(prepared, monkeypatch):
    _, dest, pin, _, _, weight = prepared
    fake_torch(monkeypatch)
    class Model:
        def __init__(self, *args, **kwargs): pass
        def encode(self, *args, **kwargs):
            weight.write_bytes(b'drift during fake encode')
            x = np.zeros((1, 768), dtype=np.float32)
            x[0, 0] = 1
            return x
    with pytest.raises(ValueError, match='model_pins_drift'):
        profile.measure(dest, pin, model_factory=Model)
    assert not (dest / 'measurement-report.json').exists()
    assert not (dest / 'single-query-vectors.npy').exists()


def test_cache_and_profile_create_only(prepared):
    cache, dest, _, _, _, _ = prepared
    with pytest.raises(ValueError, match='immutable_profile_exists'):
        profile.prepare(cache, dest)
    with (cache / 'query-vectors.npy').open('ab') as f:
        f.write(b'drift')
    with pytest.raises(ValueError, match='cache_vector_drift'):
        profile.cache_verify(cache, profile.builder.sha(cache / 'preencode-manifest.json'))
