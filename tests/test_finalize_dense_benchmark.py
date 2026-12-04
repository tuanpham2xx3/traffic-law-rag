"""Pure replay regressions: no models, provider calls, remote or serving writes."""
import copy

import numpy as np
import pytest

from tools.eval import finalize_dense_benchmark as finalizer
from traffic_rag.runtime import aspect_allocation as allocation


def fixture(arm='candidate_e'):
    records = [{'chunk_id': x, 'text': 'source ' + x} for x in ['c', 'a', 'b']]
    corpus = {r['chunk_id']: r for r in records}
    vectors = np.array([[1., 0.], [0., 1.], [1., 0.]], dtype=np.float32)
    query = np.array([1., 0.], dtype=np.float32)
    lexical = ['c', 'a', 'b']
    dense, scores = finalizer.dense_top_ids(vectors, query, list(corpus))
    original = [corpus[c] for c in lexical]
    pool = original if arm == 'baseline' else allocation.fuse_channels({'original': original, 'aspect_1': [corpus[c] for c in dense]})
    if arm == 'candidate_f':
        pool = allocation.expand_neighbors(pool, records)
    pool_ids = [p['chunk_id'] for p in pool]
    case = {'id': 'q', 'question': 'Hỏi chung?', 'as_of_date': '2026-06-24'}
    components = {'lexical': 1., 'dense_preencoded_search': 0. if arm == 'baseline' else 2.,
                  'fusion': 0. if arm == 'baseline' else 3., 'expansion': 4. if arm == 'candidate_f' else 0., 'reranker': 5.}
    pack = {'id': 'q', 'question': case['question'], 'as_of_date': case['as_of_date'], 'trusted_context': [],
        'semantic_coverage_verified': False, 'dense_date_filter_applied': False, 'dense_channel_used': arm != 'baseline',
        'channel_semantics': {'original': 'lexical_weight2', 'aspect_1': 'dense_weight1_original_question_only'},
        'full_channel_pool_ids': {'original': lexical, 'aspect_1': dense}, 'dense_cosine_by_rank': scores,
        'allocation_provenance': {r['chunk_id']: r.get('allocation_provenance') for r in pool},
        'retrieval': {'candidate_pool_ids': pool_ids, 'retrieved_chunk_ids': lexical,
            'variant': arm, 'query_date': case['as_of_date'], 'latency_ms': sum(components.values()),
            'reranker': {'applied': True, 'fallback': None, 'latency_ms': 5.}}, 'latency_components_ms': components}
    baseline = {'retrieval': {'candidate_pool_ids': lexical, 'retrieved_chunk_ids': lexical}}
    return pack, case, corpus, list(corpus), vectors, query, arm, baseline


@pytest.mark.parametrize('arm', finalizer.ARMS)
def test_source_only_replay_valid(arm):
    assert finalizer.verify_pack(*fixture(arm)) == {'dense_candidates': 3, 'pool_candidates': 3, 'final_sources': 3}


@pytest.mark.parametrize('mutation,error', [
    ('dense_order', 'dense_rank_or_cosine'), ('dense_score', 'dense_rank_or_cosine'),
    ('lexical', 'full_lexical_baseline_parity'), ('pool', 'rrf_or_neighbour_pool'),
    ('provenance', 'allocation_provenance'), ('date', 'question_date_or_context'),
    ('latency', 'latency_sum'), ('semantic', 'unsupported_semantic'),
    ('outside_final', 'invalid_rank_or_channel'), ('context', 'question_date_or_context')])
def test_replay_rejects_drift(mutation, error):
    values = fixture()
    p = values[0]
    if mutation == 'dense_order': p['full_channel_pool_ids']['aspect_1'].reverse()
    elif mutation == 'dense_score': p['dense_cosine_by_rank'][0] += .001
    elif mutation == 'lexical': p['full_channel_pool_ids']['original'] = ['a', 'c', 'b']
    elif mutation == 'pool': p['retrieval']['candidate_pool_ids'].reverse()
    elif mutation == 'provenance': p['allocation_provenance']['c']['rrf_score'] = 0
    elif mutation == 'date': p['as_of_date'] = None
    elif mutation == 'latency': p['retrieval']['latency_ms'] += 1
    elif mutation == 'semantic': p['semantic_coverage_verified'] = True
    elif mutation == 'outside_final': p['retrieval']['retrieved_chunk_ids'] = ['unknown']
    elif mutation == 'context': p['trusted_context'] = ['invented user fact']
    with pytest.raises(ValueError, match=error): finalizer.verify_pack(*values)


