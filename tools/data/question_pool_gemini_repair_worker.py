"""Gemini mechanical repair review; immutable revisions, no TRAIN approval."""
import contextlib,json,os,time,hashlib
from pathlib import Path
from tools.data.question_pool_campaign import digest,sha
from tools.data.question_pool_semantic_review import BoundedClient,STRICT_PROMPT,strict_adjudicate,write
from tools.data.question_pool_proposition_pilot import safe_sender

POLICY={'request_limit':500,'token_reservation_limit':15000000,'authorization':'Root bounded end-to-end extension 2026-10-30; shared cumulative history retained.'}
PROMPT=STRICT_PROMPT+' Every subject evidence quote must be a continuous exact visible substring, no ellipsis or normalization. For OR alternatives do not require both actions simultaneously. Return every input ID once. Do not silently rewrite supplied facts.\n'

def revise(row):
    r=json.loads(json.dumps(row));r['parent_draft_v4_sha256']=row['draft_sha256']
    if r['id'] in {'s500_0199','s500_0448'}:
        quote='Xử lý, khắc phục trong phạm vi quản lý hoặc kiến nghị cơ quan quản lý đường bộ, người quản lý, sử dụng đường bộ xử lý, khắc phục kịp thời'
        r['facts']=[{'fact':'Trong trường hợp được nêu trong câu hỏi, cơ quan Cảnh sát giao thông xử lý, khắc phục trong phạm vi quản lý hoặc kiến nghị cơ quan quản lý đường bộ, người quản lý, sử dụng đường bộ xử lý, khắc phục kịp thời.','quote':quote}]
        r['fact_revision_sha256']=digest({'query':r['query'],'facts':r['facts'],'source_assembly':r.get('source_proof')})
        r['operator_repair']='Preserve source OR; alternatives are not simultaneous unconditional duties.'
    r['reviewer']='draft author; Gemini independent review pending'
    r['negative_labels_invalidated']=True;r['train_admitted']=False
    r.pop('draft_sha256',None);r['draft_sha256']=digest(r)
    return r

def packet(r):
    return {'id':r['id'],'packet_sha256':r['draft_sha256'],'query':r['query'],'facts':r['facts'],
            'positive_visible':r['positive_visible'],'source_context_for_scope_only':r['positive_visible'],
            'required_subjects':[]}

@contextlib.contextmanager
def provider_lock(root):
    path=root/'.api-reservation.lock';start=time.monotonic()
    while True:
        try:fd=os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY);break
        except FileExistsError:
            if time.monotonic()-start>180:raise RuntimeError('provider_lock_timeout_inspect_owner')
            time.sleep(1)
    try:
        os.write(fd,json.dumps({'pid':os.getpid(),'worker':'gemini_repair'}).encode());os.close(fd)
        yield
    finally:path.unlink()

def run():
    base=Path('reports/question-pool-independent-positive-audit-v1')
    src=base/'repair-wave-v4/drafts.json';out=base/'repair-wave-v5'
    if out.exists():raise FileExistsError(out)
    drafts=[revise(r) for r in json.loads(src.read_text(encoding='utf-8'))]
    assert len(drafts)==47 and len({r['id'] for r in drafts})==47
    for r in drafts:
        assert r['query_complete'] and r['pair_tokens']<=384 and all(f['quote'] in r['positive_visible'] for f in r['facts'])
        assert r['source_family_gate']['protected'] is False
    out.mkdir();write(out/'drafts.json',drafts)
    budgetroot=Path('reports/question-pool-semantic-review-v1').resolve()
    rawfolder=budgetroot/'repair-wave-v5-review';rawfolder.mkdir(exist_ok=False)
    client=BoundedClient(rawfolder,'ag/gemini-3-flash',budget_root=budgetroot,send=safe_sender(rawfolder),policy=POLICY)
    entries=[]
    for start in range(0,len(drafts),2):
        batch=[packet(r) for r in drafts[start:start+2]];prompt=PROMPT+json.dumps(batch,ensure_ascii=False)
        with provider_lock(budgetroot):raw,name=client.request(prompt)
        rawpath=rawfolder/(name+'.json')
        values=raw.get('response',{}).get('reviews',[]) if isinstance(raw.get('response'),dict) else []
        for p in batch:
            found=[v for v in values if isinstance(v,dict) and v.get('id')==p['id']]
            v=found[0] if len(found)==1 else {}
            entries.append({'id':p['id'],'packet_sha256':p['packet_sha256'],'fact_revision_sha256':next(r['fact_revision_sha256'] for r in drafts if r['id']==p['id']),
                'verdict':v,'decision':strict_adjudicate({**p,'negatives':[]},v),'reviewer':'9router/ag/gemini-3-flash',
                'raw':str(rawpath),'raw_sha256':sha(rawpath),'prompt_sha256':hashlib.sha256(prompt.encode()).hexdigest(),'batch':batch})
        write(out/'review-results.json',{'reviews':entries,'train_admitted':False,'independent_root_review_pending':True})
        if raw.get('ok') is not True:
            write(out/'stop.json',{'reason':'provider_response_failed','raw':str(rawpath)});break
        print(json.dumps({'reviewed':len(entries),'positive':sum(e['decision']['positive_pass'] for e in entries)}),flush=True)
    summary={'drafts':47,'reviewed':len(entries),'schema_valid':sum(e['decision']['schema_valid'] for e in entries),
      'positive':sum(e['decision']['positive_pass'] for e in entries),'pending_ids':[r['id'] for r in drafts if r['id'] not in {e['id'] for e in entries}],
      'failed_ids':[e['id'] for e in entries if not e['decision']['positive_pass']],'train_admitted':False,'independent_root_review_pending':True}
    write(out/'summary.json',summary)
    write(out/'manifest.json',{'inputs':{str(src):sha(src)},'outputs':{p.name:sha(p) for p in out.iterdir() if p.is_file()},'raw_receipts':{str(p):sha(p) for p in rawfolder.iterdir() if p.is_file()}})
    print(json.dumps(summary))

