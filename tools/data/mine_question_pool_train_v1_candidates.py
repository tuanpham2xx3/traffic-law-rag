from __future__ import annotations
import hashlib,json
from collections import Counter
from pathlib import Path
from typing import Any
from traffic_rag.runtime.retriever import RuntimeRetriever,RuntimeRetrieverConfig

ROOT=Path(__file__).resolve().parents[2]
QUESTIONS=ROOT/'reports/question-pool-train-v1-questions-v3/questions.jsonl'
CORPUS=Path(r'C:\PROJECT\GP-corpus-clean-v2\data\laws\workspace_v2\build\base\corpus_v1_chunks.jsonl')
TOKENIZER=Path(r'C:\PROJECT\GP-corpus-clean-v2\models\legal-reranker-v2-int8\tokenizer.json')
OUT=ROOT/'reports/question-pool-train-v1-candidate-mining-v1'

def sha(b:bytes)->str:return hashlib.sha256(b).hexdigest()
def fsha(p:Path)->str:return sha(p.read_bytes())
def readj(p:Path)->Any:return json.loads(p.read_text(encoding='utf-8'))
def readjl(p:Path)->list[dict[str,Any]]:return [json.loads(x) for x in p.read_text(encoding='utf-8').splitlines() if x.strip()]
def writej(p:Path,x:Any):p.write_text(json.dumps(x,ensure_ascii=False,indent=2,sort_keys=True)+'\n',encoding='utf-8')
def writejl(p:Path,x:list[Any]):p.write_text(''.join(json.dumps(y,ensure_ascii=False,sort_keys=True)+'\n' for y in x),encoding='utf-8')

