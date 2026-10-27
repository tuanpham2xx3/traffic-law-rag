"""Bounded diagnostic train-only mining and Silver negative judging.

This stage never admits training data; TF-IDF ranks are not production retrieval
and a high lexical rank does not certify semantic hardness.
"""
import concurrent.futures
import hashlib
import json
from collections import Counter

from sklearn.feature_extraction.text import TfidfVectorizer
from tokenizers import Tokenizer

from tools.data import coverage_campaign as campaign
from tools.data.pilot_synthetic_questions import MODEL
from tools.data.repair_reranker_dataset import TOKENIZER, CORPUS
from tools.data.verify_reranker_negatives import PROMPT, accepts_negative, visible_passage

ROOT=campaign.ROOT


def readlines(path):
    return [json.loads(l) for l in path.read_text(encoding='utf-8').splitlines() if l.strip()]


def text_hash(text):return hashlib.sha256(text.encode()).hexdigest()


def candidate_pool(inventory):
    seen=set();result=[]
    for row in sorted(inventory,key=lambda r:r['source_id']):
        text=row.get('runtime_passage')
        if row.get('status')!='structural_pending_semantic' or row.get('split')!='train' or not row.get('source_group') or not isinstance(text,str) or not text.strip():continue
        digest=text_hash(text)
        if digest in seen:continue
        seen.add(digest);result.append(row)
    return result


def select_candidates(positive,pool,scores,attempted=frozenset(),replacement=False):
    excluded={positive['positive_chunk_id'],*positive.get('equivalent_source_ids',[])}
    ordered=sorted(range(len(pool)),key=lambda i:(-float(scores[i]),pool[i]['source_id']))
    ordered=[i for i in ordered if pool[i]['source_id'] not in excluded|set(attempted)
             and positive['positive_chunk_id'] not in pool[i].get('equivalent_source_ids',[])
             and text_hash(pool[i]['runtime_passage'])!=text_hash(positive['passage'])]
    result=[(i,'hard_replacement_diagnostic' if replacement else 'hard_diagnostic') for i in ordered[:3 if replacement else 2]]
    # Prefer another legal source group for easy mining, still judge every pair.
    easy=next((i for i in reversed(ordered) if i not in {j for j,k in result}
               and pool[i]['source_group']!=positive.get('source_group')),None)
    if easy is None:easy=next((i for i in reversed(ordered) if i not in {j for j,k in result}),None)
    if easy is not None:result.append((easy,'easy_replacement_diagnostic' if replacement else 'easy_diagnostic'))
    return result


def accept_verdict(verdict,jid,fact_count):
    if not isinstance(verdict,dict) or verdict.get('id')!=jid:return False
    indices=verdict.get('supported_fact_indices')
    if not isinstance(indices,list) or any(type(i) is not int or not 0<=i<fact_count for i in indices) or len(set(indices))!=len(indices):return False
    return accepts_negative(verdict)


def validate_resume(previous,fixed,positive_hashes):
    if previous and (previous.get('fixed')!=fixed or any(positive_hashes.get(q)!=h for q,h in previous.get('positive_hashes',{}).items())):
        raise ValueError('Negative input changed or deleted; new revision required')


def build_job(positive,source,score,kind,tokenizer):
    text=source['runtime_passage'];query=positive['query']
    visible,tokens,end=visible_passage(tokenizer,query,text)
    return {'id':positive['id']+'::neg::'+text_hash(source['source_id'])[:16],
            'query_id':positive['id'],'query':query,'required_facts':[f['fact'] for f in positive['required_facts']],
            'fact_revision_sha256':campaign.digest(positive['required_facts']),
            'query_sha256':text_hash(query),'candidate_chunk_id':source['source_id'],
            'candidate_group':source['source_group'],'candidate_doc_id':source['doc_id'],
            'candidate_passage':text,'candidate_passage_visible':visible,'visible_char_end':end,'pair_tokens':tokens,
            'passage_sha256':text_hash(text),'visible_sha256':text_hash(visible),
            'mining_kind':kind,'lexical_score':round(float(score),6),'hardness_verified':False,
            'source_revision':source.get('source_revision'),
            'source_locator':{k:source.get(k) for k in ('page_start','page_end','pdf_url','source_md')}}


def _packet(job):
    return {k:job[k] for k in ('id','query','required_facts','candidate_doc_id','candidate_passage_visible')}


