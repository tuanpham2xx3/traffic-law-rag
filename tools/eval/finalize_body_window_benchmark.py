"""Create-only I/J source/cache/rank replay; no models, remote or provider calls."""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import numpy as np

from traffic_eval.gold_v2.core import load_cases
from traffic_rag.runtime import channel_diversity_allocation as allocation
from tools.eval import finalize_dense_benchmark as dense
from tools.eval.benchmark_reranker_ab import _summarize, legal_unit_id, score_ranking
from tools.eval.body_window_retrieval import rank_parent_windows, validate_parent_windows
from tools.eval.next_identity_retrieval import validate_sources
from tools.eval.preflight_body_window_union import verify_window_sources

ROOT = Path('reports/body-window-channel-v1')
BASELINE = Path('reports/dense-channel-allocation-v1')
ARMS = ('baseline', 'candidate_i', 'candidate_j')
read = dense.read
digest = dense.digest


def verify_cache(cache, records, cases):
    pre, build = (read(cache / n) for n in ('preencode-manifest.json', 'build-manifest.json'))
    if (pre['version'] != 'body-window-e5-preencode-v1' or build['version'] != 'body-window-e5-build-v1'
            or build['preencode_manifest_sha256'] != digest(cache / 'preencode-manifest.json')):
        raise ValueError('body_cache_manifest_identity')
    for group in ('input_pins', 'model_pins', 'code_pins', 'old_query_cache_pins'):
        if any(digest(Path(p)) != h for p, h in pre[group].items()):
            raise ValueError('body_cache_dependency_drift')
    if (pre['dimension'], pre['max_seq_length'], pre['body_token_limit'], pre['stride'],
            pre['max_windows_per_chunk'], pre['passage_prefix'], pre['normalize_embeddings'], pre['dtype']) != (
            768, 512, 384, 320, 64, 'passage: ', True, 'float32'):
        raise ValueError('body_cache_policy_drift')
    if (pre['fresh_windows_all'] is not True or pre['old_passage_vector_reuse'] is not False
            or pre['labels_used_for_encoding'] is not False or build['new_query_encoding_calls'] != 0
            or build['query_vectors_byte_identical'] is not True):
        raise ValueError('freshness_query_or_label_provenance')
    names = {'window-vectors.npy', 'query-vectors.npy', 'parent-index.json'}
    if set(build['output_pins']) != names or any(digest(cache / n) != build['output_pins'][n] for n in names):
        raise ValueError('body_cache_output_drift')
    old_dir = Path(pre['old_cache_directory'])
    old = read(old_dir / 'preencode-manifest.json')
    if (pre['query_rows'] != old['query_rows'] or pre['model_pins'] != old['model_pins']
            or any(pre[k] != old[k] for k in ('dimension', 'max_seq_length', 'normalize_embeddings', 'dtype', 'model_revision'))
            or digest(cache / 'query-vectors.npy') != digest(old_dir / 'query-vectors.npy')
            or build['source_query_vectors_sha256'] != digest(old_dir / 'query-vectors.npy')):
        raise ValueError('query_bytecopy_model_identity')
    if len(records) != 5613 or len({r['chunk_id'] for r in records}) != 5613 or len(cases) != 90:
        raise ValueError('cache_corpus_query_denominator')
    if [r['id'] for r in pre['query_rows']] != [c['id'] for c in cases]:
        raise ValueError('query_row_order_drift')
    for c, q in zip(cases, pre['query_rows']):
        if (q['question'] != c['question'] or q.get('as_of_date') != c.get('as_of_date')
                or q['question_sha256'] != dense.hashlib.sha256(c['question'].encode()).hexdigest()
                or q['input_sha256'] != dense.hashlib.sha256(('query: ' + c['question']).encode()).hexdigest()):
            raise ValueError('query_original_input_drift')
    verify_window_sources(pre, records, read(cache / 'parent-index.json'))
    vectors = np.load(cache / 'window-vectors.npy', allow_pickle=False)
    query = np.load(cache / 'query-vectors.npy', allow_pickle=False)
    index = validate_parent_windows(vectors, pre['window_rows'], [r['chunk_id'] for r in records])
    if query.dtype != np.float32 or query.shape != (90, 768) or not np.isfinite(query).all() or not np.all(np.abs(np.linalg.norm(query, axis=1) - 1) <= 1e-3):
        raise ValueError('query_vector_contract')
    if (build['parent_count'], build['window_count'], build['query_count'], build['dimension']) != (5613, len(pre['window_rows']), 90, 768):
        raise ValueError('body_build_inventory')
    return pre, vectors, query, index


