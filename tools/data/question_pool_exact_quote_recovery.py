"""Final bounded schema-repair review; all prior requests remain counted."""
import json,hashlib
from pathlib import Path
from tools.data.question_pool_campaign import sha
from tools.data.question_pool_semantic_review import BoundedClient,STRICT_PROMPT,strict_adjudicate,write

def run(revision=2):
    root=Path('reports/question-pool-semantic-review-v1').resolve()
    source=Path('reports/question-pool-semantic-revalidation-v1/revalidated-results.json')
    data=json.loads(source.read_text(encoding='utf-8'))
    packets={p['id']:p for p in json.loads((root/'strict-v2-full-review/packets.json').read_text(encoding='utf-8'))}
    prior=json.loads((root/'exact-quote-recovery-v1/results.json').read_text(encoding='utf-8'))['reviews']
    valid={e['id'] for e in prior if e['decision']['schema_valid']}
    pending=[packets[e['id']] for e in data['reviews'] if not e['decision']['schema_valid'] and e['id'] not in valid]
    out=root/('exact-quote-recovery-v'+str(revision))
    if out.exists():raise FileExistsError(out)
    out.mkdir();write(out/'inputs.json',{'source_sha256':sha(source),'pending':len(pending),'call_limit_total':100})
    promptbase=STRICT_PROMPT+'SCHEMA REPAIR: Every subject_evidence.quote MUST be copied as one continuous verbatim substring of positive_visible. Never use ellipsis, abbreviated text, joined fragments or translated quotes. Include at least one exact quote when subject_scope_supported=true. Return actual boolean judgments; do not assume previous acceptance.\n'
    (out/'prompt.txt').write_text(promptbase,encoding='utf-8')
    policy={'request_limit':180,'token_reservation_limit':6000000,'authorization':'User renewed end-to-end execution 2026-10-30 after explicit budget checkpoint; all prior98 calls retained.'}
    client=BoundedClient(out/'raw','ag/gemini-3-flash',budget_root=root,policy=policy)
    entries=[]
    for i in range(0,len(pending),2):
        batch=pending[i:i+2];prompt=promptbase+json.dumps(batch,ensure_ascii=False)
        raw,name=client.request(prompt);path=out/'raw'/(name+'.json')
        if raw.get('ok') is not True:
            write(out/'stop.json',{'status':'STOP_PROVIDER','raw':str(path)});break
        values=raw.get('response',{}).get('reviews',[])
        for p in batch:
            found=[v for v in values if isinstance(v,dict) and v.get('id')==p['id']];v=found[0] if len(found)==1 else {}
            entries.append({'id':p['id'],'packet_sha256':p['packet_sha256'],'verdict':v,'decision':strict_adjudicate({**p,'negatives':[]},v),'raw':str(path),'raw_sha256':sha(path),'prompt_sha256':hashlib.sha256(prompt.encode()).hexdigest(),'batch_ids':[x['id'] for x in batch],'reviewer':'9router/ag/gemini-3-flash'})
        write(out/'results.json',{'reviews':entries,'semantic_stage_complete':False,'wave_locked':True})
    print(json.dumps({'reviewed':len(entries),'valid':sum(e['decision']['schema_valid'] for e in entries),'positive':sum(e['decision']['positive_pass'] for e in entries),'planned':len(pending)}))

if __name__=='__main__':run()
