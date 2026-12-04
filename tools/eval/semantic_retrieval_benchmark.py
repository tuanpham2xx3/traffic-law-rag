"""Isolated semantic C/D experiment; no serving files or providers modified."""
import argparse
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import sys
import time

# New research adapter only, injected into THIS shadow process, never live paths.
spec=importlib.util.spec_from_file_location('traffic_rag.runtime.query_aspects',Path(__file__).with_name('query_aspects.py'))
qa=importlib.util.module_from_spec(spec);sys.modules[spec.name]=qa;spec.loader.exec_module(qa)
import semantic_query_proposals as proposal_adapter
import aspect_allocation as allocation
sys.modules['traffic_rag.runtime.aspect_allocation']=allocation
import aspect_evidence_reservation as reservation
from benchmark_reranker_ab import score_ranking,_summarize,_provenance
from traffic_eval.gold_v2.core import load_cases
from traffic_rag.runtime.retriever import RuntimeRetriever,RuntimeRetrieverConfig
from traffic_rag.runtime.onnx_reranker import OnnxCrossEncoderReranker,rerank_with_fallback


def run(args):
    cases=load_cases(args.gold);plans=json.loads(args.plans.read_text(encoding='utf-8'))
    by_plan={p['id']:p for p in plans['rows']}
    if len(cases)!=90 or len(by_plan)!=90 or set(by_plan)!={c['id'] for c in cases}:raise ValueError('inventory')
    retriever=RuntimeRetriever(RuntimeRetrieverConfig(variant='bm25_safe_router',chunks_path=args.chunks,
        top_k=20,candidate_k=50,reranker_enabled=False))
    raw_corpus=[json.loads(l) for l in args.chunks.read_text(encoding='utf-8').splitlines()]
    if len(raw_corpus)!=5613 or retriever.chunks!=raw_corpus:raise ValueError('loaded_corpus_mismatch')
    engine=OnnxCrossEncoderReranker(args.model,batch_size=4,intra_op_threads=4,max_length=384)
    arms=('baseline','candidate_c','candidate_d');rows={a:[] for a in arms};packs={a:[] for a in arms}
    for case in cases:
        q=case['question'];plan=by_plan[case['id']]
        if plan['question']!=q:raise ValueError('question_drift')
        proposed=proposal_adapter.validate(plan['raw_proposal'],q)
        reviewed=plan['review']
        review=proposal_adapter.validate_review({k:reviewed[k] for k in ('consistent','reasons')},q,
            plan['raw_proposal']) if reviewed else None
        queries=list(proposal_adapter.search_queries(proposed,review))
        if queries!=plan['search_queries']:raise ValueError('proposal_or_review_drift')
        channels={};times=[];date=str(case.get('as_of_date') or '') or None
        for i,query in enumerate(queries):
            start=time.perf_counter();found=retriever.retrieve(query,query_date=date)
            times.append((time.perf_counter()-start)*1000)
            ids=found.get('candidate_pool_ids') or []
            if len(ids)>50 or any(cid not in retriever.chunks_by_id for cid in ids):raise ValueError('pool_source_budget')
            channels['original' if i==0 else 'aspect_'+str(i)]=[retriever.chunks_by_id[cid] for cid in ids]
        start=time.perf_counter();fused=allocation.fuse_channels(channels)
        semantic_pool=allocation.expand_neighbors(fused,retriever.chunks)
        allocation_ms=(time.perf_counter()-start)*1000
        for family,pool,search_ms in (('baseline',channels['original'],times[0]),
                                    ('semantic',semantic_pool,sum(times)+allocation_ms)):
            ids=[r['chunk_id'] for r in pool]
            if len(ids)>50 or len(set(ids))!=len(ids):raise ValueError('pool_budget')
            start=time.perf_counter();ranked,meta=rerank_with_fallback(query=q,
                rows=[{'chunk_id':cid} for cid in ids],chunks_by_id=retriever.chunks_by_id,
                reranker=engine,top_k=len(ids),max_latency_ms=5000)
            if any(not math.isfinite(r.get('reranker_score',0.)) for r in ranked):raise ValueError('model_score')
            global_ids=[r['chunk_id'] for r in ranked]
            channel_ids={name:[r['chunk_id'] for r in stream if r['chunk_id'] in ids] for name,stream in channels.items()}
            latency=search_ms+(time.perf_counter()-start)*1000
            for arm in (('baseline',) if family=='baseline' else ('candidate_c','candidate_d')):
                selected=reservation.reserve_evidence(pool,global_ids,channel_ids,enabled=arm=='candidate_d')
                final=[r['chunk_id'] for r in selected]
                pack={'id':case['id'],'question':q,'as_of_date':date,'trusted_context':[],
                  'retrieval':{'retrieved_chunk_ids':final,'candidate_pool_ids':ids,'reranker':meta,
                    'latency_ms':latency,'variant':arm,'query_date':date},
                  'admitted_chunks':[retriever.chunks_by_id[cid] for cid in final],
                  'source_body_sha256':{cid:hashlib.sha256(retriever.chunks_by_id[cid]['text'].encode()).hexdigest() for cid in final},
                  'global_ranked_pool_ids':global_ids,'per_channel_pool_ids':channel_ids,
                  'reservation_provenance':{r['chunk_id']:r['evidence_reservation_provenance'] for r in selected},
                  'semantic_coverage_verified':False}
                packs[arm].append(pack)
                if case.get('answerable') and case.get('relevant_chunk_ids'):
                    expected=case['relevant_chunk_ids']
                    rows[arm].append({'id':case['id'],'expected':expected,'pre_rerank_top50':ids,
                      'post_rerank':final,'latency_ms':latency,'reranker':meta,
                      'metrics':score_ranking(expected,final),'candidate_pool_metrics':score_ranking(expected,ids,cutoffs=(10,20,50)),
                      'query_fallback':len(queries)==1,'channel_count':len(channels)})
        print(json.dumps({'completed':len(packs['baseline']),'total':90}),flush=True)
    result={'provider_calls_in_retrieval':0,'serving_mutations':0,'promoted':False,
      'planned_gold_cases':90,'planned_answerable_with_relevant_ids':87,'rows':rows,
      'summary':{a:_summarize(v) for a,v in rows.items()},
      'input_provenance':_provenance(args,{'baseline_retriever':retriever.config}),
      'extra_pins':{str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in
        (args.plans,Path(allocation.__file__),Path(reservation.__file__),Path(proposal_adapter.__file__),Path(__file__))},
      'latency_scope':'retrieval+allocation+original-query rerank; C/D share same scoredpool; excludes provider and tiny reservation overhead'}
    return result,{'promoted':False,'arms':{a:{'cases':v} for a,v in packs.items()}}


def main():
    p=argparse.ArgumentParser();p.add_argument('--gold',type=Path,nargs='+',required=True)
    for n in ('chunks','model','plans','output','sources'):p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args()
    if a.output.exists() or a.sources.exists():raise ValueError('immutable_output_exists')
    r,s=run(a)
    for path,data in ((a.output,r),(a.sources,s)):
        with path.open('x',encoding='utf-8') as f:json.dump(data,f,ensure_ascii=False,indent=2)


if __name__=='__main__':main()