def verify_pack(pack, case, corpus, vectors, query, index, arm, prior):
    if arm not in ARMS:
        raise ValueError('unknown_arm')
    date = str(case.get('as_of_date') or '') or None
    if pack['question'] != case['question'] or pack['as_of_date'] != date or pack['trusted_context'] != []:
        raise ValueError('question_date_context_drift')
    if pack['semantic_coverage_verified'] is not False or pack['dense_date_filter_applied'] is not False:
        raise ValueError('unsupported_semantic_date_claim')
    if pack['dense_channel_used'] is not (arm != 'baseline'):
        raise ValueError('dense_usage_drift')
    channels = pack['full_channel_pool_ids']
    if set(channels) != {'original', 'window_dense'}:
        raise ValueError('unexpected_channel')
    for ids in channels.values():
        dense.unique_ids(ids, corpus, 50)
    if channels['original'] != prior['retrieval']['candidate_pool_ids']:
        raise ValueError('lexical_full90_baseline_parity')
    expected = rank_parent_windows(vectors, query, index)
    actual = pack['window_dense_by_rank']
    if len(actual) != len(expected) or channels['window_dense'] != [r['chunk_id'] for r in expected]:
        raise ValueError('window_dense_rank_mismatch')
    for got, want in zip(actual, expected):
        if set(got) != set(want) or any(got[k] != want[k] for k in want if k != 'score'):
            raise ValueError('window_winner_provenance_mismatch')
        if isinstance(got['score'], bool) or not isinstance(got['score'], (float, int)) or not math.isfinite(got['score']) or not math.isclose(got['score'], want['score'], rel_tol=0, abs_tol=2e-6):
            raise ValueError('window_max_cosine_mismatch')
    lexical = [corpus[c] for c in channels['original']]
    semantic = [corpus[r['chunk_id']] for r in expected]
    pool = lexical if arm == 'baseline' else (allocation.balanced_rrf(lexical, semantic)
            if arm == 'candidate_i' else allocation.reserve_dense_only(lexical, semantic))
    ids = [r['chunk_id'] for r in pool]
    retrieval = pack['retrieval']
    if retrieval['candidate_pool_ids'] != ids:
        raise ValueError('allocation_pool_mismatch')
    if pack['allocation_provenance'] != {r['chunk_id']: r.get('allocation_provenance') for r in pool}:
        raise ValueError('allocation_provenance_mismatch')
    final = retrieval['retrieved_chunk_ids']
    dense.unique_ids(final, corpus, 20)
    if len(final) != min(20, len(ids)) or any(cid not in ids for cid in final) or retrieval['variant'] != arm or retrieval['query_date'] != date:
        raise ValueError('final_rank_policy')
    if arm == 'baseline' and final != prior['retrieval']['retrieved_chunk_ids']:
        raise ValueError('baseline_final90_rank_parity')
    meta = retrieval['reranker']
    if set(meta) != {'applied', 'fallback', 'latency_ms'} or not isinstance(meta['applied'], bool):
        raise ValueError('reranker_contract')
    if not isinstance(meta['latency_ms'], (float, int)) or isinstance(meta['latency_ms'], bool) or not math.isfinite(meta['latency_ms']) or meta['latency_ms'] < 0:
        raise ValueError('reranker_latency')
    if meta['applied'] and (meta['fallback'] is not None or meta['latency_ms'] > 5000):
        raise ValueError('applied_reranker_policy')
    if not meta['applied'] and (not isinstance(meta['fallback'], str) or not meta['fallback']):
        raise ValueError('fallback_reason_missing')
    raw = pack['reranker_ranked_rows']
    if (pack['reranker_raw_score_scope'] != 'returned_top20_only' or
            pack['full_pool_raw_scores_available'] is not False or
            pack['raw_scores_used_for_final'] is not meta['applied']):
        raise ValueError('unsupported_raw_score_scope')
    if meta['applied']:
        if len(raw) != len(final) or [r['chunk_id'] for r in raw] != final:
            raise ValueError('returned_reranker_inventory')
        for row in raw:
            if (set(row) != {'chunk_id', 'source_rank', 'reranker_score'} or type(row['source_rank']) is not int
                    or row['source_rank'] != ids.index(row['chunk_id']) + 1
                    or isinstance(row['reranker_score'], bool) or not isinstance(row['reranker_score'], (float, int))
                    or not math.isfinite(row['reranker_score'])):
                raise ValueError('reranker_raw_score_provenance')
        ordered = sorted(raw, key=lambda r: (-r['reranker_score'], r['source_rank']))
        if raw != ordered or final != [r['chunk_id'] for r in ordered[:20]]:
            raise ValueError('reranker_score_rank_replay')
    else:
        if final != ids[:20] or raw != [{'chunk_id': cid} for cid in final]:
            raise ValueError('fallback_not_original_pool_order')
    novelty = {'dense_only_full_channel': len(set(channels['window_dense']) - set(channels['original'])),
               'dense_only_in_pool': len(set(ids) - set(channels['original'])),
               'dense_only_in_top20': len(set(final) - set(channels['original']))}
    if pack['novelty_counts'] != novelty:
        raise ValueError('novelty_count_mismatch')
    components = pack['latency_components_ms']
    if set(components) != {'lexical', 'dense_preencoded_search', 'allocation', 'reranker'}:
        raise ValueError('latency_component_schema')
    if arm == 'baseline' and any(components[k] != 0 for k in ('dense_preencoded_search', 'allocation')):
        raise ValueError('baseline_charged_dense_cost')
    if any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or v < 0 for v in components.values()):
        raise ValueError('latency_component_contract')
    if not math.isclose(retrieval['latency_ms'], sum(components.values()), rel_tol=1e-9, abs_tol=1e-6):
        raise ValueError('latency_sum_mismatch')
    return {'window_candidates': len(expected), 'pool_candidates': len(ids), 'final_sources': len(final)}


