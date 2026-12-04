"""Independent replay checks; no model/provider/remote execution."""
import copy

import numpy as np
import pytest

from tools.eval import finalize_body_window_benchmark as f


def fixture(arm='candidate_i', count=3):
    records = [{'chunk_id': cid, 'text': 'exact source ' + cid} for cid in
               ['c', 'a', 'b'] + [f'x{i:02}' for i in range(max(0, count - 3))]]
    corpus = {r['chunk_id']: r for r in records}
    vectors = np.array([[0., 1.], [1., 0.], [1., 0.], [0., 1.]] + [[1., 0.] for _ in records[3:]], dtype=np.float32)
    window_rows = [{'window_index': i, 'chunk_id': cid, 'window_ordinal': ordinal}
                   for i, (cid, ordinal) in enumerate([('c', 0), ('c', 1), ('a', 0), ('b', 0)] + [(r['chunk_id'], 0) for r in records[3:]])]
    index = f.validate_parent_windows(vectors, window_rows, list(corpus), dimension=2)
    query = np.array([1., 0.], dtype=np.float32)
    dense = f.rank_parent_windows(vectors, query, index)
    lexical = list(corpus)
    original = records
    semantic = [corpus[r['chunk_id']] for r in dense]
    pool = original if arm == 'baseline' else (f.allocation.balanced_rrf(original, semantic)
                                              if arm == 'candidate_i' else f.allocation.reserve_dense_only(original, semantic))
    ids = [r['chunk_id'] for r in pool]
    raw = [{'chunk_id': cid, 'source_rank': i + 1, 'reranker_score': float(9 - i)} for i, cid in enumerate(ids)]
    case = {'id': 'q', 'question': 'Original natural question', 'as_of_date': '2026-06-24'}
    pack = {'id': 'q', 'question': case['question'], 'as_of_date': case['as_of_date'], 'trusted_context': [],
            'semantic_coverage_verified': False, 'dense_date_filter_applied': False,
            'dense_channel_used': arm != 'baseline',
            'full_channel_pool_ids': {'original': lexical, 'window_dense': [r['chunk_id'] for r in dense]},
            'window_dense_by_rank': dense,
            'allocation_provenance': {r['chunk_id']: r.get('allocation_provenance') for r in pool},
            'retrieval': {'candidate_pool_ids': ids, 'retrieved_chunk_ids': ids[:20], 'variant': arm,
                          'query_date': case['as_of_date'], 'latency_ms': 6.,
                          'reranker': {'applied': True, 'fallback': None, 'latency_ms': 5.}},
            'reranker_ranked_rows': raw[:20], 'reranker_raw_score_scope': 'returned_top20_only',
            'full_pool_raw_scores_available': False, 'raw_scores_used_for_final': True,
            'novelty_counts': {'dense_only_full_channel': 0, 'dense_only_in_pool': 0, 'dense_only_in_top20': 0},
            'latency_components_ms': {'lexical': 1., 'dense_preencoded_search': 0., 'allocation': 0., 'reranker': 5.}}
    prior = {'retrieval': {'candidate_pool_ids': lexical.copy(), 'retrieved_chunk_ids': lexical[:20]}}
    return pack, case, corpus, vectors, query, index, arm, prior


@pytest.mark.parametrize('arm', f.ARMS)
def test_replay_all_source_only_policies(arm):
    assert f.verify_pack(*fixture(arm)) == {'window_candidates': 3, 'pool_candidates': 3, 'final_sources': 3}


@pytest.mark.parametrize('mutation,match', [
    ('score', 'window_max_cosine'), ('winner', 'window_winner_provenance'), ('denseorder', 'window_dense_rank'),
    ('lexical', 'lexical_full90'), ('pool', 'allocation_pool'), ('provenance', 'allocation_provenance'),
    ('query', 'question_date_context'), ('date', 'question_date_context'), ('context', 'question_date_context'),
    ('semantic', 'unsupported_semantic'), ('rawmissing', 'returned_reranker'), ('rawrank', 'reranker_raw_score'),
    ('rawscore', 'reranker_score_rank'), ('nan', 'reranker_raw_score'), ('latency', 'latency_sum'),
    ('unknown', 'invalid_rank_or_channel')])
