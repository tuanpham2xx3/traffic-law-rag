"""Rejudge explicitly approved fact corrections; questions/sources stay locked."""
import concurrent.futures
import hashlib
import json
from tools.data import pilot_synthetic_questions as api
from tools.data.full_semantic_audit import ROOT,PROMPT,adjudicate,request_cache_paths,bounded_map


def main():
    api.ROOT=ROOT
    read=lambda name:json.loads((ROOT/name).read_text(encoding='utf-8'))
    state=read('state.json');patches=read('approved-fact-repairs.json')
    result=read('repair-state.json') if (ROOT/'repair-state.json').exists() else {'reviews':{},'calls':[]}
    jobs=[]
    for patch in patches:
        original=state['reviews'][patch['id']]['packet'];job=dict(original)
        facts=patch['required_facts']
        if not patch.get('reason') or not 1<=len(facts)<=4 or any(not f.get('fact') or not f.get('quote') or f['quote'] not in original['positive_visible'] for f in facts):raise ValueError('Invalid repair '+patch['id'])
        job['facts']=facts
        if patch['id'] not in result['reviews']:jobs.append(job)
        elif result['reviews'][patch['id']]['packet']!=job:raise ValueError('Repair changed; use new edition')
    batches=[jobs[i:i+6] for i in range(0,len(jobs),6)]
    used=len(request_cache_paths())
    if len(batches)>160-used:raise ValueError('STOP_BUDGET: repair batch exceeds remaining request budget')
    def request(batch):
        prompt=PROMPT+json.dumps(batch,ensure_ascii=False)
        digest=hashlib.sha256(prompt.encode()).hexdigest();name='repair-'+digest[:20]
        return batch,name,digest,api.call(prompt,name,timeout_seconds=600)
    if batches:
        for batch,name,digest,raw in bounded_map(request,batches):
            result['calls'].append(name+'.json')
            response=raw.get('response',{});rs=response.get('reviews',[]) if isinstance(response,dict) else []
            for job in batch:
                matches=[r for r in rs if isinstance(r,dict) and r.get('id')==job['id']]
                if raw.get('ok') and len(matches)==1 and adjudicate(job,matches[0])['schema_valid']:
                    result['reviews'][job['id']]={'packet':job,'verdict':matches[0],'raw':name+'.json','prompt_sha256':digest}
            (ROOT/'repair-state.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
            print(json.dumps({'repairs_reviewed':len(result['reviews']),'planned':len(patches)},ensure_ascii=False),flush=True)
    print(json.dumps({'planned':len(patches),'reviewed':len(result['reviews']),'passed_positive':sum(adjudicate(e['packet'],e['verdict'])['positive_pass'] for e in result['reviews'].values())}))


if __name__=='__main__':main()