def replay_metrics(result, sources, cases, corpus):
    if set(result['rows']) != set(ARMS) or set(sources['arms']) != set(ARMS):
        raise ValueError('arm_inventory')
    validations, summaries = {}, {}
    for arm in ARMS:
        validations[arm] = validate_sources(result, sources['arms'][arm], cases, corpus)
        packs = {p['id']: p for p in sources['arms'][arm]['cases']}
        rows = result['rows'][arm]
        for row in rows:
            p = packs[row['id']]['retrieval']
            if (row['pre_rerank_top50'], row['post_rerank'], row['reranker'], row['latency_ms']) != (p['candidate_pool_ids'], p['retrieved_chunk_ids'], p['reranker'], p['latency_ms']):
                raise ValueError('row_source_pack_drift')
            if row['metrics'] != score_ranking(row['expected'], row['post_rerank']) or row['candidate_pool_metrics'] != score_ranking(row['expected'], row['pre_rerank_top50'], cutoffs=(10, 20, 50)):
                raise ValueError('raw_exact_canonical_metric_drift')
        summaries[arm] = _summarize(rows)
        if summaries[arm] != result['summary'][arm]:
            raise ValueError('summary_drift')
        mean = {k: sum(r['candidate_pool_metrics'][k] for r in rows) / len(rows) for k in rows[0]['candidate_pool_metrics']}
        if mean != result['pool50_summary'][arm]:
            raise ValueError('pool_metric_drift')
    return validations, summaries