def test_baseline_cost_and_rank_parity_fail_closed():
    values = fixture('baseline')
    values[0]['latency_components_ms']['dense_preencoded_search'] = 1
    with pytest.raises(ValueError, match='baseline_charged_dense'): finalizer.verify_pack(*values)
    values = fixture('baseline')
    values[0]['retrieval']['retrieved_chunk_ids'] = list(reversed(values[0]['retrieval']['retrieved_chunk_ids']))
    with pytest.raises(ValueError, match='baseline_final_rank'): finalizer.verify_pack(*values)


def test_frozen_gates_and_raw_exact_vs_stable_misses():
    summary = {'stable_recall_at_20': .98, 'stable_all_hit_at_10': .91,
        'stable_mrr_at_10': .9, 'stable_ndcg_at_10': .88, 'reranker_fallbacks': 0}
    row = {'id': 'q', 'expected': ['DOC::dieu_1::0001'], 'pre_rerank_top50': ['DOC::dieu_1::0002'],
        'post_rerank': ['DOC::dieu_1::0002']}
    payload = {'summary': {a: copy.deepcopy(summary) for a in finalizer.ARMS},
               'rows': {a: [copy.deepcopy(row)] for a in finalizer.ARMS}}
    gates, misses = finalizer.gates_and_misses(payload, {'DOC::dieu_1::0002': {}})
    assert gates['candidate_e']['recall20_ge_99pct'] is False
    assert gates['candidate_e']['allhit10_ge_90pct'] is True
    assert misses['candidate_e'][0]['exact_missing_top10'] == row['expected']
    assert misses['candidate_e'][0]['stable_missing_top10'] == []
    payload['summary']['candidate_f']['reranker_fallbacks'] = 1
    assert finalizer.gates_and_misses(payload, {})[0]['candidate_f']['no_reranker_fallback'] is False


@pytest.mark.parametrize('existing', ['verification.json', 'RESULT.md'])
def test_create_only_rejects_before_reading_inputs(tmp_path, existing):
    original = b'preserve frozen output'
    (tmp_path / existing).write_bytes(original)
    with pytest.raises(ValueError, match='immutable_result_exists'):
        finalizer.finalize(tmp_path)
    assert (tmp_path / existing).read_bytes() == original


def test_replay_metrics_rejects_pack_and_metric_tampering(monkeypatch):
    monkeypatch.setattr(finalizer, 'validate_sources', lambda *args: {'test': True})
    expected, ranked = ['c'], ['a', 'c']
    meta = {'enabled': True, 'applied': True, 'fallback': None}
    row = {'id': 'q', 'expected': expected, 'pre_rerank_top50': ranked, 'post_rerank': ranked,
        'reranker': meta, 'latency_ms': 5., 'metrics': finalizer.score_ranking(expected, ranked),
        'candidate_pool_metrics': finalizer.score_ranking(expected, ranked, cutoffs=(10, 20, 50))}
    result = {'rows': {a: [copy.deepcopy(row)] for a in finalizer.ARMS},
        'summary': {a: finalizer._summarize([row]) for a in finalizer.ARMS},
        'pool50_summary': {a: row['candidate_pool_metrics'] for a in finalizer.ARMS}}
    pack = {'id': 'q', 'retrieval': {'candidate_pool_ids': ranked, 'retrieved_chunk_ids': ranked,
                                  'reranker': meta, 'latency_ms': 5.}}
    sources = {'arms': {a: {'cases': [copy.deepcopy(pack)]} for a in finalizer.ARMS}}
    finalizer.replay_metrics(result, sources, [], {})
    result['rows']['candidate_e'][0]['metrics']['stable_mrr_at_10'] = 1.
    with pytest.raises(ValueError, match='metric_mismatch'): finalizer.replay_metrics(result, sources, [], {})
    result['rows']['candidate_e'][0] = copy.deepcopy(row)
    sources['arms']['candidate_f']['cases'][0]['retrieval']['retrieved_chunk_ids'] = ['c', 'a']
    with pytest.raises(ValueError, match='rank_row_source_pack'): finalizer.replay_metrics(result, sources, [], {})


