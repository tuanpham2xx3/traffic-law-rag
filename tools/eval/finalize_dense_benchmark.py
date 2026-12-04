"""Create-only dense E/F evidence replay; no inference, provider or serving calls."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path

import numpy as np

from traffic_eval.gold_v2.core import load_cases
from traffic_rag.runtime import aspect_allocation as allocation
from tools.eval.benchmark_reranker_ab import _summarize, legal_unit_id, score_ranking
from tools.eval.dense_retrieval_benchmark import ARMS, dense_top_ids, digest, verify_cache
from tools.eval.next_identity_retrieval import validate_sources
from tools.eval.run_dense_benchmark_daytona import PREENCODE_SHA, input_files

ROOT = Path('reports/dense-channel-allocation-v1')
BASELINE = Path('reports/final-acceptance-next-v1/retrieval/bm25safe-v1')


def read(path: Path):
    return json.loads(path.read_text(encoding='utf-8'))


def unique_ids(ids, corpus, limit):
    if not isinstance(ids, list) or len(ids) > limit or len(set(ids)) != len(ids) or any(x not in corpus for x in ids):
        raise ValueError('invalid_rank_or_channel_ids')


def verify_pack(pack, case, corpus, passage_ids, passages, query, arm, baseline_pack):
    """Replay full raw dense ranking and bounded source-only allocation."""
    if arm not in ARMS:
        raise ValueError('unknown_arm')
    date = str(case.get('as_of_date') or '') or None
    if pack['question'] != case['question'] or pack['as_of_date'] != date or pack['trusted_context'] != []:
        raise ValueError('question_date_or_context_drift')
    if pack.get('semantic_coverage_verified') is not False or pack.get('dense_date_filter_applied') is not False:
        raise ValueError('unsupported_semantic_or_date_claim')
    if pack.get('dense_channel_used') is not (arm != 'baseline'):
        raise ValueError('dense_channel_usage_drift')
    if pack['channel_semantics'] != {'original': 'lexical_weight2', 'aspect_1': 'dense_weight1_original_question_only'}:
        raise ValueError('channel_policy_drift')
    channels = pack['full_channel_pool_ids']
    if set(channels) != {'original', 'aspect_1'}:
        raise ValueError('unexpected_channel_or_gold_routing')
    for ids in channels.values():
        unique_ids(ids, corpus, 50)
    if channels['original'] != baseline_pack['retrieval']['candidate_pool_ids']:
        raise ValueError('full_lexical_baseline_parity_failed')
    expected_dense, scores = dense_top_ids(passages, query, passage_ids)
    actual_scores = pack['dense_cosine_by_rank']
    if (channels['aspect_1'] != expected_dense or len(actual_scores) != len(scores)
            or not np.isfinite(actual_scores).all()
            or not np.allclose(actual_scores, scores, rtol=0, atol=2e-6)):
        raise ValueError('dense_rank_or_cosine_mismatch')
    original = [corpus[cid] for cid in channels['original']]
    if arm == 'baseline':
        pool = original
    else:
        pool = allocation.fuse_channels({'original': original,
            'aspect_1': [corpus[cid] for cid in expected_dense]})
        if arm == 'candidate_f':
            pool = allocation.expand_neighbors(pool, list(corpus.values()))
    retrieval = pack['retrieval']
    expected_pool = [r['chunk_id'] for r in pool]
    if retrieval['candidate_pool_ids'] != expected_pool:
        raise ValueError('rrf_or_neighbour_pool_mismatch')
    if pack['allocation_provenance'] != {r['chunk_id']: r.get('allocation_provenance') for r in pool}:
        raise ValueError('allocation_provenance_mismatch')
    final = retrieval['retrieved_chunk_ids']
    unique_ids(final, corpus, 20)
    if any(cid not in expected_pool for cid in final):
        raise ValueError('final_rank_outside_pool')
    if retrieval['variant'] != arm or retrieval['query_date'] != date:
        raise ValueError('retrieval_policy_or_date_drift')
    if arm == 'baseline' and final != baseline_pack['retrieval']['retrieved_chunk_ids']:
        raise ValueError('baseline_final_rank_parity_failed')
    components = pack['latency_components_ms']
    if set(components) != {'lexical', 'dense_preencoded_search', 'fusion', 'expansion', 'reranker'}:
        raise ValueError('latency_component_schema')
    if any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or v < 0
           for v in components.values()):
        raise ValueError('nonfinite_or_negative_latency')
    if arm == 'baseline' and any(components[k] != 0 for k in ('dense_preencoded_search', 'fusion', 'expansion')):
        raise ValueError('baseline_charged_dense_cost')
    if arm == 'candidate_e' and components['expansion'] != 0:
        raise ValueError('e_charged_expansion_cost')
    if not math.isclose(retrieval['latency_ms'], sum(components.values()), rel_tol=1e-9, abs_tol=1e-6):
        raise ValueError('latency_sum_mismatch')
    meta = retrieval['reranker']
    if (set(meta) != {'applied', 'fallback', 'latency_ms'} or not isinstance(meta.get('applied'), bool)
            or isinstance(meta['latency_ms'], bool) or not isinstance(meta['latency_ms'], (int, float))
            or not math.isfinite(meta['latency_ms']) or meta['latency_ms'] < 0):
        raise ValueError('unexpected_reranker_contract')
    if meta.get('applied') and meta.get('fallback') is not None:
        raise ValueError('applied_reranker_with_fallback')
    if meta['applied'] and meta['latency_ms'] > 5000:
        raise ValueError('reranker_budget_policy_drift')
    if not meta['applied'] and (not isinstance(meta['fallback'], str) or not meta['fallback']):
        raise ValueError('reranker_fallback_reason_missing')
    return {'dense_candidates': len(expected_dense), 'pool_candidates': len(expected_pool), 'final_sources': len(final)}


def replay_metrics(result, sources, cases, corpus):
    if set(result['rows']) != set(ARMS) or set(sources['arms']) != set(ARMS):
        raise ValueError('missing_or_extra_arm')
    validations, summaries = {}, {}
    for arm in ARMS:
        validations[arm] = validate_sources(result, sources['arms'][arm], cases, corpus)
        packs = {p['id']: p for p in sources['arms'][arm]['cases']}
        rows = result['rows'][arm]
        for row in rows:
            p = packs[row['id']]['retrieval']
            if (row['pre_rerank_top50'] != p['candidate_pool_ids'] or row['post_rerank'] != p['retrieved_chunk_ids']
                    or row['reranker'] != p['reranker'] or row['latency_ms'] != p['latency_ms']):
                raise ValueError('rank_row_source_pack_mismatch')
            if row['metrics'] != score_ranking(row['expected'], row['post_rerank']):
                raise ValueError('metric_mismatch')
            if row['candidate_pool_metrics'] != score_ranking(row['expected'], row['pre_rerank_top50'], cutoffs=(10, 20, 50)):
                raise ValueError('pool_metric_mismatch')
        summaries[arm] = _summarize(rows)
        if summaries[arm] != result['summary'][arm]:
            raise ValueError('summary_mismatch')
        pool_mean = {k: sum(r['candidate_pool_metrics'][k] for r in rows) / len(rows)
                     for k in rows[0]['candidate_pool_metrics']}
        if pool_mean != result['pool50_summary'][arm]:
            raise ValueError('pool_summary_mismatch')
    return validations, summaries


def gates_and_misses(result, corpus):
    base = result['summary']['baseline']
    inventory = set(corpus)
    units = {legal_unit_id(cid) for cid in inventory}
    gates, misses = {}, {}
    for arm in ARMS:
        summary = result['summary'][arm]
        gates[arm] = {'recall20_ge_99pct': summary['stable_recall_at_20'] >= .99,
            'allhit10_ge_90pct': summary['stable_all_hit_at_10'] >= .90,
            'mrr_no_drop': summary['stable_mrr_at_10'] >= base['stable_mrr_at_10'],
            'ndcg_no_drop': summary['stable_ndcg_at_10'] >= base['stable_ndcg_at_10'],
            'no_reranker_fallback': summary['reranker_fallbacks'] == 0}
        misses[arm] = []
        for row in result['rows'][arm]:
            expected, pool, final = set(row['expected']), set(row['pre_rerank_top50']), set(row['post_rerank'][:10])
            canonical = lambda ids: {legal_unit_id(cid) for cid in ids}
            if expected - final:
                misses[arm].append({'id': row['id'], 'exact_missing_corpus': sorted(expected - inventory),
                    'exact_missing_pool50': sorted(expected - pool), 'exact_missing_top10': sorted(expected - final),
                    'stable_missing_corpus': sorted(canonical(expected) - units),
                    'stable_missing_pool50': sorted(canonical(expected) - canonical(pool)),
                    'stable_missing_top10': sorted(canonical(expected) - canonical(final))})
    return gates, misses


def verify_provenance(result, request, files, baseline):
    if set(request['input_pins']) != set(files):
        raise ValueError('request_file_set_drift')
    if any(digest(path) != request['input_pins'][name] for name, path in files.items()):
        raise ValueError('staged_input_or_code_drift')
    if request['input_pins']['cache-v1/preencode-manifest.json'] != PREENCODE_SHA:
        raise ValueError('frozen_prepare_manifest_drift')
    if request['runner_sha256'] != digest(Path('tools/eval/run_dense_benchmark_daytona.py')):
        raise ValueError('runner_drift')
    for key in ('provider_calls_in_retrieval', 'encoding_calls_in_retrieval', 'serving_mutations'):
        if request[key] != 0 or result[key] != 0:
            raise ValueError('unexpected_provider_encoding_or_serving_work')
    if request['retries'] != 0 or request['no_e5_model_upload'] is not True or request['latency_excludes_offline_encoding'] is not True:
        raise ValueError('staging_scope_drift')
    remote = request['remote_root']
    expected_inputs = {remote + '/' + n: request['input_pins'][n] for n in ('corpus.jsonl', 'dev.yaml', 'validation.yaml')}
    model_inputs = {p: v for p, v in baseline['input_provenance']['inputs'].items()
                    if p.endswith(('/model-int8.onnx', '/tokenizer.json'))}
    expected_inputs.update(model_inputs)
    provenance = result['input_provenance']
    if provenance['inputs'] != expected_inputs or request['model_sha'] not in model_inputs.values():
        raise ValueError('model_tokenizer_or_gold_input_drift')
    code = provenance['code_pins']
    old_code = baseline['input_provenance']['code_pins']
    for path, value in code.items():
        if '/app/current/' in path and old_code.get(path) != value:
            raise ValueError('serving_runtime_code_drift')
    runtime = next((v for p, v in code.items() if p.endswith('/traffic_rag/runtime/retriever.py')), None)
    if runtime != request['retriever_sha']:
        raise ValueError('retriever_pin_missing_or_drift')
    extras = {remote + '/' + n: request['input_pins'][n] for n in ('aspect_allocation.py', 'dense_retrieval_benchmark.py')}
    if result['extra_pins'] != extras:
        raise ValueError('worker_allocator_pin_drift')
    cache = {remote + '/cache-v1/' + n: request['input_pins']['cache-v1/' + n] for n in
             ('preencode-manifest.json', 'build-manifest.json', 'passage-vectors.npy', 'query-vectors.npy')}
    if result['cache_pins'] != cache:
        raise ValueError('cache_pin_drift')
    config = provenance['configs']['baseline_retriever']
    old = baseline['input_provenance']['configs']['control']
    if {k: v for k, v in config.items() if k != 'chunks_path'} != {k: v for k, v in old.items() if k != 'chunks_path'}:
        raise ValueError('baseline_retriever_config_drift')
    if config['chunks_path'] != remote + '/corpus.jsonl':
        raise ValueError('wrong_runtime_corpus_path')
    if (provenance.get('retrieval_only_no_generation_or_provider_calls') is not True
            or provenance.get('default_as_of_date_not_current_law_validation') is not True):
        raise ValueError('unsupported_generation_or_validity_claim')


def finalize(root: Path = ROOT):
    if any((root / n).exists() for n in ('verification.json', 'RESULT.md')):
        raise ValueError('immutable_result_exists')
    result, sources, request = (read(root / n) for n in ('result.json', 'sources.json', 'retrieval-request.json'))
    if result['promoted'] is not False or sources['promoted'] is not False:
        raise ValueError('unexpected_promotion')
    if result['latency_scope'] != 'preencoded matrix search + lexical/fusion/expansion + rerank; excludes ALL offline passage/query encoding; NOT live dense/chat latency':
        raise ValueError('latency_scope_drift')
    files = input_files(root)
    baseline = read(BASELINE / 'result.json')
    baseline_sources = read(BASELINE / 'generation-source-packs.json')
    verify_provenance(result, request, files, baseline)
    pre = read(root / 'cache-v1/preencode-manifest.json')
    for group in ('input_pins', 'code_pins', 'model_pins'):
        if any(digest(Path(path)) != value for path, value in pre[group].items()):
            raise ValueError('local_encoding_source_or_model_drift')
    cases = load_cases([files['dev.yaml'], files['validation.yaml']])
    records = [json.loads(line) for line in files['corpus.jsonl'].read_text(encoding='utf-8').splitlines()]
    corpus = {r['chunk_id']: r for r in records}
    if len(records) != 5613 or len(corpus) != 5613:
        raise ValueError('corpus_denominator_or_duplicate')
    passages, queries, _ = verify_cache(root / 'cache-v1', records, cases)
    validations, summaries = replay_metrics(result, sources, cases, corpus)
    validate_sources(baseline, baseline_sources, cases, corpus)
    old_packs = {p['id']: p for p in baseline_sources['cases']}
    if len(old_packs) != 90 or set(old_packs) != {c['id'] for c in cases}:
        raise ValueError('baseline_source_denominator')
    for arm in ARMS:
        packs = {p['id']: p for p in sources['arms'][arm]['cases']}
        for index, case in enumerate(cases):
            verify_pack(packs[case['id']], case, corpus, list(corpus), passages, queries[index], arm, old_packs[case['id']])
    old_rows = {r['id']: r for r in baseline['rows']['onnx_candidate']}
    for row in result['rows']['baseline']:
        old = old_rows[row['id']]
        for key in ('expected', 'pre_rerank_top50', 'post_rerank', 'metrics', 'candidate_pool_metrics'):
            if row[key] != old[key]:
                raise ValueError('baseline_rank_metric_parity_failed')
    gates, misses = gates_and_misses(result, corpus)
    verification = {'validated': True, 'case_count': 90, 'answerable_count': 87, 'corpus_count': 5613,
        'provider_attempts': 0, 'encoding_calls_in_retrieval': 0, 'serving_changes': 0, 'promoted': False,
        'fresh_human_approval': False, 'semantic_coverage_verified': False, 'current_law_validated': False,
        'full_flow_validated': False, 'baseline_all90_pool_and_rank_parity': True,
        'actual_dense_matrix_scores_recomputed': True, 'rrf_and_neighbor_provenance_reconstructed': True,
        'validations': validations, 'gates': gates, 'misses': misses,
        'eligible_retrieval_candidates': [a for a in ARMS[1:] if all(gates[a].values())],
        'artifact_pins': {n: digest(root / n) for n in ('result.json', 'sources.json', 'retrieval-request.json', 'PROTOCOL.md')},
        'baseline_artifact_pins': {n: digest(BASELINE / n) for n in ('result.json', 'generation-source-packs.json')},
        'finalizer_sha256': digest(Path(__file__)),
        'latency_limits': ['offline passage/query encoding excluded', 'fixed baseline-E-F order with shared warm model',
            'preencoded-query search is not live chat latency', '1/5/10-user resources unmeasured',
            'formatted passages may exceed512tokens: vector omits tails, admitted source body remains complete',
            'reranker5000ms observed fallback policy is not cancellation or a hard wall-clock deadline']}
    lines = ['# Dense E/F shadow retrieval — independently replayed', '',
        'Pending development/validation edition:90 inputs,87 answerable,5613 unchanged source rows.',
        'Zero provider calls. No promotion, fresh human approval, legal-validity or full-flow proof.', '',
        '| Arm | Stable Recall20 | All-hit10 | MRR10 | nDCG10 | P95 ms | Fallbacks |',
        '| --- | ---: | ---: | ---: | ---: | ---: | ---: |']
    for arm, s in summaries.items():
        lines.append(f"| {arm} | {s['stable_recall_at_20']:.2%} | {s['stable_all_hit_at_10']:.2%} | {s['stable_mrr_at_10']:.4f} | {s['stable_ndcg_at_10']:.4f} | {s['latency_ms_p95']:.0f} | {s['reranker_fallbacks']} |")
    lines += ['', 'Frozen-gate eligible retrieval candidates: ' + str(verification['eligible_retrieval_candidates']) + '.',
        'Exact/stable metrics and raw-ID misses remain in JSON. No per-case best-of selection.',
        'All full dense lists/cosines, RRF/neighbour pools, provenance, admitted bodies and raw metrics replayed.',
        'Lexical full pools and baseline final ranks match prior pinned BM25+ONNX run for all90 inputs.', '',
        '## Limits', '', *verification['latency_limits'], '',
        'Dense has no date filtering; metadata/date equality is not legal applicability.',
        'Semantic support/completeness, refusal/dialogue, citation/PDF and operational/load gates remain separate.']
    with (root / 'verification.json').open('x', encoding='utf-8') as stream:
        json.dump(verification, stream, ensure_ascii=False, indent=2)
    with (root / 'RESULT.md').open('x', encoding='utf-8') as stream:
        stream.write('\n'.join(lines) + '\n')
    return verification


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=ROOT)
    print(json.dumps(finalize(parser.parse_args().root), ensure_ascii=False))