def recover():
    base=Path('reports/question-pool-independent-positive-audit-v1/repair-wave-v5')
    drafts=json.loads((base/'drafts.json').read_text(encoding='utf-8'))
    old=json.loads((base/'review-results.json').read_text(encoding='utf-8'))['reviews']
    byid={r['id']:r for r in drafts}
    pending=[byid[e['id']] for e in old if not e['decision']['positive_pass']]
    done={e['id'] for e in old};pending += [r for r in drafts if r['id'] not in done]
    out=base.parent/'repair-wave-v5-review-pass2';out.mkdir(exist_ok=False)
    budgetroot=Path('reports/question-pool-semantic-review-v1').resolve();rawfolder=budgetroot/'repair-wave-v5-review-pass2';rawfolder.mkdir(exist_ok=False)
    client=BoundedClient(rawfolder,'ag/gemini-3-flash',budget_root=budgetroot,send=safe_sender(rawfolder),policy=POLICY)
    promptbase=PROMPT+' CRITICAL OUTPUT SCHEMA: if subject_scope_supported=true then subject_evidence MUST contain at least one object, e.g. {"subject":"exact subject string","quote":"EXACT CASE-SENSITIVE continuous substring of positive_visible"}. Copy a whole visible sentence or heading as quote; do NOT capitalize, shorten, normalize whitespace or punctuation. If unable to supply a truthful exact quote use subject_scope_supported=false. Do not assume previous verdict; rejudge every item.\n'
    entries=[]
    for start in range(0,len(pending),2):
        batch=[packet(r) for r in pending[start:start+2]];prompt=promptbase+json.dumps(batch,ensure_ascii=False)
        with provider_lock(budgetroot):raw,name=client.request(prompt)
        rawpath=rawfolder/(name+'.json');values=raw.get('response',{}).get('reviews',[]) if isinstance(raw.get('response'),dict) else []
        for p in batch:
            found=[v for v in values if isinstance(v,dict) and v.get('id')==p['id']];v=found[0] if len(found)==1 else {}
            entries.append({'id':p['id'],'packet_sha256':p['packet_sha256'],'fact_revision_sha256':byid[p['id']]['fact_revision_sha256'],'verdict':v,'decision':strict_adjudicate({**p,'negatives':[]},v),'reviewer':'9router/ag/gemini-3-flash','raw':str(rawpath),'raw_sha256':sha(rawpath),'prompt_sha256':hashlib.sha256(prompt.encode()).hexdigest(),'batch':batch})
        write(out/'results.json',{'reviews':entries,'train_admitted':False,'independent_root_review_pending':True})
        if raw.get('ok') is not True:break
    current={e['id']:e for e in old}
    current.update({e['id']:e for e in entries})
    summary={'drafts':len(drafts),'second_pass_jobs':len(pending),'second_pass_reviewed':len(entries),'positive':sum(e['decision']['positive_pass'] for e in current.values()),'held_ids':[r['id'] for r in drafts if r['id'] not in current or not current[r['id']]['decision']['positive_pass']], 'train_admitted':False,'independent_root_review_pending':True}
    write(out/'current-results.json',{'reviews':list(current.values()),'summary':summary});write(out/'summary.json',summary)
    write(out/'manifest.json',{'inputs':{str(base/'drafts.json'):sha(base/'drafts.json'),str(base/'review-results.json'):sha(base/'review-results.json')},'outputs':{p.name:sha(p) for p in out.iterdir() if p.is_file()},'raw_receipts':{str(p):sha(p) for p in rawfolder.iterdir() if p.is_file()}})
    print(json.dumps(summary))

if __name__=='__main__':
    import sys
    recover() if '--recover' in sys.argv else run()
