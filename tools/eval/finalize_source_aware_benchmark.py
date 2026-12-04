"""Create-only source/role/ranking replay; packet coverage is not legal accuracy."""
import json
import math
from pathlib import Path

from traffic_eval.gold_v2.core import load_cases
from traffic_rag.runtime.source_aware_evidence_packet import select_packet
from tools.eval.source_aware_retrieval_benchmark import ARMS, candidates
from tools.eval import body_window_retrieval_benchmark as body
from tools.eval import finalize_body_window_benchmark as window_finalizer
from tools.eval.body_window_retrieval import rank_parent_windows
from tools.eval.benchmark_reranker_ab import score_ranking, _summarize
from tools.eval.next_identity_retrieval import validate_sources
from tools.eval import run_source_aware_benchmark_daytona as runner

ROOT = runner.ROOT


def read(p): return json.loads(p.read_text(encoding='utf-8'))


def check_scores(raw, pool, meta, full):
    expected_len = len(pool) if full else min(20, len(pool))
    if len(raw) != expected_len or len({r['chunk_id'] for r in raw}) != expected_len:
        raise ValueError('raw_score_inventory')
    if meta['applied']:
        for r in raw:
            score = r.get('reranker_score')
            if (set(r) != {'chunk_id', 'source_rank', 'reranker_score'} or r['chunk_id'] not in pool
                    or type(r['source_rank']) is not int or r['source_rank'] != pool.index(r['chunk_id']) + 1
                    or isinstance(score, bool) or not isinstance(score, (float, int)) or not math.isfinite(score)):
                raise ValueError('raw_score_source_rank')
        if raw != sorted(raw, key=lambda r: (-r['reranker_score'], r['source_rank'])):
            raise ValueError('raw_score_sort')
    elif [r['chunk_id'] for r in raw] != pool[:expected_len]:
        raise ValueError('fallback_order')
    if set(meta) != {'applied', 'fallback', 'latency_ms'} or type(meta['applied']) is not bool:
        raise ValueError('score_meta_contract')
    if meta['applied'] != (meta['fallback'] is None) or not math.isfinite(meta['latency_ms']) or meta['latency_ms'] < 0:
        raise ValueError('score_meta_policy')