def _validate_cached(entry,job):
    if entry.get('job_sha256')!=campaign.digest(job):raise ValueError('Stale negative state '+job['id'])
    for key,attempt in entry.get('attempts',{}).items():
        provenance=attempt['provenance'];rawpath=ROOT/provenance['raw']
        receipt=json.loads(rawpath.with_suffix('.request.json').read_text(encoding='utf-8'))
        if receipt.get('model')!=MODEL or receipt.get('prompt_sha256')!=provenance['prompt_sha256'] or text_hash(receipt['prompt'])!=provenance['prompt_sha256'] or not receipt['prompt'].startswith(PROMPT):
            raise ValueError('Invalid negative provenance '+job['id'])
        if _packet(job) not in json.loads(receipt['prompt'][len(PROMPT):]):raise ValueError('Negative packet not in receipt')
        if not rawpath.exists():
            if attempt.get('raw_sha256') is not None or attempt.get('verdict') is not None or attempt.get('schema_valid') is not False:
                raise ValueError('Missing negative raw for claimed verdict '+job['id'])
            continue  # A reserved/interrupted request is not a provider response.
        raw=json.loads(rawpath.read_text(encoding='utf-8'))
        if raw.get('model')!=MODEL:raise ValueError('Invalid negative raw model')
        if attempt.get('raw_sha256')!=hashlib.sha256(rawpath.read_bytes()).hexdigest():raise ValueError('Changed negative raw '+job['id'])
        verdicts=raw.get('response',{}).get('verdicts',[]) if isinstance(raw.get('response'),dict) else []
        matches=[v for v in verdicts if isinstance(v,dict) and v.get('id')==job['id']] if isinstance(verdicts,list) else []
        expected=matches[0] if raw.get('ok') and len(matches)==1 else None
        if attempt.get('verdict')!=expected:raise ValueError('Negative verdict differs from raw')


def _execute(jobs,state):
    for job in jobs:
        entry=state['rows'].setdefault(job['id'],{'job':job,'job_sha256':campaign.digest(job),'attempts':{}})
        _validate_cached(entry,job)
    def send(batch,attempt):
        prompt=PROMPT+json.dumps([_packet(j) for j in batch],ensure_ascii=False)
        raw,provenance=campaign.request(prompt,'coverage-negative',attempt)
        return batch,raw,provenance
    for attempt in range(2):
        pending=[j for j in jobs if str(attempt) not in state['rows'][j['id']]['attempts']
                 and not any(a.get('schema_valid') for a in state['rows'][j['id']]['attempts'].values())]
        batches=iter([pending[i:i+12] for i in range(0,len(pending),12)])
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as executor:
            running={}
            def submit():
                batch=next(batches,None)
                if batch:running[executor.submit(send,batch,attempt)]=batch
            submit();submit()
            while running:
                done,_=concurrent.futures.wait(running,return_when=concurrent.futures.FIRST_COMPLETED)
                for future in done:
                    running.pop(future);batch,raw,provenance=future.result()
                    values=raw.get('response',{}).get('verdicts',[]) if isinstance(raw.get('response'),dict) else []
                    if not isinstance(values,list):values=[]
                    for job in batch:
                        matches=[v for v in values if isinstance(v,dict) and v.get('id')==job['id']]
                        verdict=matches[0] if raw.get('ok') and len(matches)==1 else None
                        valid=isinstance(verdict,dict) and verdict.get('support') in ('none','partial','full','uncertain')
                        valid=valid and isinstance(verdict.get('supported_fact_indices'),list) and all(type(i) is int and 0<=i<len(job['required_facts']) for i in verdict['supported_fact_indices'])
                        valid=valid and len(set(verdict['supported_fact_indices']))==len(verdict['supported_fact_indices'])
                        valid=valid and type(verdict.get('uncertain')) is bool and type(verdict.get('needs_external_context')) is bool and isinstance(verdict.get('reason'),str) and bool(verdict['reason'].strip())
                        state['rows'][job['id']]['attempts'][str(attempt)]={'verdict':verdict,'schema_valid':bool(valid),'provenance':provenance,
                            'raw_sha256':hashlib.sha256((ROOT/provenance['raw']).read_bytes()).hexdigest() if (ROOT/provenance['raw']).exists() else None}
                    campaign.write(ROOT/'negative-new-state.json',state)
                    print(json.dumps({'stage':'negative','judged_pairs':sum(bool(e['attempts']) for e in state['rows'].values()),'requests':campaign.usage()['reserved_or_sent_requests']}),flush=True)
                    submit()


