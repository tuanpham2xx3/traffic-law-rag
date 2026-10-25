"""Audit lexical cross-family neighbors, without generating any question."""
import concurrent.futures
import hashlib
import json
from tools.data import pilot_synthetic_questions as api
from tools.data.full_semantic_audit import ROOT,DUP_PROMPT,request_cache_paths,bounded_map


def main():
    api.ROOT=ROOT
    pairs=json.loads((ROOT/'cross-family-neighbors.json').read_text(encoding='utf-8'))
    jobs=[{'id':f'cross-{i:03}', 'questions':[{'id':p['a'],'query':p['question_a'],'facts':[f['fact'] for f in p['facts_a']]},
                                         {'id':p['b'],'query':p['question_b'],'facts':[f['fact'] for f in p['facts_b']]}]} for i,p in enumerate(pairs)]
    statepath=ROOT/'cross-state.json';state=json.loads(statepath.read_text(encoding='utf-8')) if statepath.exists() else {'groups':{},'calls':[]}
    jobmap={j['id']:j for j in jobs}
    if any(k not in jobmap or v['packet']!=jobmap[k] for k,v in state['groups'].items()):raise ValueError('Cross-neighbor packet changed; cannot reuse review')
    pending=[j for j in jobs if j['id'] not in state['groups']];batches=[pending[i:i+6] for i in range(0,len(pending),6)]
    used=len(request_cache_paths())
    if used+len(batches)>160:raise ValueError('STOP_BUDGET')
    def request(batch):
        prompt=DUP_PROMPT+json.dumps(batch,ensure_ascii=False);digest=hashlib.sha256(prompt.encode()).hexdigest()
        name='cross-review-'+digest[:20]
        return batch,name,digest,api.call(prompt,name)
    if batches:
        for batch,name,digest,raw in bounded_map(request,batches):
            state['calls'].append(name+'.json');response=raw.get('response',{});groups=response.get('groups',[]) if isinstance(response,dict) else []
            for job in batch:
                matches=[g for g in groups if isinstance(g,dict) and g.get('id')==job['id']]
                if not raw.get('ok') or len(matches)!=1:continue
                g=matches[0];ds=g.get('duplicates');ids={q['id'] for q in job['questions']}
                if not isinstance(ds,list) or any(not isinstance(d,dict) or d.get('a') not in ids or d.get('b') not in ids or d['a']==d['b'] or not d.get('reason') for d in ds):continue
                state['groups'][job['id']]={'packet':job,'verdict':g,'raw':name+'.json','prompt_sha256':digest}
            statepath.write_text(json.dumps(state,ensure_ascii=False,indent=2),encoding='utf-8')
            print(json.dumps({'cross_pairs_reviewed':len(state['groups']),'planned':len(jobs)},ensure_ascii=False),flush=True)
    suggestions=[d for g in state['groups'].values() for d in g['verdict']['duplicates']]
    (ROOT/'cross-duplicate-suggestions.json').write_text(json.dumps(suggestions,ensure_ascii=False,indent=2),encoding='utf-8')
    if len(state['groups'])!=len(jobs):raise ValueError('Cross-neighbor coverage incomplete; do not claim full supplemental audit')
    print(json.dumps({'cross_pairs':len(jobs),'duplicate_suggestions':len(suggestions)}))


if __name__=='__main__':main()