def gates_and_misses(result, corpus):
    # Reuse fixed formulas without modifying the closed E/F module or its globals.
    remap = dict(zip(dense.ARMS, ARMS))
    proxy = {key: {old: result[key][new] for old, new in remap.items()} for key in ('rows', 'summary')}
    gates, misses = dense.gates_and_misses(proxy, corpus)
    return ({remap[k]: v for k, v in gates.items()}, {remap[k]: v for k, v in misses.items()})


def verify_provenance(result, request, files, baseline):
    from tools.eval import body_window_retrieval_benchmark as worker
    from tools.eval import run_body_window_benchmark_daytona as runner
    if set(request['input_pins']) != set(files) or any(digest(p) != request['input_pins'][n] for n, p in files.items()):
        raise ValueError('staged_input_or_code_drift')
    if request['input_pins']['cache-v1/preencode-manifest.json'] != worker.PRE_SHA:
        raise ValueError('frozen_prepare_manifest_drift')
    if request['runner_sha256'] != digest(Path(runner.__file__)) or request['remote_root'] != runner.REMOTE:
        raise ValueError('runner_scope_or_code_drift')
    for k in ('provider_calls_in_retrieval', 'encoding_calls_in_retrieval', 'serving_mutations'):
        if request[k] != 0 or result[k] != 0:
            raise ValueError('unexpected_provider_encoding_serving')
    if (request['retries'] != 0 or request['no_e5_model_upload'] is not True
            or request['latency_excludes_offline_encoding'] is not True
            or request['raw_reranker_scores'] != 'returned_top20_only_full50_unavailable'
            or request['ephemeral_progress_file'] != runner.REMOTE + '/progress.json'):
        raise ValueError('staging_policy_drift')
    if result['reranker_settings'] != {'batch_size': 4, 'intra_op_threads': 4, 'max_length': 384,
                                     'top_k': 20, 'max_latency_ms': 5000, 'scoring_interface_unchanged': True}:
        raise ValueError('isolated_actual_onnx_settings_drift')
    if (request['model_sha'], request['tokenizer_sha'], request['retriever_sha'], request['onnx_code_sha']) != (
            worker.ONNX_SHA, worker.TOKENIZER_SHA, worker.RETRIEVER_SHA, worker.ONNX_CODE_SHA):
        raise ValueError('model_runtime_identity_drift')
    remote = runner.REMOTE
    models = {p: h for p, h in baseline['input_provenance']['inputs'].items()
              if p.endswith(('/model-int8.onnx', '/tokenizer.json'))}
    if set(models.values()) != {worker.ONNX_SHA, worker.TOKENIZER_SHA}:
        raise ValueError('baseline_onnx_tokenizer_identity')
    expected = {remote + '/' + n: request['input_pins'][n] for n in ('corpus.jsonl', 'dev.yaml', 'validation.yaml')}
    expected.update(models)
    provenance = result['input_provenance']
    if provenance['inputs'] != expected:
        raise ValueError('worker_input_provenance_drift')
    code = provenance['code_pins']
    for p, h in code.items():
        if '/app/current/' in p and baseline['input_provenance']['code_pins'].get(p) != h:
            raise ValueError('live_serving_code_drift')
    for suffix, pin in (('/traffic_rag/runtime/retriever.py', worker.RETRIEVER_SHA),
                        ('/traffic_rag/runtime/onnx_reranker.py', worker.ONNX_CODE_SHA)):
        if next((h for p, h in code.items() if p.endswith(suffix)), None) != pin:
            raise ValueError('required_runtime_pin_missing')
    extras = {remote + '/' + n: request['input_pins'][n] for n in
              ('channel_diversity_allocation.py', 'body_window_retrieval_benchmark.py')}
    if result['extra_pins'] != extras:
        raise ValueError('allocator_worker_provenance_drift')
    cache = {remote + '/cache-v1/' + n: request['input_pins']['cache-v1/' + n] for n in runner.CACHE_NAMES}
    if result['cache_pins'] != cache:
        raise ValueError('remote_body_cache_drift')
    conditional = {remote + '/' + n: request['input_pins'][n] for n in ('union-preflight.json', 'window-dense-ranks.json')}
    if result['conditional_preflight_pins'] != conditional:
        raise ValueError('conditional_union_rank_drift')
    oldcfg = baseline['input_provenance']['configs']['baseline_retriever']
    cfg = provenance['configs']['baseline_retriever']
    if cfg['chunks_path'] != remote + '/corpus.jsonl' or {k: v for k, v in cfg.items() if k != 'chunks_path'} != {k: v for k, v in oldcfg.items() if k != 'chunks_path'}:
        raise ValueError('baseline_live_config_drift')
    if (provenance['retrieval_only_no_generation_or_provider_calls'] is not True
            or provenance['default_as_of_date_not_current_law_validation'] is not True
            or result['latency_scope'] != 'preencoded window-parent max search + lexical/allocation/rerank; excludes offline encoding; NOT live dense/chat latency'):
        raise ValueError('unsupported_live_latency_validity_claim')