def finalize():
    out = ROOT / 'source-aware-verification.json'
    note = ROOT / 'SOURCE_AWARE_RESULT.md'
    if out.exists() or note.exists(): raise ValueError('immutable_final_report')
    result, sources, request = [read(ROOT / n) for n in ('source-aware-result.json', 'source-aware-sources.json', 'source-aware-request.json')]
    files = runner.files()
    if set(files) != set(request['input_pins']) or any(body.digest(p) != request['input_pins'][n] for n, p in files.items()):
        raise ValueError('input_code_protocol_drift')
    if request['runner_sha256'] != body.digest(Path(runner.__file__)) or request['remote_root'] != runner.REMOTE:
        raise ValueError('runner_identity')
    if (request['retries'], request['provider_calls'], request['encoding_calls'], request['serving_changes']) != (0, 0, 0, 0):
        raise ValueError('unexpected_retry_provider_or_serving')
    if any(result[k] != 0 for k in ('provider_calls', 'encoding_calls', 'serving_changes')) or result['promoted'] is not False or sources['promoted'] is not False:
        raise ValueError('actual_execution_scope')
    provenance = result['input_provenance']
    for name, pin in request['runtime_pins'].items():
        if provenance['inputs'].get(name, provenance['code_pins'].get(name)) != pin:
            raise ValueError('actual_runtime_identity')
    for name in ('corpus.jsonl', 'dev.yaml', 'validation.yaml'):
        if provenance['inputs'].get(runner.REMOTE + '/' + name) != request['input_pins'][name]:
            raise ValueError('actual_corpus_gold_identity')
    expected_cache = {runner.REMOTE + '/' + n: pin for n, pin in request['input_pins'].items() if n.startswith('cache-v1/')}
    if result['cache_pins'] != expected_cache:
        raise ValueError('actual_cache_identity')
    if result['model_settings'] != {'batch_size': 4, 'threads': 4, 'max_length': 384, 'per_call_timeout_ms': 5000,
                                    'combined_candidate_budget_ms': 5000, 'max_union_sources': 100, 'max_packet_sources': 20}:
        raise ValueError('scoring_policy_drift')
    if result['scoring_calls'] != 180 or result['global_scoring_shared_between_k_l'] is not True:
        raise ValueError('scoring_call_budget')
    expected_helpers = {runner.REMOTE + '/' + n + '.py': request['input_pins'][n + '.py'] for n in runner.HELPERS}
    if result['helper_pins'] != expected_helpers or result['worker_sha256'] != request['input_pins']['source_aware_retrieval_benchmark.py']:
        raise ValueError('actual_worker_helper_drift')
    if set(result['rows']) != set(ARMS) or set(sources['arms']) != set(ARMS): raise ValueError('arm_inventory')
    cases = load_cases([files['dev.yaml'], files['validation.yaml']])
    records = [json.loads(s) for s in files['corpus.jsonl'].read_text(encoding='utf-8').splitlines()]
    corpus = {r['chunk_id']: r for r in records}
    pre, vectors, queries, index = window_finalizer.verify_cache(runner.body_runner.ROOT / 'cache-v1', records, cases)
    prior = read(runner.body_runner.ROOT / 'sources.json')['arms']['baseline']['cases']
    by_old = {p['id']: p for p in prior}
    validations = {a: validate_sources(result, sources['arms'][a], cases, corpus) for a in ARMS}
    summaries = {}
    for arm in ARMS:
        packs = {p['id']: p for p in sources['arms'][arm]['cases']}
        scored = {r['id']: r for r in result['rows'][arm]}
        for qi, case in enumerate(cases):
            p = packs[case['id']]
            if (p['question'], p['as_of_date'], p['trusted_context'], p['applicability_verified']) != (case['question'], case.get('as_of_date'), [], False):
                raise ValueError('query_date_or_applicability_drift')
            lexical = p['full_channel_pool_ids']['original']
            if lexical != by_old[case['id']]['retrieval']['candidate_pool_ids']: raise ValueError('full90_lexical_parity')
            expected_dense = rank_parent_windows(vectors, queries[qi], index)
            if p['full_channel_pool_ids']['window_dense'] != [r['chunk_id'] for r in expected_dense]: raise ValueError('dense_rank_drift')
            for got, expected in zip(p['window_dense_by_rank'], expected_dense, strict=True):
                if any(got[k] != expected[k] for k in got if k != 'score') or not math.isclose(got['score'], expected['score'], rel_tol=0, abs_tol=2e-6):
                    raise ValueError('dense_window_provenance')
            union, proof = candidates(corpus, lexical, [r['chunk_id'] for r in expected_dense])
            if (p['full_union_ids'], p['union_provenance']) != (union, proof): raise ValueError('full_union_provenance')
            check_scores(p['baseline_ranked_rows'], lexical, p['baseline_reranker_meta'], False)
            check_scores(p['global_ranked_rows'], union, p['global_reranker_meta'], True)
            baseline_ids = [r['chunk_id'] for r in p['baseline_ranked_rows']]
            if baseline_ids != by_old[case['id']]['retrieval']['retrieved_chunk_ids']: raise ValueError('full90_baseline_final_parity')
            expected_packet = None if arm == 'baseline' else select_packet(p['baseline_ranked_rows'], p['global_ranked_rows'], corpus, include_date_provenance=arm == 'candidate_l')
            if p['evidence_packet'] != expected_packet: raise ValueError('typed_packet_policy_drift')
            final = baseline_ids if expected_packet is None else expected_packet['final_ids']
            pool = lexical if expected_packet is None else union + [x for x in expected_packet['auxiliary_ids'] if x not in union]
            if (p['retrieval']['retrieved_chunk_ids'], p['retrieval']['candidate_pool_ids']) != (final, pool): raise ValueError('final_or_pool_selection')
            substantive = final if expected_packet is None else [x for x in final if x not in expected_packet['auxiliary_ids']]
            if p['substantive_source_ids'] != substantive: raise ValueError('source_role_metric_drift')
            comps = p['latency_components_ms']
            if set(comps) != {'lexical', 'baseline_rerank', 'preencoded_window_search', 'union', 'global_rerank', 'selection'}:
                raise ValueError('latency_component_inventory')
            if comps['baseline_rerank'] != p['baseline_reranker_meta']['latency_ms'] or comps['global_rerank'] != (p['global_reranker_meta']['latency_ms'] if expected_packet else 0):
                raise ValueError('actual_scoring_latency')
            if expected_packet is None and any(comps[k] != 0 for k in ('preencoded_window_search', 'union', 'selection')):
                raise ValueError('baseline_latency_scope')
            anchor = sources['arms']['baseline']['cases'][qi]
            if any(p[k] != anchor[k] for k in ('baseline_ranked_rows', 'baseline_reranker_meta', 'global_ranked_rows', 'global_reranker_meta')) or comps['lexical'] != anchor['latency_components_ms']['lexical']:
                raise ValueError('shared_scoring_drift')
            if any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or v < 0 for v in comps.values()): raise ValueError('latency_components')
            total = sum(comps.values())
            fallback = p['baseline_reranker_meta']['fallback'] or (p['global_reranker_meta']['fallback'] if expected_packet else None)
            if expected_packet is not None and total > 5000: fallback = fallback or 'combined_latency_budget_exceeded'
            meta = {'applied': fallback is None, 'fallback': fallback, 'latency_ms': comps['baseline_rerank'] + comps['global_rerank']}
            if p['retrieval']['latency_ms'] != total or p['retrieval']['reranker'] != meta: raise ValueError('combined_latency_policy')
            if case['id'] in scored:
                r = scored[case['id']]
                if r['expected'] != case['relevant_chunk_ids'] or r['candidate_budget'] != (50 if arm == 'baseline' else 102):
                    raise ValueError('gold_or_candidate_budget_drift')
                if (r['post_rerank'], r['pre_rerank_top50'], r['reranker'], r['latency_ms']) != (final, pool, meta, total): raise ValueError('row_pack_drift')
                for key, expected in (('metrics', score_ranking(r['expected'], final)),
                                      ('candidate_pool_metrics', score_ranking(r['expected'], pool, cutoffs=(10,20,50,102))),
                                      ('substantive_metrics', score_ranking(r['expected'], substantive))):
                    if r[key] != expected: raise ValueError('exact_canonical_role_metrics')
        summaries[arm] = _summarize(result['rows'][arm])
        if summaries[arm] != result['summary'][arm]: raise ValueError('summary_drift')
        means = {k: sum(r['substantive_metrics'][k] for r in result['rows'][arm])/87 for k in result['rows'][arm][0]['substantive_metrics']}
        if means != result['substantive_summary'][arm]: raise ValueError('substantive_summary_drift')
    base = summaries['baseline']
    gates = {a: {'packet_recall20_ge99': summaries[a]['stable_recall_at_20'] >= .99,
                 'allhit10_ge90': summaries[a]['stable_all_hit_at_10'] >= .90,
                 'mrr_no_drop': summaries[a]['stable_mrr_at_10'] >= base['stable_mrr_at_10'],
                 'ndcg_no_drop': summaries[a]['stable_ndcg_at_10'] >= base['stable_ndcg_at_10'],
                 'zero_fallback': summaries[a]['reranker_fallbacks'] == 0} for a in ARMS}
    report = {'validated': True, 'cases': 90, 'answerable': 87, 'validations': validations, 'gates': gates,
              'eligible_packet_candidates': [a for a in ARMS[1:] if all(gates[a].values())],
              'source_roles_replayed': True, 'full_union_scores_order_replayed': True, 'baseline_full50_scores_available': False,
              'semantic_date_necessity_verified': False, 'full_flow_validated': False, 'fresh_human_approval': False,
              'promoted': False, 'current_law_verified': False, 'provider_calls': 0, 'serving_changes': 0,
              'pins': {n: body.digest(ROOT / n) for n in ('source-aware-result.json','source-aware-sources.json','source-aware-request.json','PROTOCOL.md')},
              'validator_sha256': body.digest(Path(__file__)),
              'limits': ['PacketRecall includes explicitly typed unscored date sources IN total20; see substantive metrics separately.',
                         'Top10 stability is engineered protection, NOT improved learned ranking.',
                         'Preencoded search excludes E5 query encoding; no live or concurrent load/legality claim.',
                         'Pending inspected Gold edition and broad canonical-unit matches do not prove full fact/citation support.']}
    with out.open('x',encoding='utf-8') as f: json.dump(report,f,ensure_ascii=False,indent=2)
    with note.open('x',encoding='utf-8') as f:
        f.write('# Fixed protected-prefix / typed provenance packet result\n\n| Arm | Packet Recall20 | Substantive Recall20 | Allhit10 | MRR10 | nDCG10 | P95 ms | Fallbacks |\n| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |\n')
        for a,s in summaries.items():
            f.write(f"| {a} | {s['stable_recall_at_20']:.4%} | {result['substantive_summary'][a]['stable_recall_at_20']:.4%} | {s['stable_all_hit_at_10']:.4%} | {s['stable_mrr_at_10']:.6f} | {s['stable_ndcg_at_10']:.6f} | {s['latency_ms_p95']:.0f} | {s['reranker_fallbacks']} |\n")
        f.write('\nEligible packet candidates: '+str(report['eligible_packet_candidates'])+'\n\n'+'\n'.join(report['limits'])+'\n')
    print(json.dumps({'validated':True,'eligible_packet_candidates':report['eligible_packet_candidates'],'gates':gates}))


if __name__ == '__main__': finalize()
