"""Independent body-window isolation checks without actual tokenizer/model inference."""
import copy
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys

import numpy as np
import pytest

from tools.eval import build_body_window_cache as builder
from tools.eval.body_window_retrieval import rank_parent_windows, validate_parent_windows


class CharacterTokenizer:
    is_fast = True

    def __call__(self, text, **kwargs):
        assert kwargs['truncation'] is False
        result = {'input_ids': list(range(len(text) + (2 if kwargs['add_special_tokens'] else 0)))}
        if kwargs.get('return_offsets_mapping'):
            result['offset_mapping'] = [(i, i + 1) for i in range(len(text))]
        return result


def test_original_unicode_only_complete_offsets_and_no_metadata_embedding():
    body = '  Điều 1: xe máy 🚗 a\u0301; \n' * 50 + ' KẾT THÚC pháp luật.  '
    chunk = {'chunk_id': 'D::dieu_1::0001', 'text': body, 'title': 'DO_NOT_EMBED_TITLE',
             'enriched_text': 'DO_NOT_EMBED_ENRICHED', 'topics': ['DO_NOT_EMBED_TOPICS']}
    original = copy.deepcopy(chunk)
    rows, inputs = builder.windows(chunk, CharacterTokenizer())
    assert chunk == original
    assert len(rows) > 1
    covered = set()
    for index, (row, formatted) in enumerate(zip(rows, inputs)):
        exact = body[row['start']:row['end']]
        assert formatted == 'passage: ' + exact
        assert row['body_token_start'] == index * 320
        assert row['body_token_end'] - row['body_token_start'] <= 384
        assert row['body_token_count'] <= 384
        assert row['formatted_token_count'] <= 512
        assert row['window_sha256'] == hashlib.sha256(exact.encode('utf-8')).hexdigest()
        assert row['input_sha256'] == hashlib.sha256(formatted.encode('utf-8')).hexdigest()
        covered.update(range(row['start'], row['end']))
    assert all(i in covered for i, char in enumerate(body) if not char.isspace())
    assert rows[0]['start'] == 0 and rows[-1]['end'] == len(body)


def test_excess_windows_fail_without_dropping_any_tail():
    with pytest.raises(ValueError, match='window_cap_no_tail_discard'):
        builder.windows({'chunk_id': 'D', 'text': 'a' * (320 * 65)}, CharacterTokenizer())


def test_approved_end_shrink_keeps_grid_and_adds_terminal_window():
    class BoundaryRetokenization(CharacterTokenizer):
        def __call__(self, text, **kwargs):
            result = super().__call__(text, **kwargs)
            if not kwargs.get('return_offsets_mapping') and text.startswith('!'):
                result['input_ids'].append(1)
            return result
    body = 'a' * 320 + '!' + 'a' * 383
    assert len(body) == 704
    rows, inputs = builder.windows({'chunk_id': 'D', 'text': body}, BoundaryRetokenization())
    assert [r['body_token_start'] for r in rows] == [0, 320, 640]
    assert rows[1]['nominal_body_token_end'] == 704
    assert rows[1]['body_token_end'] == 703
    assert rows[1]['end_shrink_token_count'] == 1
    assert rows[1]['body_token_count'] == 384
    assert rows[-1]['end'] == 704
    covered = {i for r in rows for i in range(r['start'], r['end'])}
    assert covered == set(range(len(body)))
    assert all(formatted == 'passage: ' + body[r['start']:r['end']] for r, formatted in zip(rows, inputs))


def test_extreme_shrink_cannot_leave_hidden_grid_gap():
    class BadBoundaryInflation(CharacterTokenizer):
        def __call__(self, text, **kwargs):
            result = super().__call__(text, **kwargs)
            if not kwargs.get('return_offsets_mapping') and text.startswith('!'):
                result['input_ids'] += [1] * 70
            return result
    body = 'a' * 320 + '!' + 'a' * 579
    with pytest.raises(ValueError, match='nonwhite_character_coverage_gap'):
        builder.windows({'chunk_id': 'D', 'text': body}, BadBoundaryInflation())


def test_retokenized_prefix_budget_cannot_silently_truncate():
    class OverlargePrefix(CharacterTokenizer):
        def __call__(self, text, **kwargs):
            result = super().__call__(text, **kwargs)
            if text.startswith('passage: '):
                result['input_ids'] += [1] * 512
            return result
    with pytest.raises(ValueError, match='window_retokenized_limit_no_truncation'):
        builder.windows({'chunk_id': 'D', 'text': 'xe máy'}, OverlargePrefix())


