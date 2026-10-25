"""One bounded bug-fix branch after the recorded 493/500 STOP; gates unchanged."""
import hashlib
import json
from collections import Counter

from sklearn.feature_extraction.text import TfidfVectorizer

from tools.data import pilot_synthetic_questions as api
from tools.data.pilot_synthetic_questions import CORPUS
from tools.data.improve_synthetic_pilot import CHECKS, normalize
from tools.data.synthetic_500 import (
    ROOT, JUDGE, dump, export, prepare, run_batch,
    schema_errors, select_source,
)

ADDITIONS=['ND-168-2024::dieu_42::0971','ND-238-2026::dieu_10::khoan_1::diem_b::0035',
           'ND-238-2026::dieu_17::khoan_1::0108']
BANNED={'ND-238-2026::dieu_18::0110':'incomplete operative sentence',
        'ND-165-2024::dieu_67::khoan_1::0663':'sentence cut at unresolved clause reference',
        'ND-165-2024::dieu_54::khoan_2::diem_b::0563':'single available fact repeats Gold pg100_046'}


def attach_neighbors(row,vec,matrix,gold):
    scores=(vec.transform([normalize(row['case']['question'])])@matrix.T).toarray()[0]
    row['neighbors_gold']=[{**gold[k],'score':round(float(scores[k]),4)}
                           for k in scores.argsort()[-3:][::-1] if scores[k]>=.35]


def main():
    api.ROOT=ROOT
    if not (ROOT/'initial-stop-summary.json').exists():
        dump('initial-stop-summary.json',json.loads((ROOT/'summary.json').read_text(encoding='utf-8')))
        dump('initial-quarantine.json',json.loads((ROOT/'quarantine.json').read_text(encoding='utf-8')))
    raw={c['chunk_id']:c for c in (json.loads(l) for l in CORPUS.read_text(encoding='utf-8').splitlines() if l.strip())}
    dump('repair-manifest.json',{'branch':'D_source_selection_and_list_ordinal_fix','max_extra_rounds':2,
         'quality_gates_relaxed':False,'quotas_changed':False,'source_reuse_caps_changed':False,
         'source_additions':[{'chunk_id':cid,'body_sha256':hashlib.sha256(raw[cid]['text'].encode()).hexdigest(),
                              'length':len(raw[cid]['text'])} for cid in ADDITIONS],
         'excluded_sources':BANNED,'total_request_budget':400})
    frozen,candidates,gold=prepare()
    candidates=[s for s in candidates if s['chunk_id'] not in BANNED]
    state=json.loads((ROOT/'state.json').read_text(encoding='utf-8'));rows=state['rows'];calls=state['calls']
    vec=TfidfVectorizer(analyzer='char',ngram_range=(3,5));matrix=vec.fit_transform(normalize(g['question']) for g in gold)
    by_slot={s['id']:s for s in state['slots']}
    # Keep the correctly grounded example that failed only due to list numbering;
    # require a fresh independent model verdict after the numeric validator fix.
    reusable=[r for r in rows.values() if not r.get('accepted') and r.get('case',{}).get('question')
              and not schema_errors(r['case'],r['source']) and r['id']=='s500_0264']
    if reusable:
        for r in reusable:attach_neighbors(r,vec,matrix,gold)
        prompt=JUDGE+json.dumps(reusable,ensure_ascii=False)
        name='judge-fix-ordinals-'+hashlib.sha256(prompt.encode()).hexdigest()[:16]
        result=api.call(prompt,name);calls.append(name+'.json')
        judgments={r['id']:r for r in result.get('response',{}).get('reviews',[])} if result['ok'] else {}
        for row in reusable:
            j=judgments.get(row['id'],{})
            if all(j.get(k) is True for k in CHECKS+('distinct_from_gold',)) and j.get('reasons'):
                row.update(errors=[],review=j,accepted=True,repair_branch='list_ordinal_validation_fix')
    for wave in range(1,3):
        pending=[r for r in rows.values() if not r.get('accepted')]
        if not pending:break
        if len(set(calls))+2*((len(pending)+7)//8)>400:break
        su=Counter(r['source']['chunk_id'] for r in rows.values() if r.get('accepted'))
        fu=Counter(r['source']['family'] for r in rows.values() if r.get('accepted'))
        jobs=[]
        for old in pending:
            slot=by_slot[old['id']]
            pool=[s for s in candidates if s['chunk_id']!=old.get('source',{}).get('chunk_id')]
            source=select_source(slot['topic'],pool,su,fu,slot['kind'])
            if source is None:continue
            source=dict(source);source.update(slot)
            source['previous_failure']={'errors':old.get('errors',[]),'instruction':'Use a different complete fact from this qualified source. Do not repeat a truncated sentence or Gold intent.'}
            jobs.append(source);su[source['chunk_id']]+=1;fu[source['family']]+=1
        for offset in range(0,len(jobs),8):
            batch,names=run_batch(jobs[offset:offset+8],10+wave,(vec,matrix),gold);calls.extend(names)
            seen={normalize(r['case']['question']) for r in rows.values() if r.get('accepted')}
            gold_exact={normalize(g['question']) for g in gold}
            for row in batch:
                if row['accepted']:
                    q=normalize(row['case']['question'])
                    if q in seen or q in gold_exact:row['accepted']=False;row['errors'].append('exact_duplicate')
                    else:seen.add(q)
                row['repair_branch']='qualified_short_source_and_fresh_selection'
                rows[row['id']]=row
            state.update(rows=rows,calls=calls);dump('state.json',state)
            print('targeted repair',wave,'accepted',sum(r.get('accepted',False) for r in rows.values()),flush=True)
    count=sum(r.get('accepted',False) for r in rows.values())
    result=export(rows,frozen,calls,'PASS' if count==500 else 'STOP_NOT_MET',
                  'Bounded source-selection/ordinal bug-fix branch; all gates retained.' if count==500 else 'Two targeted repair attempts exhausted.')
    state.update(rows=rows,calls=calls);dump('state.json',state)
    print(json.dumps(result,ensure_ascii=False))


if __name__=='__main__':main()
