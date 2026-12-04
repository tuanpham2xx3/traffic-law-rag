"""Retrieve real fixed pools; unreviewed candidate relevance never defaults negative."""
from pathlib import Path
import json
from collections import Counter
from tokenizers import Tokenizer
from tools.data.all33_answer_units import ROOT,load_jsonl,write_stage,sha_bytes


def pool_case(case,pool):
    required=set(case['evidence_scope_ids']);found=required&{c.get('scope_id') for c in pool}
    return {'query_id':case['id'],'required_evidence_scope_ids':sorted(required),
        'retrieved_evidence_scope_ids':sorted(found),'candidate_count':len(pool),
        'candidate_any_evidence_hit':bool(found),'candidate_retrieval_hit':required<=found,
        'candidates':[{**c,'label_status':'PENDING_RELEVANCE_REVIEW'} for c in pool]}


def authored_evidence(case):
    """Return the schema-specific evidence rows without mutating authoring data.

    Validation uses ``positive_evidence`` while the independently authored test
    set uses ``evidence``. Treating those as interchangeable at the callsite
    previously caused validation pool construction to crash after test rows.
    """
    if case.get('split') == 'validation':
        rows = case.get('positive_evidence')
    elif case.get('split') == 'test':
        rows = case.get('evidence')
    else:
        raise ValueError(f"unsupported evaluation split for {case.get('id')}")
    if not isinstance(rows, list) or not rows:
        raise ValueError(f"missing authored evidence for {case.get('id')}")
    for row in rows:
        if not row.get('scope_id') or not row.get('visible_passage'):
            raise ValueError(f"incomplete authored evidence for {case.get('id')}")
    return rows


def main():
    from traffic_rag.runtime.retriever import RuntimeRetriever,RuntimeRetrieverConfig
    from tools.data.verify_train432_allocation import verify
    result=verify()
    if result['errors']:raise ValueError(result['errors'])
    v3=ROOT/'reports/train432-pretrain-v3'
    slots=load_jsonl(v3/'04-frozen-evaluation-final/evaluation-slots.jsonl');byscope={s['scope_id']:s for s in slots}
    validation_path=v3/'05-validation-reviewed-v2/questions.jsonl'
    test_path=v3/'05-test-reviewed-v2/questions.jsonl'
    qs=load_jsonl(validation_path)+load_jsonl(test_path)
    if any(q.get('review_status') not in ('INDEPENDENTLY_REVIEWED_PASS','POST_REPAIR_REVIEWED_PASS') for q in qs):
        raise ValueError('evaluation cases must pass the source-relative review gate before pool building')
    tokenizerpath=ROOT/'reports/train332-colab-v2/tokenizer/tokenizer.json'
    tok=Tokenizer.from_file(str(tokenizerpath));tok.no_truncation();tok.no_padding()
    units_path=ROOT/'reports/missing12-bounded-train-v1/02-answer-units/answer-units.jsonl'
    units=load_jsonl(units_path);scopebyunit={s['unit_id']:s['scope_id'] for s in slots};pool={}
    for u in units:
        text='\n'.join(dict.fromkeys(t for t in [u.get('heading_context'),u.get('inherited_clause_context'),u['quote']] if t))
        n=len(tok.encode(text,add_special_tokens=False).ids)
        if not 15<=n<=300:continue
        cid='source-unit::'+u['unit_id']
        pool[cid]={'chunk_id':cid,'doc_id':u['instrument_id'],'text':text,'article_path':{},
            'scope_id':scopebyunit.get(u['unit_id']),'unit_id':u['unit_id'],'family':u['family'],
            'source_md':u['source_md'],'source_sha256':u['source_sha256'],'source_quote_sha256':u['quote_sha256'],
            'physical_pages':u['physical_pages']}
    # Source-bound evidence windows are explicit corpus variants (not injected into
    # retrieved pools). Every one is indexed once before querying and may be missed.
    for q in qs:
        for e in authored_evidence(q):
            sid=e['scope_id'];s=byscope[sid];text=e['visible_passage']
            cid='reviewed-eval-window::'+sha_bytes((sid+'\n'+text).encode('utf8'))
            pool[cid]={'chunk_id':cid,'doc_id':s['instrument_id'],'text':text,'article_path':{},
                'scope_id':sid,'unit_id':s['unit_id'],'family':s['family'],
                'source_md':s['source_md'],'source_sha256':s['source_sha256'],'physical_pages':s['physical_pages'],
                'window_policy':'Source-bound reviewed evidence window, indexed globally before retrieval; never injected per query.'}
    corpus=v3/'05-evaluation-corpus-v3'
    write_stage(corpus,{'chunks.jsonl':list(pool.values()),'summary.json':{'chunks':len(pool),
        'source_instruments':len({r['doc_id'] for r in pool.values()}),
        'corpus_policy':'Fixed unified37 source-unit windows with pinned reviewed evidence-window variants; not an unchanged production index.'}},
        schema='train432-fixed-evaluation-source-corpus-v1',
        inputs=[units_path,v3/'04-frozen-evaluation-final/manifest.json',
                v3/'05-validation-reviewed-v2/manifest.json',v3/'05-test-reviewed-v2/manifest.json',
                tokenizerpath,Path(__file__)],passed=True)
    retriever=RuntimeRetriever(RuntimeRetrieverConfig(variant='bm25_safe_router',chunks_path=corpus/'chunks.jsonl',
        candidate_k=100,top_k=10,reranker_enabled=False))
    results=[]
    for q in qs:
        output=retriever.retrieve(q['query']);selected=[]
        for candidate in output['candidate_pool']:
            c=pool[candidate['chunk_id']];n=len(tok.encode(q['query'],c['text']).ids)
            if n>384:continue
            selected.append({'chunk_id':c['chunk_id'],'scope_id':c.get('scope_id'),'unit_id':c['unit_id'],
                'family':c['family'],'passage':c['text'],'passage_sha256':sha_bytes(c['text'].encode('utf8')),
                'rank':candidate['rank'],'score':candidate['score'],'pair_tokens':n,'source_md':c['source_md'],
                'source_sha256':c['source_sha256']})
            if len(selected)==50:break
        if len(selected)!=50:raise ValueError('fewer_than50_real_candidates:'+q['id'])
        results.append({**pool_case(q,selected),'split':q['split'],'query':q['query'],
            'required_facts':q['required_facts'],'expected_answer':q['expected_answer'],
            'retriever':'RuntimeRetriever/bm25_safe_router','latency_ms':output['latency_ms']})
    out=v3/'05-retrieved-evaluation-pools-v3'
    write_stage(out,{'pools.jsonl':results,'summary.json':{'queries':len(results),'pool_min':min(r['candidate_count'] for r in results),
        'all_evidence_retrieval_hits':sum(r['candidate_retrieval_hit'] for r in results),
        'relevance_reviews_pending':sum(r['candidate_count'] for r in results),'model_scoring_runs':0}},
        schema='train432-real-evaluation-pools-v1',inputs=[corpus/'manifest.json',Path(__file__),
            ROOT/'traffic_rag/runtime/retriever.py',ROOT/'traffic_corpus/chunking/bm25.py'],passed=False)
    print(json.dumps({'queries':len(results),'pool_min':50,'all_evidence_hits':sum(r['candidate_retrieval_hit'] for r in results)}))


if __name__=='__main__':main()
