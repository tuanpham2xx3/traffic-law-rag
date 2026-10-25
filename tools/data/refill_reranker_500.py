"""Refill unique token-visible positives against the local reranker contract."""
import concurrent.futures
import argparse
import hashlib
import html
import json
from collections import Counter
from pathlib import Path

from sklearn.feature_extraction.text import TfidfVectorizer
from tokenizers import Tokenizer

from tools.data import pilot_synthetic_questions as api
from tools.data import synthetic_500 as campaign
from tools.data.improve_synthetic_pilot import normalize
from tools.data.repair_reranker_dataset import TOKENIZER, audit_pair, runtime_text_function

ROOT=Path('reports/reranker-ready-20261025')
PREVIOUS=Path('reports/synthetic-500-repair-20261025')


def dump(name,data):
    (ROOT/name).write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')


def nearest_score(query,queries):
    if not queries:return 0
    mat=TfidfVectorizer(analyzer='char',ngram_range=(3,5)).fit_transform([normalize(query)]+[normalize(q) for q in queries])
    return float((mat[:1]@mat[1:].T).max())


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--complete',action='store_true');parser.add_argument('--dedup-clean',action='store_true');args=parser.parse_args()
    ROOT.mkdir(parents=True,exist_ok=True);api.ROOT=ROOT
    frozen,sources,gold=campaign.prepare()
    corpus={c['chunk_id']:c for c in (json.loads(l) for l in campaign.api.CORPUS.read_text(encoding='utf-8').splitlines() if l.strip())}
    candidate_text=runtime_text_function();tokenizer=Tokenizer.from_file(str(TOKENIZER))
    positives=[json.loads(l) for l in (PREVIOUS/'positive_candidates.jsonl').read_text(encoding='utf-8').splitlines() if l.strip()]
    backlog=json.loads((PREVIOUS/'replacement_backlog.json').read_text(encoding='utf-8'))
    statepath=ROOT/'refill-state.json'
    if statepath.exists():state=json.loads(statepath.read_text(encoding='utf-8'))
    else:state={'accepted':positives,'attempts':{},'rejected':[],'calls':[],'used_source_ids':[]}
    if args.dedup_clean:
        audit=json.loads((ROOT/'positive-integrity.json').read_text(encoding='utf-8'))
        remove={p['b'] for p in audit.get('near_pairs_ge_080',[])}
        replacements=[{'replaces':r['id'],'topic':r['topic'],'style':r['style'],'reason':['final_batch_tfidf_near_duplicate']}
                      for r in state['accepted'] if r['id'] in remove]
        dump('final-dedup-replacements.json',replacements)
        for slot in replacements:
            backlog=[s for s in backlog if s['replaces']!=slot['replaces']]+[slot]
            state['attempts'][slot['replaces']]=0
        state['accepted']=[r for r in state['accepted'] if r['id'] not in remove]
        args.complete=True
    used=set(state['used_source_ids'])
    original_bad=json.loads((PREVIOUS/'quarantine.json').read_text(encoding='utf-8'))
    used.update(r['positive_chunk_id'] for r in original_bad if not r['token_audit']['all_evidence_visible'])
    # Known incomplete sources and corrupted TT13 scope were diagnosed upstream.
    used.update(['ND-238-2026::dieu_18::0110','ND-165-2024::dieu_67::khoan_1::0663'])
    vec=TfidfVectorizer(analyzer='char',ngram_range=(3,5));mat=vec.fit_transform(normalize(g['question']) for g in gold)
    allocation_changes=[]
    for wave in (range(6,9) if args.dedup_clean else range(4,6) if args.complete else range(1,4)):
        accepted_ids={r['id'] for r in state['accepted']}
        pending=[s for s in backlog if s['replaces'] not in accepted_ids and state['attempts'].get(s['replaces'],0)<(5 if args.complete else 3)]
        if not pending:break
        su=Counter(r['positive_chunk_id'] for r in state['accepted'])
        fu=Counter(campaign.family(r['positive_chunk_id']) for r in state['accepted'])
        jobs=[]
        for slot in pending:
            pool=[s for s in sources if s['chunk_id'] not in used]
            source=campaign.select_source(slot['topic'],pool,su,fu,slot['style'])
            if args.complete:
                kept_sources={r['positive_chunk_id'] for r in state['accepted']}
                fresh=[s for s in pool if s['chunk_id'] not in kept_sources]
                preferred=campaign.select_source(slot['topic'],fresh,su,fu,slot['style'])
                source=preferred
                if source is None:
                    for t in ['traffic_rules','road_infrastructure','sanctions','registration','inspection','fees','license_points']:
                        source=campaign.select_source(t,fresh,su,fu,slot['style'])
                        if source is not None:break
                if source and source['topic']!=slot['topic']:
                    allocation_changes.append({'id':slot['replaces'],'from':slot['topic'],'to':source['topic'],'reason':'insufficient distinct sources in original topic'})
            if source is None:continue
            source=dict(source);source.update(id=slot['replaces'],kind=slot['style'])
            # Prompt only the prefix that this model can see, without altering the
            # actual positive passage used by the reranker.
            passage=candidate_text(corpus[source['chunk_id']])
            probe=audit_pair(tokenizer,'x '*60,passage,[passage[:20]])
            prefix_end=probe['passage_visible_char_end']
            source['text']=source['text'][:source['body_start']]+passage[:prefix_end]
            source['generation_visibility_policy']='conservative prefix, reserve approx 60 query tokens; final exact pair audited'
            jobs.append(source);used.add(source['chunk_id']);su[source['chunk_id']]+=1;fu[source['family']]+=1
            state['attempts'][slot['replaces']]=state['attempts'].get(slot['replaces'],0)+1
        batches=[jobs[i:i+5] for i in range(0,len(jobs),5)]
        with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
            futures=[pool.submit(campaign.run_batch,batch,20+wave,(vec,mat),gold) for batch in batches]
            for future in concurrent.futures.as_completed(futures):
                rows,calls=future.result();state['calls']+=calls
                for row in rows:
                    if not row['accepted']:state['rejected'].append(row);continue
                    cid=row['source']['chunk_id'];passage=candidate_text(corpus[cid]);question=row['case']['question']
                    check=audit_pair(tokenizer,question,passage,[f['quote'] for f in row['case']['required_facts']])
                    similarity=nearest_score(question,[r['query'] for r in state['accepted']])
                    errors=[]
                    if not check['all_evidence_visible']:errors.append('evidence_not_visible_in_actual_pair')
                    if similarity>=(.75 if args.dedup_clean else .80):errors.append('near_duplicate_of_kept_question')
                    if errors:
                        row.update(refill_errors=errors,nearest_similarity=similarity);state['rejected'].append(row);continue
                    state['accepted'].append({'id':row['id'],'query':question,'query_stage':'standalone_user_query_not_captured_runtime_query',
                         'positive_chunk_id':cid,'passage':passage,'source_group':row['source']['group_id'],
                         'topic':row['source']['topic'],'style':row['source']['kind'],'required_facts':row['case']['required_facts'],
                         'answer':row['case']['answer'],'token_audit':check,'judge':row['review'],
                         'source_sha256':hashlib.sha256(passage.encode()).hexdigest(),
                         'train_admitted':False,'replacement_for':row['id']})
                state['used_source_ids']=sorted(used);dump('refill-state.json',state)
                print('refill',wave,'accepted',len(state['accepted']),flush=True)
        if len(state['accepted'])==500:break
    accepted=state['accepted'];ids={r['id'] for r in accepted}
    (ROOT/'positive_candidates.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in sorted(accepted,key=lambda r:r['id'])),encoding='utf-8')
    summary={'outcome':'PASS_POSITIVES' if len(accepted)==500 else 'STOP_NOT_MET',
             'positives':len(accepted),'missing':[s for s in backlog if s['replaces'] not in ids],
             'refill_accepted':len(accepted)-444,'refill_rejected_attempts':len(state['rejected']),
             'refill_calls':len(set(state['calls'])),'live_contract_verified':False,'train_admitted':0,
             'limitations':['Queries remain standalone; live query preprocessing not verified.','Validation/test questions and verified negatives still required.']}
    summary['accepted_by_topic']=dict(Counter(r['topic'] for r in accepted))
    summary['accepted_by_style']=dict(Counter(r['style'] for r in accepted))
    if allocation_changes:dump('quota-reallocation.json',allocation_changes)
    dump('refill-summary.json',summary);dump('refill-state.json',state)
    print(json.dumps(summary,ensure_ascii=False))


if __name__=='__main__':main()