def test_replay_rejects_drift(mutation, match):
    values = fixture()
    p = values[0]
    if mutation == 'score': p['window_dense_by_rank'][0]['score'] -= .01
    elif mutation == 'winner': p['window_dense_by_rank'][1]['winning_window_index'] = 0
    elif mutation == 'denseorder': p['full_channel_pool_ids']['window_dense'].reverse()
    elif mutation == 'lexical': p['full_channel_pool_ids']['original'] = list(reversed(p['full_channel_pool_ids']['original']))
    elif mutation == 'pool': p['retrieval']['candidate_pool_ids'] = list(reversed(p['retrieval']['candidate_pool_ids']))
    elif mutation == 'provenance': p['allocation_provenance']['a'] = None
    elif mutation == 'query': p['question'] = 'different'
    elif mutation == 'date': p['as_of_date'] = None
    elif mutation == 'context': p['trusted_context'] = ['invented']
    elif mutation == 'semantic': p['semantic_coverage_verified'] = True
    elif mutation == 'rawmissing': p['reranker_ranked_rows'].pop()
    elif mutation == 'rawrank': p['reranker_ranked_rows'][0]['source_rank'] = 3
    elif mutation == 'rawscore': p['reranker_ranked_rows'][0]['reranker_score'] = -1
    elif mutation == 'nan': p['reranker_ranked_rows'][0]['reranker_score'] = float('nan')
    elif mutation == 'latency': p['retrieval']['latency_ms'] += 1
    elif mutation == 'unknown': p['retrieval']['retrieved_chunk_ids'] = ['injected']
    with pytest.raises(ValueError, match=match): f.verify_pack(*values)


def test_applied_fallback_or_overbudget_rejected():
    v = fixture()
    v[0]['retrieval']['reranker']['fallback'] = 'unexpected'
    with pytest.raises(ValueError, match='applied_reranker_policy'): f.verify_pack(*v)
    v = fixture()
    v[0]['retrieval']['reranker']['latency_ms'] = 5001
    with pytest.raises(ValueError, match='applied_reranker_policy'): f.verify_pack(*v)


def test_fallback_preserved_but_cannot_fake_sorted_rank():
    v = fixture()
    v[0]['retrieval']['reranker'] = {'applied': False, 'fallback': 'latency_budget_exceeded', 'latency_ms': 5001.}
    v[0]['raw_scores_used_for_final'] = False
    v[0]['reranker_ranked_rows'] = [{'chunk_id': cid} for cid in v[0]['retrieval']['retrieved_chunk_ids']]
    f.verify_pack(*v)
    v[0]['retrieval']['retrieved_chunk_ids'] = list(reversed(v[0]['retrieval']['retrieved_chunk_ids']))
    with pytest.raises(ValueError, match='fallback_not_original_pool_order'): f.verify_pack(*v)


def test_unchanged_gates_and_exact_vs_canonical_misses():
    summary = {'stable_recall_at_20': .994, 'stable_all_hit_at_10': .89,
               'stable_mrr_at_10': .9, 'stable_ndcg_at_10': .8, 'reranker_fallbacks': 0}
    row = {'id': 'q', 'expected': ['DOC::dieu_1::0001'], 'pre_rerank_top50': ['DOC::dieu_1::0002'],
           'post_rerank': ['DOC::dieu_1::0002']}
    result = {'summary': {a: copy.deepcopy(summary) for a in f.ARMS},
              'rows': {a: [copy.deepcopy(row)] for a in f.ARMS}}
    gates, misses = f.gates_and_misses(result, {'DOC::dieu_1::0002': {}})
    assert gates['candidate_i']['recall20_ge_99pct'] is True
    assert gates['candidate_i']['allhit10_ge_90pct'] is False
    assert misses['candidate_i'][0]['exact_missing_top10'] == row['expected']
    assert misses['candidate_i'][0]['stable_missing_top10'] == []
    result['summary']['candidate_j']['reranker_fallbacks'] = 1
    assert f.gates_and_misses(result, {})[0]['candidate_j']['no_reranker_fallback'] is False


@pytest.mark.parametrize('name', ['verification.json', 'RESULT.md'])
def test_create_only_preserves_output(tmp_path, name):
    (tmp_path / name).write_bytes(b'preserved')
    with pytest.raises(ValueError, match='immutable_result_exists'): f.finalize(tmp_path)
    assert (tmp_path / name).read_bytes() == b'preserved'


def test_returned_scores_do_not_require_full_pool_or_claim_cutoff_proof():
    v = fixture(count=30)
    assert len(v[0]['retrieval']['candidate_pool_ids']) == 30
    assert len(v[0]['reranker_ranked_rows']) == 20
    assert f.verify_pack(*v)['final_sources'] == 20
    v[0]['full_pool_raw_scores_available'] = True
    with pytest.raises(ValueError, match='unsupported_raw_score_scope'): f.verify_pack(*v)