def export(state,positives):
    rows=[];seen_visible=set()
    for entry in state['rows'].values():
        job=entry['job'];_validate_cached(entry,job)
        attempt=next((a for a in entry['attempts'].values() if a['schema_valid']),None)
        verdict=attempt['verdict'] if attempt else None
        accepted=bool(attempt and accept_verdict(verdict,job['id'],len(job['required_facts'])))
        content_key=(job['query_id'],job['visible_sha256'])
        duplicate=accepted and content_key in seen_visible
        if duplicate:accepted=False
        if accepted:seen_visible.add(content_key)
        rows.append({**job,'verdict':verdict,'verified_negative':accepted,'label':0 if accepted else None,
                     'status':'silver_negative' if accepted else 'duplicate_visible_content' if duplicate else 'unlabeled_review','judge_provenance':attempt['provenance'] if attempt else None})
    verified=[r for r in rows if r['verified_negative']]
    counts=Counter(r['query_id'] for r in verified)
    incomplete=[{'id':p['id'],'verified_negatives':counts[p['id']]} for p in positives if counts[p['id']]<2]
    summary={'gate':'PASS_LOCAL_NEGATIVES' if positives and not incomplete else 'STOP_NOT_MET_NEGATIVES',
             'queries':len(positives),'queries_with_min2':len(positives)-len(incomplete),
             'verified_negatives':len(verified),'judged_pairs':len(rows),'incomplete':incomplete,
             'support_counts':dict(Counter((r['verdict'] or {}).get('support','missing') for r in rows)),
             'mining_counts':dict(Counter(r['mining_kind'] for r in verified)),
             'hardness_verified':0,'train_ready':False,'train_admitted':0,
             'limitations':['TF-IDF diagnostic mining only; high lexical score does not verify hardness.',
                            'Same-model Silver judge; final edition audit and independent evaluation still required.']}
    (ROOT/'negative-new.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in sorted(verified,key=lambda r:r['id'])),encoding='utf-8')
    campaign.write(ROOT/'negative-new-unlabeled.json',[r for r in rows if not r['verified_negative']])
    campaign.write(ROOT/'negative-new-summary.json',summary)
    return summary,counts


def run():
    positives=readlines(ROOT/'positives-new.jsonl');inventory_path=ROOT/'source-inventory.jsonl'
    if len({p['id'] for p in positives})!=len(positives):raise ValueError('Duplicate positive IDs')
    inventory=readlines(inventory_path);byid={r['source_id']:r for r in inventory}
    for p in positives:
        s=byid.get(p['positive_chunk_id'])
        if not s or s.get('split')!='train' or s.get('status')!='structural_pending_semantic' or s['runtime_passage']!=p['passage'] or s['source_group']!=p['source_group']:raise ValueError('Positive source mismatch')
        if p.get('fact_revision_sha256')!=campaign.digest(p['required_facts']):raise ValueError('Positive fact revision mismatch')
    fixed={'inventory_sha256':hashlib.sha256(inventory_path.read_bytes()).hexdigest(),
           'corpus_sha256':hashlib.sha256(CORPUS.read_bytes()).hexdigest(),
           'tokenizer_sha256':hashlib.sha256(TOKENIZER.read_bytes()).hexdigest(),
           'model_requested':MODEL,'prompt_sha256':text_hash(PROMPT),'policy':'diagnostic-2hard-1easy-then-3hard-1easy-replacements-v2'}
    hashes={p['id']:campaign.digest(p) for p in positives};manifest=ROOT/'negative-new-input.json'
    previous=json.loads(manifest.read_text(encoding='utf-8')) if manifest.exists() else None
    validate_resume(previous,fixed,hashes);campaign.write(manifest,{'fixed':fixed,'positive_hashes':hashes})
    path=ROOT/'negative-new-state.json';state=json.loads(path.read_text(encoding='utf-8')) if path.exists() else {'rows':{}}
    resume_tokenizer=Tokenizer.from_file(str(TOKENIZER))
    for entry in state['rows'].values():
        job=entry['job'];p=next((p for p in positives if p['id']==job['query_id']),None)
        if not p or job['query']!=p['query'] or job['fact_revision_sha256']!=p['fact_revision_sha256']:raise ValueError('Stale negative positive revision')
        s=byid.get(job['candidate_chunk_id'])
        if not s or s.get('split')!='train' or s.get('status')!='structural_pending_semantic':raise ValueError('Stale/nontrain negative source')
        rebuilt=build_job(p,s,job['lexical_score'],job['mining_kind'],resume_tokenizer)
        if campaign.digest(rebuilt)!=entry.get('job_sha256'):raise ValueError('Stale negative runtime/source packet')
    pool=candidate_pool(inventory)
    if not pool:raise ValueError('Empty train candidate pool')
    vec=TfidfVectorizer(analyzer='word',ngram_range=(1,2),sublinear_tf=True)
    matrix=vec.fit_transform([s['runtime_passage'] for s in pool]);tok=Tokenizer.from_file(str(TOKENIZER))
    scores={p['id']:(vec.transform([p['query']])@matrix.T).toarray()[0] for p in positives}
    jobs=[build_job(p,pool[i],scores[p['id']][i],kind,tok) for p in positives for i,kind in select_candidates(p,pool,scores[p['id']])]
    try:
        _execute(jobs,state);summary,counts=export(state,positives)
        extra=[]
        for p in positives:
            if counts[p['id']]>=2:continue
            attempted={e['job']['candidate_chunk_id'] for e in state['rows'].values() if e['job']['query_id']==p['id']}
            # Once reserved, replacement jobs never change on resume.
            existing=[e['job'] for e in state['rows'].values() if e['job']['query_id']==p['id'] and e['job']['mining_kind'].endswith('_replacement_diagnostic')]
            extra.extend(existing or [build_job(p,pool[i],scores[p['id']][i],kind,tok) for i,kind in select_candidates(p,pool,scores[p['id']],attempted,True)])
        _execute(extra,state);summary,_=export(state,positives)
        campaign.write(path,state);print(json.dumps(summary,ensure_ascii=False),flush=True);return summary
    except Exception as exc:
        campaign.write(path,state)
        campaign.write(ROOT/'negative-new-stop.json',{'gate':'STOP_NOT_MET','error':type(exc).__name__,'detail':str(exc)[:400]})
        raise


if __name__=='__main__':run()