def provenance_fixture(monkeypatch):
    from pathlib import Path
    names = ['corpus.jsonl', 'dev.yaml', 'validation.yaml', 'aspect_allocation.py',
             'dense_retrieval_benchmark.py', 'cache-v1/preencode-manifest.json',
             'cache-v1/build-manifest.json', 'cache-v1/passage-vectors.npy', 'cache-v1/query-vectors.npy']
    files = {n: Path(n) for n in names}
    pins = {n: ('hash:' + n) for n in names}
    pins['cache-v1/preencode-manifest.json'] = finalizer.PREENCODE_SHA
    monkeypatch.setattr(finalizer, 'digest', lambda p: pins.get(str(p).replace('\\', '/'), 'runner-pin'))
    model = {'/models/model-int8.onnx': 'onnx-pin', '/models/tokenizer.json': 'tokenizer-pin'}
    runtime = '/live/app/current/traffic_rag/runtime/retriever.py'
    baseline = {'input_provenance': {'inputs': model, 'code_pins': {runtime: 'runtime-pin'},
        'configs': {'control': {'chunks_path': '/old/corpus.jsonl', 'variant': 'bm25_safe_router'}}}}
    request = {'input_pins': pins, 'remote_root': '/shadow', 'model_sha': 'onnx-pin',
        'retriever_sha': 'runtime-pin', 'runner_sha256': 'runner-pin', 'provider_calls_in_retrieval': 0,
        'encoding_calls_in_retrieval': 0, 'serving_mutations': 0, 'retries': 0,
        'no_e5_model_upload': True, 'latency_excludes_offline_encoding': True}
    result = {k: 0 for k in ('provider_calls_in_retrieval', 'encoding_calls_in_retrieval', 'serving_mutations')}
    result['input_provenance'] = {'inputs': {**model, **{'/shadow/' + n: pins[n] for n in ('corpus.jsonl', 'dev.yaml', 'validation.yaml')}},
        'code_pins': {runtime: 'runtime-pin'}, 'configs': {'baseline_retriever': {'chunks_path': '/shadow/corpus.jsonl', 'variant': 'bm25_safe_router'}},
        'retrieval_only_no_generation_or_provider_calls': True, 'default_as_of_date_not_current_law_validation': True}
    result['extra_pins'] = {'/shadow/' + n: pins[n] for n in ('aspect_allocation.py', 'dense_retrieval_benchmark.py')}
    result['cache_pins'] = {'/shadow/' + n: v for n, v in pins.items() if n.startswith('cache-v1/')}
    return result, request, files, baseline


def test_full_recorded_provenance_matches(monkeypatch):
    finalizer.verify_provenance(*provenance_fixture(monkeypatch))


@pytest.mark.parametrize('drift,error', [('provider', 'unexpected_provider'), ('tokenizer', 'model_tokenizer'),
    ('runtime', 'serving_runtime_code'), ('extra', 'worker_allocator'), ('cache', 'cache_pin'),
    ('config', 'baseline_retriever_config'), ('claim', 'unsupported_generation')])
def test_provenance_rejects_drift(monkeypatch, drift, error):
    values = provenance_fixture(monkeypatch)
    r = values[0]
    if drift == 'provider': r['provider_calls_in_retrieval'] = 1
    elif drift == 'tokenizer': r['input_provenance']['inputs']['/models/tokenizer.json'] = 'different'
    elif drift == 'runtime': r['input_provenance']['code_pins']['/live/app/current/traffic_rag/runtime/retriever.py'] = 'different'
    elif drift == 'extra': r['extra_pins']['/shadow/aspect_allocation.py'] = 'different'
    elif drift == 'cache': r['cache_pins']['/shadow/cache-v1/query-vectors.npy'] = 'different'
    elif drift == 'config': r['input_provenance']['configs']['baseline_retriever']['variant'] = 'other'
    elif drift == 'claim': r['input_provenance']['default_as_of_date_not_current_law_validation'] = False
    with pytest.raises(ValueError, match=error): finalizer.verify_provenance(*values)
