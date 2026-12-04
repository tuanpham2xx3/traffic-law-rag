"""Runtime BM25 mining from only previously consumed, content-reviewed TRAIN passages.

Scores produce review proposals, never labels. This bounded pool is not a full
production corpus, and mined candidates are not certified hard until reviewed.
"""
from __future__ import annotations
import json
from pathlib import Path
from tokenizers import Tokenizer
from tools.data.all33_answer_units import ROOT,load_jsonl,sha_bytes,write_stage
from tools.data.train432_normalize_metadata import digest
from tools.data.build_train432_positive_review import passage

DATA=ROOT/'reports/train432-pretrain-v1/07-audited-stop-handoff'
OUT=ROOT/'reports/train432-pretrain-v2/03-negative-mining'
TOKENIZER=ROOT/'reports/train332-colab-v2/tokenizer/tokenizer.json'


def norm(s: str) -> str:return ' '.join(s.casefold().split())


def training_pool(questions: list[dict]) -> list[dict]:
    pool={}
    for q in questions:
        for i,c in enumerate(q['candidates']):
            text=passage(c);family=c.get('canonical_family') or c.get('candidate_family') or q['canonical_family']
            if not text:raise ValueError('empty_consumed_passage:'+q['id'])
            identity=digest([family,text]);cid='train432-mining::'+identity
            row=pool.setdefault(cid,{'chunk_id':cid,'doc_id':family.split('::')[0],
                'canonical_family':family,'text':text,'article_path':{},'source_split':'train',
                'consumption_receipts':[]})
            if row['doc_id'] in {'TT-11-2024-BGTVT','TT-73-2024-BCA'}:raise ValueError('protected_training_pool')
            row['consumption_receipts'].append({'query_id':q['id'],'candidate_index':i,'candidate_sha256':digest(c)})
    return [pool[cid] for cid in sorted(pool)]


def select_review_candidates(q: dict, pool: dict[str,dict], ranked: list[dict], max_count: int=2) -> list[dict]:
    consumed={norm(passage(c)) for c in q['candidates']};jobs=[]
    quotes=[norm(f.get('quote','')) for f in q.get('required_facts',[]) if isinstance(f,dict)]
    for r in ranked[:20]:
        c=pool[r['chunk_id']];text=c['text']
        if norm(text) in consumed:continue
        # Safe exclusion only: lexical screening never grants a negative label.
        if any(len(quote)>24 and quote in norm(text) for quote in quotes):continue
        jobs.append({'review_id':q['id']+'::'+c['chunk_id'],'query_id':q['id'],'query':q['query'],
            'query_record_sha256':digest(q),'required_facts':q['required_facts'],
            'positive_passage':q.get('positive_passage') or passage(q.get('positive') or q['candidates'][0]),
            'candidate_chunk_id':c['chunk_id'],'candidate_family':c['canonical_family'],
            'candidate_passage':text,'candidate_sha256':sha_bytes(text.encode('utf8')),
            'candidate_rank':r['rank'],'candidate_score':r['score'],'consumption_receipts':c.get('consumption_receipts',[]),
            'label':None,'review_status':'PENDING_FACT_REVIEW','hardness_verified':False})
        if len(jobs)>=max_count:break
    return jobs


def main():
    from tools.data.all33_wave_authoring_preflight import _verify_stage_manifest
    from traffic_rag.runtime.retriever import RuntimeRetriever,RuntimeRetrieverConfig
    errors=_verify_stage_manifest(DATA)
    if errors:raise ValueError(errors)
    qs=load_jsonl(DATA/'questions-content-reviewed.jsonl');pool=training_pool(qs)
    # Runtime index is an immutable preparatory artifact, kept separate from final mining output.
    index=ROOT/'reports/train432-pretrain-v2/03-training-index'
    write_stage(index,{'chunks.jsonl':pool},schema='train432-consumed-training-index-v1',
        inputs=[DATA/'manifest.json',DATA/'questions-content-reviewed.jsonl',Path(__file__)],passed=True)
    retriever=RuntimeRetriever(RuntimeRetrieverConfig(variant='bm25_safe_router',chunks_path=index/'chunks.jsonl',
        top_k=10,candidate_k=50,reranker_enabled=False))
    tok=Tokenizer.from_file(str(TOKENIZER));tok.no_truncation();tok.no_padding()
    byid={c['chunk_id']:c for c in pool};results=[];jobs=[];skipped=0
    for q in qs:
        output=retriever.retrieve(q['query']);ranked=output['candidate_pool']
        results.append({'query_id':q['id'],'query_record_sha256':digest(q),'candidate_pool':ranked,
            'retriever_variant':output['retriever_variant'],'latency_ms':output['latency_ms']})
        for job in select_review_candidates(q,byid,ranked):
            tokens=len(tok.encode(job['query'],job['candidate_passage']).ids)
            if tokens>384:skipped+=1;continue
            jobs.append({**job,'pair_tokens':tokens})
    primary=[];reserve=[];seen=set()
    for job in jobs:
        if job['query_id'] in seen:reserve.append(job)
        else:primary.append(job);seen.add(job['query_id'])
    summary={'gate':'PASS_TRAIN_ONLY_MINING_PENDING_INDEPENDENT_LABEL_REVIEW','queries':len(qs),
        'indexed_consumed_passages':len(pool),'primary_reviews':len(primary),'reserve_reviews':len(reserve),
        'pair384_excluded':skipped,'new_negative_labels':0,'provider_calls':0,
        'retriever':'RuntimeRetriever/bm25_safe_router','scope':'bounded previously consumed TRAIN passages, not full production corpus'}
    write_stage(OUT,{'retrieval-pools.jsonl':results,'primary-review.jsonl':primary,'reserve-review.jsonl':reserve,
        'summary.json':summary},schema='train432-runtime-negative-mining-v1',
        inputs=[DATA/'manifest.json',index/'manifest.json',TOKENIZER,Path(__file__),
                ROOT/'traffic_rag/runtime/retriever.py',ROOT/'traffic_corpus/chunking/bm25.py'],passed=True)
    print(json.dumps(summary,indent=2))


if __name__=='__main__':main()