def run():
    questions=readjl(QUESTIONS);chunks=readjl(CORPUS)
    if len(chunks)!=5030:raise ValueError(f'current_corpus_count:{len(chunks)}')
    byid={r['chunk_id']:r for r in chunks}
    retriever=RuntimeRetriever(RuntimeRetrieverConfig(variant='bm25_safe_router',chunks_path=CORPUS,top_k=20,candidate_k=50,reranker_enabled=False))
    if retriever.chunks!=chunks:raise ValueError('runtime_corpus_mismatch')
    rows=[]; at={k:Counter() for k in ('positive','partial')}; hits={k:Counter() for k in ('positive','partial')}
    sizes=[];query_total=Counter();same_family_counts=[]
    for index,q in enumerate(questions,1):
        result=retriever.retrieve(q['query'])
        ids=result['candidate_pool_ids']
        if len(ids)>50 or len(ids)!=len(set(ids)):raise ValueError('candidate_pool_invalid')
        source_labels={}
        for authored in q.get('candidates',[]):
            cid=authored.get('chunk_id'); passage=byid.get(cid,{}).get('text','')
            supported=[i for i,f in enumerate(q['required_facts']) if isinstance(f.get('quote'),str) and f['quote'] in passage]
            label='positive' if len(supported)==len(q['required_facts']) else 'partial' if supported else 'unlabeled'
            if label in {'positive','partial'}:source_labels[cid]=label
        exact_positive={cid for cid,label in source_labels.items() if label=='positive'}
        exact_partial={cid for cid,label in source_labels.items() if label=='partial'}
        for label,targets in [('positive',exact_positive),('partial',exact_partial)]:
            if targets:
                for k in (10,20,50):hits[label][k]+=int(bool(targets & set(ids[:k])))
                at[label]['expected_query_count']+=1
        same_families=set(q.get('canonical_families',[]))
        same=[cid for cid in ids if '::'.join(cid.split('::')[:2]) in same_families]
        same_family_counts.append(len(same))
        candidate_rows=[]
        for rank,cid in enumerate(ids,1):
            chunk=byid[cid];support=[i for i,f in enumerate(q['required_facts']) if isinstance(f.get('quote'),str) and f['quote'] in chunk.get('text','')]
            candidate_rows.append({'rank':rank,'chunk_id':cid,'doc_id':chunk.get('doc_id'),
                'canonical_family':'::'.join(cid.split('::')[:2]),'source_content_hash':chunk.get('content_hash'),
                'text_sha256':sha(chunk.get('text','').encode('utf-8')),
                'authored_support_label':source_labels.get(cid,'unlabeled'),
                'exact_required_fact_indices':support,'quote_scan_label':('positive' if len(support)==len(q['required_facts']) else 'partial' if support else 'unlabeled')})
        rows.append({'schema':'question-pool-train-v1-candidate-pool-v1','question_id':q['id'],
            'query_sha256':sha(q['query'].encode('utf-8')),'query':q['query'],'required_facts_sha256':sha(json.dumps(q['required_facts'],ensure_ascii=False,sort_keys=True,separators=(',',':')).encode('utf-8')),
            'canonical_families':q['canonical_families'],'candidate_pool_ids':ids,'candidate_pool':candidate_rows,
            'pool_k':len(ids),'source_positive_candidate_count':len(exact_positive),'source_partial_candidate_count':len(exact_partial),
            'source_full_positive_hit_at_10':bool(exact_positive & set(ids[:10])),
            'source_full_positive_hit_at_20':bool(exact_positive & set(ids[:20])),
            'source_full_positive_hit_at_50':bool(exact_positive & set(ids)),
            'source_partial_hit_at_50':bool(exact_partial & set(ids)),
            'same_family_candidate_count':len(same),'retriever_variant':result['retriever_variant'],
            'candidate_pool_metadata':result['candidate_pool_metadata'],'latency_ms':result['latency_ms']})
        print(json.dumps({'done':index,'total':len(questions)}),flush=True)
    OUT.mkdir(parents=True,exist_ok=True);writejl(OUT/'candidate-pools.jsonl',rows)
    fullq=sum(bool(r['source_positive_candidate_count']) for r in rows); partialq=sum(bool(r['source_partial_candidate_count']) for r in rows)
    fullhits={str(k):sum(r[f'source_full_positive_hit_at_{k}'] for r in rows if r['source_positive_candidate_count']) for k in (10,20,50)}
    quote_full_pool=sum(any(c['quote_scan_label']=='positive' for c in r['candidate_pool']) for r in rows)
    quote_partial_only_pool=sum((not r['source_positive_candidate_count']) and any(c['quote_scan_label']=='partial' for c in r['candidate_pool']) for r in rows)
    summary={'schema':'question-pool-train-v1-candidate-mining-summary-v1','questions':len(rows),
      'retriever':'bm25_safe_router','candidate_k':50,'corpus_rows':len(chunks),'corpus_sha256':fsha(CORPUS),
      'full_positive_queries_with_any_authored_positive':fullq,'full_positive_query_recall':{k:{'hits':v,'denominator':fullq,'rate':v/fullq if fullq else None} for k,v in fullhits.items()},
      'partial_queries_with_authored_partial':partialq,
      'top50_contains_any_exact_full_fact_set':quote_full_pool,
      'partial_only_questions_with_exact_partial_support_in_top50':quote_partial_only_pool,
      'full_positive_queries_missing_from_top50':sum(not r['source_full_positive_hit_at_50'] for r in rows if r['source_positive_candidate_count']),
      'partial_only_questions_with_partial_hit_at_top50':sum(r['source_partial_hit_at_50'] for r in rows if not r['source_positive_candidate_count']),
      'mean_pool_size':sum(r['pool_k'] for r in rows)/len(rows),'mean_same_family_candidates':sum(same_family_counts)/len(same_family_counts),
      'mean_latency_ms':sum(r['latency_ms'] for r in rows)/len(rows),'max_latency_ms':max(r['latency_ms'] for r in rows),
      'labels_inferred_from_absence':False,'unlabeled_not_negative':True,'provider_calls':0,'serving_mutations':0}
    writej(OUT/'summary.json',summary)
    inputs=[QUESTIONS,CORPUS,TOKENIZER,Path(__file__).resolve(),ROOT/'traffic_rag/runtime/retriever.py',ROOT/'traffic_corpus/chunking/bm25.py']
    manifest={'schema':'question-pool-train-v1-candidate-mining-manifest-v1','inputs':{str(p):fsha(p) for p in inputs},
      'outputs':{'candidate-pools.jsonl':fsha(OUT/'candidate-pools.jsonl'),'summary.json':fsha(OUT/'summary.json')},'summary':summary}
    writej(OUT/'manifest.json',manifest)
    return summary

if __name__=='__main__':print(json.dumps(run(),ensure_ascii=False,indent=2,sort_keys=True))