def provenance_fixture(monkeypatch):
    from pathlib import Path
    from tools.eval import body_window_retrieval_benchmark as w
    from tools.eval import run_body_window_benchmark_daytona as runner
    files = runner.input_files()
    pins = {n: 'hash:' + n for n in files}
    pins['cache-v1/preencode-manifest.json'] = w.PRE_SHA
    pathpins = {str(p): pins[n] for n, p in files.items()}
    pathpins[str(Path(runner.__file__))] = 'runner-pin'
    monkeypatch.setattr(f, 'digest', lambda p: pathpins[str(p)])
    models = {'/live/models/model-int8.onnx': w.ONNX_SHA, '/live/models/tokenizer.json': w.TOKENIZER_SHA}
    code = {'/live/app/current/traffic_rag/runtime/retriever.py': w.RETRIEVER_SHA,
            '/live/app/current/traffic_rag/runtime/onnx_reranker.py': w.ONNX_CODE_SHA}
    baseline = {'input_provenance': {'inputs': models, 'code_pins': code.copy(),
                'configs': {'baseline_retriever': {'chunks_path': '/old/corpus.jsonl', 'variant': 'bm25_safe_router'}}}}
    remote = runner.REMOTE
    request = {'input_pins': pins, 'remote_root': remote, 'runner_sha256': 'runner-pin',
               'model_sha': w.ONNX_SHA, 'tokenizer_sha': w.TOKENIZER_SHA, 'retriever_sha': w.RETRIEVER_SHA,
               'onnx_code_sha': w.ONNX_CODE_SHA, 'provider_calls_in_retrieval': 0,
               'encoding_calls_in_retrieval': 0, 'serving_mutations': 0, 'retries': 0,
               'no_e5_model_upload': True, 'latency_excludes_offline_encoding': True,
               'raw_reranker_scores': 'returned_top20_only_full50_unavailable',
               'ephemeral_progress_file': remote + '/progress.json'}
    result = {'provider_calls_in_retrieval': 0, 'encoding_calls_in_retrieval': 0, 'serving_mutations': 0,
              'reranker_settings': {'batch_size': 4, 'intra_op_threads': 4, 'max_length': 384,
                                   'top_k': 20, 'max_latency_ms': 5000, 'scoring_interface_unchanged': True},
              'input_provenance': {'inputs': {**models, **{remote + '/' + n: pins[n]
                for n in ('corpus.jsonl', 'dev.yaml', 'validation.yaml')}}, 'code_pins': code.copy(),
                'configs': {'baseline_retriever': {'chunks_path': remote + '/corpus.jsonl', 'variant': 'bm25_safe_router'}},
                'retrieval_only_no_generation_or_provider_calls': True,
                'default_as_of_date_not_current_law_validation': True},
              'extra_pins': {remote + '/' + n: pins[n] for n in ('channel_diversity_allocation.py', 'body_window_retrieval_benchmark.py')},
              'cache_pins': {remote + '/cache-v1/' + n: pins['cache-v1/' + n] for n in runner.CACHE_NAMES},
              'conditional_preflight_pins': {remote + '/' + n: pins[n] for n in ('union-preflight.json', 'window-dense-ranks.json')},
              'latency_scope': 'preencoded window-parent max search + lexical/allocation/rerank; excludes offline encoding; NOT live dense/chat latency'}
    return result, request, files, baseline


def test_complete_fixed_provenance_matches(monkeypatch):
    f.verify_provenance(*provenance_fixture(monkeypatch))


@pytest.mark.parametrize('drift, error', [('provider', 'unexpected_provider'), ('threads', 'isolated_actual'),
    ('onnxcode', 'model_runtime'), ('tokenizer', 'worker_input'), ('cache', 'remote_body'),
    ('conditional', 'conditional_union'), ('runtime', 'live_serving'), ('scope', 'staging_policy'),
    ('config', 'baseline_live'), ('latency', 'unsupported_live')])
def test_provenance_drift_safe_failure(monkeypatch, drift, error):
    values = provenance_fixture(monkeypatch)
    r, request = values[:2]
    if drift == 'provider': r['provider_calls_in_retrieval'] = 1
    elif drift == 'threads': r['reranker_settings']['intra_op_threads'] = 8
    elif drift == 'onnxcode': request['onnx_code_sha'] = 'wrong'
    elif drift == 'tokenizer': r['input_provenance']['inputs']['/live/models/tokenizer.json'] = 'wrong'
    elif drift == 'cache': r['cache_pins'][next(iter(r['cache_pins']))] = 'wrong'
    elif drift == 'conditional': r['conditional_preflight_pins'][next(iter(r['conditional_preflight_pins']))] = 'wrong'
    elif drift == 'runtime': r['input_provenance']['code_pins'][next(iter(r['input_provenance']['code_pins']))] = 'wrong'
    elif drift == 'scope': request['raw_reranker_scores'] = 'full50'
    elif drift == 'config': r['input_provenance']['configs']['baseline_retriever']['variant'] = 'unsafe'
    elif drift == 'latency': r['latency_scope'] = 'live chat latency'
    with pytest.raises(ValueError, match=error): f.verify_provenance(*values)