def test_offsets_cannot_omit_a_nonwhite_tail():
    class MissingTail(CharacterTokenizer):
        def __call__(self, text, **kwargs):
            result = super().__call__(text, **kwargs)
            if kwargs.get('return_offsets_mapping'):
                result['offset_mapping'] = result['offset_mapping'][:1]
                result['input_ids'] = result['input_ids'][:1]
            # Retokenization sees the entire tail and rejects the fake short span.
            return result
    with pytest.raises(ValueError, match='window_retokenized_limit_no_truncation'):
        builder.windows({'chunk_id': 'D', 'text': 'a' * 500}, MissingTail())


def test_construct_global_indices_parent_hashes_and_source_unchanged():
    chunks = [{'chunk_id': 'D1', 'text': 'a' * 500}, {'chunk_id': 'D2', 'text': 'Xe máy'}]
    before = copy.deepcopy(chunks)
    rows, inputs, parents = builder.construct(chunks, CharacterTokenizer())
    assert chunks == before
    assert [r['window_index'] for r in rows] == list(range(len(rows)))
    assert [r['window_ordinal'] for r in rows if r['chunk_id'] == 'D1'] == [0, 1]
    assert parents[0]['window_indices'] == [0, 1] and parents[1]['window_indices'] == [2]
    assert all(p['nonwhite_character_coverage'] == 1. for p in parents)
    assert len(inputs) == len(rows)


def test_parent_max_is_not_average_or_window_count_weighted_and_no_gold():
    vectors = np.array([[1., 0.], [0., 1.], [1., 0.]], dtype=np.float32)
    rows = [{'window_index': 0, 'window_ordinal': 0, 'chunk_id': 'z'},
            {'window_index': 1, 'window_ordinal': 1, 'chunk_id': 'z'},
            {'window_index': 2, 'window_ordinal': 0, 'chunk_id': 'a'}]
    index = validate_parent_windows(vectors, rows, ['z', 'a'], 2)
    ranked = rank_parent_windows(vectors, np.array([1., 0.], dtype=np.float32), index)
    assert [(r['chunk_id'], r['score']) for r in ranked] == [('a', 1.), ('z', 1.)]
    assert ranked[1]['winning_window_index'] == 0
    rows[0]['required_facts'] = ['Gold not allowed']
    with pytest.raises(ValueError, match='Gold_fields_not_retrieval_inputs'):
        validate_parent_windows(vectors, rows, ['z', 'a'], 2)


@pytest.mark.parametrize('name', ['preencode-manifest.json'])
def test_prepare_create_only_before_actual_tokenizer_load(tmp_path, name):
    destination = tmp_path / 'frozen'
    destination.mkdir()
    (destination / name).write_bytes(b'keep')
    def forbidden(*args):
        raise AssertionError('Actual tokenizer/model must not load')
    with pytest.raises(ValueError, match='immutable_cache_exists'):
        builder.prepare(tmp_path, destination, tokenizer_factory=forbidden)
    assert (destination / name).read_bytes() == b'keep'


def test_staged_worker_imports_pinned_siblings_without_model_or_serving_calls(tmp_path):
    root = Path(__file__).resolve().parents[1]
    files = {'body_window_retrieval_benchmark.py': 'tools/eval/body_window_retrieval_benchmark.py',
        'body_window_retrieval.py': 'tools/eval/body_window_retrieval.py',
        'channel_diversity_allocation.py': 'traffic_rag/runtime/channel_diversity_allocation.py',
        'benchmark_reranker_ab.py': 'tools/eval/benchmark_reranker_ab.py'}
    for name, source in files.items():
        shutil.copyfile(root / source, tmp_path / name)
    code = """
import runpy, sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
ns = runpy.run_path(str(Path(sys.argv[1]) / 'body_window_retrieval_benchmark.py'))
assert Path(ns['allocation'].__file__).resolve().parent == Path(sys.argv[1]).resolve()
assert ns['rank_parent_windows'].__module__ == 'body_window_retrieval'
assert ns['ARMS'] == ('baseline', 'candidate_i', 'candidate_j')
assert callable(ns['run'])
print('body-window-import-isolation-pass')
"""
    result = subprocess.run([sys.executable, '-B', '-c', code, str(tmp_path)],
        env=dict(os.environ, PYTHONPATH=str(root), PYTHONDONTWRITEBYTECODE='1'),
        cwd=tmp_path, capture_output=True, text=True, timeout=40)
    assert result.returncode == 0, result.stderr
    assert 'body-window-import-isolation-pass' in result.stdout
