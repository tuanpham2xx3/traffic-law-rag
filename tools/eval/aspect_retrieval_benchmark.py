"""Standalone isolated baseline/A/B retrieval. Actual live packages are imported.

Stage aspect_allocation.py and benchmark_reranker_ab.py beside this script, not
over any serving module. No Gemini/network execution or Gold-based pool building.
"""
import argparse
from dataclasses import asdict
import hashlib
import json
import math
from pathlib import Path
import time

import aspect_allocation as allocation
from benchmark_reranker_ab import score_ranking, _summarize, _provenance
from traffic_eval.gold_v2.core import load_cases
from traffic_rag.runtime.retriever import RuntimeRetriever, RuntimeRetrieverConfig
from traffic_rag.runtime.onnx_reranker import OnnxCrossEncoderReranker, rerank_with_fallback


def run(args):
    cases=load_cases(args.gold)
    if len(cases)!=90 or len({c['id'] for c in cases})!=90:raise ValueError('case_inventory')
    plans=json.loads(args.plans.read_text(encoding='utf-8'))
    by_plan={p['id']:p for p in plans['rows']}
    if len(by_plan)!=90 or set(by_plan)!={c['id'] for c in cases}:raise ValueError('plan_inventory')
    retriever=RuntimeRetriever(RuntimeRetrieverConfig(variant='bm25_safe_router',
        chunks_path=args.chunks,top_k=20,candidate_k=50,reranker_enabled=False))
    raw_corpus=[json.loads(l) for l in args.chunks.read_text(encoding='utf-8').splitlines()]
    if len(raw_corpus)!=5613 or retriever.chunks!=raw_corpus:raise ValueError('loaded_corpus_mismatch')
    engine=OnnxCrossEncoderReranker(args.model,batch_size=4,intra_op_threads=4,max_length=384)
    arms=('baseline','candidate_a','candidate_b')
    rows={a:[] for a in arms};packs={a:[] for a in arms}
    for case in cases:
        q=case['question'];plan=by_plan[case['id']];queries=plan['search_queries']
        if plan['question']!=q or not isinstance(queries,list) or not 1<=len(queries)<=5 or queries[0]!=q:
            raise ValueError('question_or_channel_drift')
        # Every derived query must retain the exact full original and exact focus.
        spans={a['origin_quote'] for a in plan['plan']['aspects']}
        if any(query not in {q+'\nÝ cần tìm trong câu hỏi: '+s for s in spans} for query in queries[1:]):
            raise ValueError('unattested_search_channel')
        date=str(case.get('as_of_date') or '') or None
        channels={};durations=[]
        for i,query in enumerate(queries):
            start=time.perf_counter();retrieved=retriever.retrieve(query,query_date=date)
            durations.append((time.perf_counter()-start)*1000)
            ids=retrieved.get('candidate_pool_ids') or []
            if any(cid not in retriever.chunks_by_id for cid in ids):raise ValueError('unknown_pool_source')
            channels['original' if i==0 else 'aspect_'+str(i)]=[retriever.chunks_by_id[cid] for cid in ids]
        start=time.perf_counter();a_pool=allocation.fuse_channels(channels)
        fusion_ms=(time.perf_counter()-start)*1000
        start=time.perf_counter();b_pool=allocation.expand_neighbors(a_pool,retriever.chunks)
        expansion_ms=(time.perf_counter()-start)*1000
        for arm,pool,search_ms in (
            ('baseline',channels['original'],durations[0]),
            ('candidate_a',a_pool,sum(durations)+fusion_ms),
            ('candidate_b',b_pool,sum(durations)+fusion_ms+expansion_ms)):
            ids=[r['chunk_id'] for r in pool]
            if len(ids)>50 or len(set(ids))!=len(ids):raise ValueError('candidate_pool_budget_or_duplicate')
            start=time.perf_counter()
            ranked,meta=rerank_with_fallback(query=q,rows=[{'chunk_id':cid} for cid in ids],
                chunks_by_id=retriever.chunks_by_id,reranker=engine,top_k=20,max_latency_ms=5000)
            latency=search_ms+(time.perf_counter()-start)*1000
            if any(not math.isfinite(r.get('reranker_score',0.)) for r in ranked):raise ValueError('invalid_model_score')
            final=[r['chunk_id'] for r in ranked]
            pack={'id':case['id'],'question':q,'as_of_date':date,'trusted_context':[],
              'retrieval':{'retrieved_chunk_ids':final,'candidate_pool_ids':ids,'reranker':meta,
                           'latency_ms':latency,'variant':arm,'query_date':date},
              'admitted_chunks':[retriever.chunks_by_id[cid] for cid in final],
              'source_body_sha256':{cid:hashlib.sha256(retriever.chunks_by_id[cid]['text'].encode()).hexdigest() for cid in final},
              'allocation_provenance':{r['chunk_id']:r.get('allocation_provenance',{'direct_retrieval':True}) for r in pool},
              'per_channel_pool_ids':{name:[r['chunk_id'] for r in stream if r['chunk_id'] in ids] for name,stream in channels.items()},
              'semantic_coverage_verified':False}
            packs[arm].append(pack)
            if case.get('answerable') and case.get('relevant_chunk_ids'):
                expected=case['relevant_chunk_ids']
                rows[arm].append({'id':case['id'],'expected':expected,'pre_rerank_top50':ids,'post_rerank':final,
                    'latency_ms':latency,'reranker':meta,'metrics':score_ranking(expected,final),
                    'candidate_pool_metrics':score_ranking(expected,ids,cutoffs=(10,20,50)),
                    'aspect_fallback':plan['fallback_original'],'channel_count':len(channels),
                    'expanded_count':sum(r.get('allocation_provenance',{}).get('direct_retrieval') is False for r in pool)})
        print(json.dumps({'completed':len(packs['baseline']),'total':90}),flush=True)
    result={'provider_calls':0,'serving_mutations':0,'promoted':False,'planned_gold_cases':90,
            'planned_answerable_with_relevant_ids':87,'rows':rows,'summary':{a:_summarize(v) for a,v in rows.items()},
            'input_provenance':_provenance(args,{'baseline_retriever':retriever.config}),
            'extra_pins':{str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in
                (args.plans,Path(allocation.__file__),Path(__file__))},
            'latency_scope':'retrieval+fusion/expansion+rerank; excludes prior Gemini extraction; per-case sequential shared search cache'}
    return result,{'provider_calls':0,'promoted':False,'arms':{a:{'cases':v} for a,v in packs.items()}}


def main():
    p=argparse.ArgumentParser();p.add_argument('--gold',type=Path,nargs='+',required=True)
    for name in ('chunks','model','plans','output','sources'):p.add_argument('--'+name,type=Path,required=True)
    a=p.parse_args()
    if a.output.exists() or a.sources.exists():raise ValueError('immutable_outputs_exist')
    result,sources=run(a)
    for path,data in ((a.output,result),(a.sources,sources)):
        with path.open('x',encoding='utf-8') as stream:json.dump(data,stream,ensure_ascii=False,indent=2)


if __name__=='__main__':main()
