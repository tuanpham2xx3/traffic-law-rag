"""Bounded recovery into a new edition; preserve failed attempts and budget."""
import json,hashlib
from pathlib import Path
from tools.data.question_pool_campaign import sha
from tools.data.question_pool_semantic_review import BoundedClient,STRICT_PROMPT,strict_adjudicate,write

def run():
    parent=Path('reports/question-pool-semantic-review-v1').resolve()
    old=parent/'strict-v2-full-review';out=parent/'strict-v2-full-review-recovery-v1'
    if out.exists():raise FileExistsError(out)
    packets=json.loads((old/'packets.json').read_text(encoding='utf-8'))
    entries=json.loads((old/'results.json').read_text(encoding='utf-8'))['reviews']
    successful=[]
    for e in entries:
        path=old/e['raw'];assert sha(path)==e['raw_sha256']
        if json.loads(path.read_text(encoding='utf-8')).get('ok') is True:
            successful.append({**e,'raw':str(path),'recovery_reused_successful_raw':True})
    done={e['id'] for e in successful};pending=[p for p in packets if p['id'] not in done]
    out.mkdir();write(out/'recovery-inputs.json',{'original_results_sha256':sha(old/'results.json'),'original_packets_sha256':sha(old/'packets.json'),'reused':len(done),'pending_ids':[p['id'] for p in pending],'reason':'One JSONDecodeError is malformed response, not account quota exhaustion.'})
    policy=json.loads((old/'raw/budget.json').read_text(encoding='utf-8'))
    policy={k:policy[k] for k in ('request_limit','token_reservation_limit','authorization')}
    client=BoundedClient(out/'raw','ag/gemini-3-flash',budget_root=parent,policy=policy)
    originals={p['id']:p for p in __import__('tools.data.question_pool_campaign',fromlist=['rows']).rows(parent/'packets-v2/packets.jsonl')}
    for start in range(0,len(pending),2):
        batch=pending[start:start+2];prompt=STRICT_PROMPT+json.dumps(batch,ensure_ascii=False)
        raw,name=client.request(prompt);path=out/'raw'/(name+'.json')
        if raw.get('ok') is not True:
            write(out/'stop.json',{'status':'STOP_PROVIDER','raw':str(path)});break
        reviews=raw.get('response',{}).get('reviews',[])
        for p in batch:
            found=[v for v in reviews if isinstance(v,dict) and v.get('id')==p['id']]
            v=found[0] if len(found)==1 else {}
            successful.append({'id':p['id'],'packet_sha256':p['packet_sha256'],'fact_revision_sha256':originals[p['id']]['fact_revision_sha256'],'verdict':v,'decision':strict_adjudicate({**p,'negatives':[]},v),'raw':str(path),'raw_sha256':sha(path),'prompt_sha256':hashlib.sha256(prompt.encode()).hexdigest(),'batch_ids':[x['id'] for x in batch],'reviewer':'9router/ag/gemini-3-flash'})
        write(out/'results.json',{'reviews':successful,'wave_locked':True,'semantic_stage_complete':False})
    write(out/'packets.json',packets)
    print(json.dumps({'reviewed':len(successful),'planned':len(packets),'new_requests_max':(len(pending)+1)//2}))

if __name__=='__main__':run()
