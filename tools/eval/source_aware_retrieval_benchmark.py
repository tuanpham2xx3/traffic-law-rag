"""Isolated fixed K/L mixed-role evidence experiment; no serving/model API calls."""
import argparse
import importlib.util
import json
import math
from pathlib import Path
import sys
import time


def staged_helpers():
    root = Path(__file__).parent
    if not (root / 'full_channel_union.py').exists(): return
    import traffic_rag.runtime as parent
    for name in ('full_channel_union', 'validity_provenance_links', 'validity_provenance_links_v2', 'source_aware_evidence_packet'):
        spec = importlib.util.spec_from_file_location('traffic_rag.runtime.' + name, root / (name + '.py'))
        module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module
        setattr(parent, name, module)
        spec.loader.exec_module(module)


staged_helpers()
try:
    import body_window_retrieval_benchmark as prior
    from body_window_retrieval import rank_parent_windows
    from benchmark_reranker_ab import score_ranking, _summarize, _provenance
except ModuleNotFoundError:
    from tools.eval import body_window_retrieval_benchmark as prior
    from tools.eval.body_window_retrieval import rank_parent_windows
    from tools.eval.benchmark_reranker_ab import score_ranking, _summarize, _provenance
from traffic_rag.runtime.full_channel_union import build_full_channel_union
from traffic_rag.runtime.source_aware_evidence_packet import select_packet

ARMS = ('baseline', 'candidate_k', 'candidate_l')


def candidates(corpus, lexical, dense):
    records = build_full_channel_union([corpus[x] for x in lexical], [corpus[x] for x in dense])
    return [r['chunk_id'] for r in records], {r['chunk_id']: r['union_provenance'] for r in records}