def finalize(root=ROOT):
    if any((root / n).exists() for n in ('verification.json', 'RESULT.md')):
        raise ValueError('immutable_result_exists')
    # Import staging helpers only to read their fixed manifest schema; never main().
    from tools.eval.run_body_window_benchmark_daytona import input_files
    from tools.eval.body_window_retrieval_benchmark import PRE_SHA, verify_condition
    files = input_files(root)
    result, sources, request = (read(root / n) for n in ('result.json', 'sources.json', 'retrieval-request.json'))
    baseline, baseline_sources = (read(BASELINE / n) for n in ('result.json', 'sources.json'))
    verify_provenance(result, request, files, baseline)
    if request['input_pins']['cache-v1/preencode-manifest.json'] != PRE_SHA:
        raise ValueError('frozen_cache_prefreeze_pin')
    if result['promoted'] is not False or sources['promoted'] is not False:
        raise ValueError('unexpected_promotion')
    cases = load_cases([files['dev.yaml'], files['validation.yaml']])
    records = [json.loads(s) for s in files['corpus.jsonl'].read_text(encoding='utf-8').splitlines()]
    corpus = {r['chunk_id']: r for r in records}
    pre, vectors, queries, index = verify_cache(root / 'cache-v1', records, cases)
    frozen = verify_condition(root / 'union-preflight.json', root / 'window-dense-ranks.json')
    if len(frozen) != 90 or [r['id'] for r in frozen] != [c['id'] for c in cases]:
        raise ValueError('preflight_full90_identity')
    validations, summaries = replay_metrics(result, sources, cases, corpus)
    validate_sources(baseline, baseline_sources['arms']['baseline'], cases, corpus)
    prior = {p['id']: p for p in baseline_sources['arms']['baseline']['cases']}
    for arm in ARMS:
        packs = {p['id']: p for p in sources['arms'][arm]['cases']}
        for i, case in enumerate(cases):
            pack, frozen_row = packs[case['id']], frozen[i]
            if (frozen_row['question'] != case['question'] or frozen_row['as_of_date'] != case.get('as_of_date')
                    or pack['full_channel_pool_ids']['original'] != frozen_row['full_lexical_ids']
                    or pack['window_dense_by_rank'] != frozen_row['window_dense_top50']):
                # Remote float32 matrix arithmetic may differ in the last bits.
                if (frozen_row['question'] != case['question'] or frozen_row['as_of_date'] != case.get('as_of_date')
                        or pack['full_channel_pool_ids']['original'] != frozen_row['full_lexical_ids']
                        or len(pack['window_dense_by_rank']) != len(frozen_row['window_dense_top50'])
                        or any(a['chunk_id'] != b['chunk_id'] or a['winning_window_index'] != b['winning_window_index']
                               or a['window_ordinal'] != b['window_ordinal'] or abs(a['score'] - b['score']) > 2e-6
                               for a, b in zip(pack['window_dense_by_rank'], frozen_row['window_dense_top50']))):
                    raise ValueError('frozen_channel_rank_parity')
            verify_pack(pack, case, corpus, vectors, queries[i], index, arm, prior[case['id']])
    oldrows = {r['id']: r for r in baseline['rows']['baseline']}
    for r in result['rows']['baseline']:
        if any(r[k] != oldrows[r['id']][k] for k in ('expected', 'pre_rerank_top50', 'post_rerank', 'metrics', 'candidate_pool_metrics')):
            raise ValueError('baseline_metric_rank_parity')
    gates, misses = gates_and_misses(result, corpus)
    report = {'validated': True, 'case_count': 90, 'answerable_count': 87, 'corpus_count': 5613,
              'window_count': len(pre['window_rows']), 'provider_attempts': 0, 'encoding_calls_in_retrieval': 0,
              'serving_changes': 0, 'promoted': False, 'full_flow_validated': False, 'current_law_validated': False,
              'semantic_coverage_verified': False, 'fresh_human_approval': False,
              'actual_window_maxima_recomputed': True, 'full90_baseline_parity': True,
              'returned_top20_reranker_score_order_consistency_checked': True,
              'full_pool_reranker_scores_replayed': False, 'validations': validations, 'gates': gates, 'misses': misses,
              'eligible_retrieval_candidates': [a for a in ARMS[1:] if all(gates[a].values())],
              'artifact_pins': {n: digest(root / n) for n in ('result.json', 'sources.json', 'retrieval-request.json', 'PROTOCOL.md', 'union-preflight.json', 'window-dense-ranks.json')},
              'finalizer_sha256': digest(Path(__file__)),
              'limits': ['Frozen token counts are builder attestations; source character slices independently checked.',
                         'Preencoded matrix search excludes offline encoding and is NOT live chatbot latency.',
                         'Max-window long-chunk bias and legal date applicability remain unverified.',
                         'Only returnedTop20 scores available: full50 cross-pool ordering/cutoff causes cannot be independently proved.',
                         '4-thread remote reranking is not 1/5/10-user load acceptance.',
                         'No per-question best-of, label routing, source rewrite, guard override or promotion.']}
    lines = ['# Body-window I/J retrieval replay', '', '90 inputs /87 answerable /5613 original sources. No promotion or full-flow proof.', '',
             '| Arm | Canonical Recall20 | All-hit10 | MRR10 | nDCG10 | Fallbacks |', '| --- | ---: | ---: | ---: | ---: | ---: |']
    for arm, s in summaries.items():
        lines.append(f"| {arm} | {s['stable_recall_at_20']:.4%} | {s['stable_all_hit_at_10']:.4%} | {s['stable_mrr_at_10']:.6f} | {s['stable_ndcg_at_10']:.6f} | {s['reranker_fallbacks']} |")
    lines += ['', 'Exact AND canonical metrics remain in raw JSON; unchanged gates evaluated on canonical units.',
              'Eligible retrieval candidates: ' + str(report['eligible_retrieval_candidates']), '', *report['limits']]
    with (root / 'verification.json').open('x', encoding='utf-8') as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    with (root / 'RESULT.md').open('x', encoding='utf-8') as f:
        f.write('\n'.join(lines) + '\n')
    return report


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root', type=Path, default=ROOT)
    print(json.dumps(finalize(p.parse_args().root), ensure_ascii=False))