def run(args):
    from traffic_eval.gold_v2.core import load_cases
    from traffic_rag.runtime import retriever as live, onnx_reranker as onnx
    checks = {args.chunks: prior.CORPUS_SHA, args.model: prior.ONNX_SHA,
              args.model.parent / 'tokenizer.json': prior.TOKENIZER_SHA,
              Path(live.__file__): prior.RETRIEVER_SHA, Path(onnx.__file__): prior.ONNX_CODE_SHA}
    if any(prior.digest(p) != h for p, h in checks.items()): raise ValueError('source_model_runtime_pin')
    frozen = prior.verify_condition(args.union, args.ranks)
    records = [json.loads(x) for x in args.chunks.read_text(encoding='utf-8').splitlines()]
    cases = load_cases(args.gold)
    if len(cases) != 90 or sum(bool(c.get('answerable') and c.get('relevant_chunk_ids')) for c in cases) != 87:
        raise ValueError('90_87_inventory')
    vectors, queries, index, cache_pins = prior.verify_cache(args.cache, records, cases)
    retriever = live.RuntimeRetriever(live.RuntimeRetrieverConfig(variant='bm25_safe_router', chunks_path=args.chunks,
                                      top_k=20, candidate_k=50, reranker_enabled=False))
    if retriever.chunks != records: raise ValueError('live_source_loader_changed')
    corpus = retriever.chunks_by_id
    engine = onnx.OnnxCrossEncoderReranker(args.model, batch_size=4, intra_op_threads=4, max_length=384)
    rows, packs = {a: [] for a in ARMS}, {a: [] for a in ARMS}
    prior.write_progress(args.progress, 0)
    for qi, case in enumerate(cases):
        q, d = case['question'], case.get('as_of_date')
        start = time.perf_counter()
        found = retriever.retrieve(q, query_date=d)
        lex_ms = (time.perf_counter() - start) * 1000
        lexical = found['candidate_pool_ids']
        start = time.perf_counter()
        dense = rank_parent_windows(vectors, queries[qi], index)
        dense_ms = (time.perf_counter() - start) * 1000
        if lexical != frozen[qi]['full_lexical_ids'] or case['id'] != frozen[qi]['id']:
            raise ValueError('original_lexical_parity')
        for got, expected in zip(dense, frozen[qi]['window_dense_top50'], strict=True):
            if any(got[k] != expected[k] for k in got if k != 'score') or not math.isclose(got['score'], expected['score'], abs_tol=2e-6, rel_tol=0):
                raise ValueError('window_parent_rank_drift')
        start = time.perf_counter()
        union_ids, proof = candidates(corpus, lexical, [r['chunk_id'] for r in dense])
        union_ms = (time.perf_counter() - start) * 1000
        baseline_rows, base_meta = onnx.rerank_with_fallback(query=q, rows=[{'chunk_id': x} for x in lexical],
            chunks_by_id=corpus, reranker=engine, top_k=20, max_latency_ms=5000)
        global_rows, global_meta = onnx.rerank_with_fallback(query=q, rows=[{'chunk_id': x} for x in union_ids],
            chunks_by_id=corpus, reranker=engine, top_k=len(union_ids), max_latency_ms=5000)
        for ranked, meta in ((baseline_rows, base_meta), (global_rows, global_meta)):
            if meta['applied'] and any(not math.isfinite(r['reranker_score']) for r in ranked):
                raise ValueError('nonfinite_onnx_score')
        for arm in ARMS:
            start = time.perf_counter()
            packet = None if arm == 'baseline' else select_packet(baseline_rows, global_rows, corpus, include_date_provenance=arm == 'candidate_l')
            selection_ms = (time.perf_counter() - start) * 1000
            final = [r['chunk_id'] for r in baseline_rows] if packet is None else packet['final_ids']
            pool = lexical if packet is None else union_ids + [x for x in packet['auxiliary_ids'] if x not in union_ids]
            components = {'lexical': lex_ms, 'baseline_rerank': base_meta['latency_ms'],
                'preencoded_window_search': dense_ms if packet is not None else 0., 'union': union_ms if packet is not None else 0.,
                'global_rerank': global_meta['latency_ms'] if packet is not None else 0., 'selection': selection_ms if packet is not None else 0.}
            elapsed = sum(components.values())
            fallback = base_meta['fallback'] or (global_meta['fallback'] if packet is not None else None)
            if packet is not None and elapsed > 5000: fallback = fallback or 'combined_latency_budget_exceeded'
            meta = {'applied': fallback is None, 'fallback': fallback, 'latency_ms': components['baseline_rerank'] + components['global_rerank']}
            substantive = final if packet is None else [x for x in final if x not in packet['auxiliary_ids']]
            pack = {'id': case['id'], 'question': q, 'as_of_date': d, 'trusted_context': [],
                'retrieval': {'retrieved_chunk_ids': final, 'candidate_pool_ids': pool, 'reranker': meta, 'latency_ms': elapsed,
                              'variant': arm, 'query_date': d},
                'admitted_chunks': [corpus[x] for x in final], 'source_body_sha256': {x: prior.text_hash(corpus[x]['text']) for x in final},
                'full_channel_pool_ids': {'original': lexical, 'window_dense': [r['chunk_id'] for r in dense]},
                'window_dense_by_rank': dense, 'full_union_ids': union_ids, 'union_provenance': proof,
                'baseline_ranked_rows': baseline_rows, 'baseline_reranker_meta': base_meta,
                'global_ranked_rows': global_rows, 'global_reranker_meta': global_meta,
                'full_union_scores_available': global_meta['applied'], 'baseline_full50_scores_available': False,
                'evidence_packet': packet, 'substantive_source_ids': substantive,
                'latency_components_ms': components, 'applicability_verified': False}
            packs[arm].append(pack)
            if case.get('answerable') and case.get('relevant_chunk_ids'):
                expected = case['relevant_chunk_ids']
                rows[arm].append({'id': case['id'], 'expected': expected, 'pre_rerank_top50': pool,
                    'candidate_budget': 50 if arm == 'baseline' else 102, 'post_rerank': final, 'reranker': meta, 'latency_ms': elapsed,
                    'metrics': score_ranking(expected, final),
                    'candidate_pool_metrics': score_ranking(expected, pool, cutoffs=(10, 20, 50, 102)),
                    'substantive_metrics': score_ranking(expected, substantive)})
        prior.write_progress(args.progress, qi + 1)
        print(json.dumps({'completed': qi + 1, 'total': 90}), flush=True)
    result = {'planned_gold_cases': 90, 'planned_answerable_with_relevant_ids': 87, 'rows': rows,
              'summary': {a: _summarize(r) for a, r in rows.items()},
              'substantive_summary': {a: {k: sum(r['substantive_metrics'][k] for r in stream) / len(stream)
                                         for k in stream[0]['substantive_metrics']} for a, stream in rows.items()},
              'provider_calls': 0, 'encoding_calls': 0, 'serving_changes': 0, 'promoted': False,
              'cache_pins': cache_pins, 'input_provenance': _provenance(args, {'baseline_retriever': retriever.config}),
              'scoring_calls': 180, 'global_scoring_shared_between_k_l': True,
              'model_settings': {'batch_size': 4, 'threads': 4, 'max_length': 384, 'per_call_timeout_ms': 5000,
                                 'combined_candidate_budget_ms': 5000, 'max_union_sources': 100, 'max_packet_sources': 20},
              'latency_scope': 'two CPU scoring passes plus preencoded search; excludes E5 query encoding and live chatbot generation'}
    result['helper_pins'] = {str(Path(sys.modules['traffic_rag.runtime.' + name].__file__)):
                             prior.digest(Path(sys.modules['traffic_rag.runtime.' + name].__file__))
                             for name in ('full_channel_union', 'validity_provenance_links', 'validity_provenance_links_v2', 'source_aware_evidence_packet')}
    result['worker_sha256'] = prior.digest(Path(__file__))
    return result, {'promoted': False, 'arms': {a: {'cases': p} for a, p in packs.items()}}


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--gold', type=Path, nargs='+', required=True)
    for name in ('chunks', 'model', 'cache', 'union', 'ranks', 'output', 'sources', 'progress'):
        p.add_argument('--' + name, type=Path, required=True)
    args = p.parse_args()
    if args.output.exists() or args.sources.exists(): raise ValueError('immutable_outputs_exist')
    result, sources = run(args)
    for path, data in ((args.output, result), (args.sources, sources)):
        with path.open('x', encoding='utf-8') as f: json.dump(data, f, ensure_ascii=False, indent=2)
