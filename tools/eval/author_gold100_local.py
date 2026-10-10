"""Bounded source-only Gold authoring via local9router; fail-fast, no retries."""
import argparse
import hashlib
import json
import time
import os
import sqlite3
import re
import base64
import uuid
from contextlib import contextmanager
import urllib.request
import urllib.error
from pathlib import Path

ROOT=Path('reports/production-candidate-20261010/P4')
LEDGER=ROOT.parent/'provider-budget-ledger.json'

def local_key():
    directory=Path(os.environ['APPDATA'])/'9router'
    db=directory/'db/data.sqlite'
    if db.exists():
        with sqlite3.connect(db.as_uri()+'?mode=ro',uri=True) as connection:
            row=connection.execute('SELECT key FROM apiKeys WHERE isActive=1 ORDER BY createdAt LIMIT 1').fetchone()
            if row: return str(row[0])
    legacy=directory/'db.json'
    if legacy.exists():
        data=json.loads(legacy.read_text(encoding='utf-8-sig'))
        for row in data.get('apiKeys',[]):
            if row.get('isActive',True) and row.get('key'):return row['key']
    raise RuntimeError('local_router_key_unavailable')

def save(path,data):
    path.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')

@contextmanager
def locked_ledger():
    import msvcrt
    lock=LEDGER.with_suffix('.lock')
    with lock.open('a+b') as handle:
        if handle.tell()==0:handle.write(b'0');handle.flush()
        handle.seek(0);msvcrt.locking(handle.fileno(),msvcrt.LK_LOCK,1)
        try:
            data=json.loads(LEDGER.read_text(encoding='utf-8'))
            yield data
            save(LEDGER,data)
        finally:
            handle.seek(0);msvcrt.locking(handle.fileno(),msvcrt.LK_UNLCK,1)

def main():
    global ROOT
    parser=argparse.ArgumentParser();parser.add_argument('--limit',type=int,default=1)
    parser.add_argument('--model',choices=['ag/gemini-3.7-flash-medium','ag/gemini-3.7-flash-high','ag/gemini-3.8-flash-high','ag/gemini-3.1-pro-low'],default='ag/gemini-3.7-flash-medium')
    parser.add_argument('--draft-dir',type=Path,default=ROOT)
    parser.add_argument('--jobs-name',default=None)
    parser.add_argument('--timeout',type=int,default=90)
    parser.add_argument('--stage',choices=['author','review'],default='author');a=parser.parse_args()
    ROOT=a.draft_dir
    if not 1<=a.limit<=20: raise ValueError('invalid_job_limit')
    if not 10<=a.timeout<=180:raise ValueError('invalid_timeout')
    if a.jobs_name and (Path(a.jobs_name).name!=a.jobs_name or not a.jobs_name.endswith('.json')):raise ValueError('invalid_jobs_name')
    jobs=json.loads((ROOT/(a.jobs_name or a.stage+'-jobs.json')).read_text(encoding='utf-8'))
    key=local_key()
    name='author-local-pro-low-results.json' if '3.1-pro' in a.model else 'author-local-38-high-results.json' if '3.8' in a.model else 'author-local-high-results.json' if a.model.endswith('-high') else 'author-local-authenticated-results.json'
    if a.stage=='review':name=name.replace('author','review',1)
    path=ROOT/name
    payload=json.loads(path.read_text(encoding='utf-8')) if path.exists() else {'provider':'9router-antigravity','model':a.model,'results':[],'retries':0}
    done={r['id'] for r in payload['results']}
    count=0
    for job in jobs:
        if job['id'] in done: continue
        if count>=a.limit: break
        reservation=uuid.uuid4().hex
        with locked_ledger() as ledger:
            if ledger['reserved_attempts']>=ledger['limit']: raise ValueError('budget_exhausted')
            ledger['reserved_attempts']+=1
            ledger['jobs'].append({'stage':'Gold100 local '+a.stage,'id':job['id'],'reservation':reservation,'status':'reserved','attempt_limit':1,'reserved_before_dispatch':True})
        content=job['prompt']
        if job.get('images'):
            content=[{'type':'text','text':job['prompt']}]
            for item in job['images']:
                content.append({'type':'text','text':'Original PDF page for '+item['case_id']})
                content.append({'type':'image_url','image_url':{'url':'data:image/png;base64,'+base64.b64encode(Path(item['path']).read_bytes()).decode('ascii')}})
        data={'model':payload['model'],'stream':False,'temperature':0,'max_tokens':8192,'response_format':{'type':'json_object'},'messages':[{'role':'system','content':'Return one JSON object; use supplied legal source only.'},{'role':'user','content':content}]}
        request=urllib.request.Request('http://127.0.0.1:20128/v1/chat/completions',data=json.dumps(data,ensure_ascii=False).encode(),headers={'Content-Type':'application/json','Authorization':'Bearer '+key},method='POST')
        row={'id':job['id'],'prompt_sha256':hashlib.sha256(job['prompt'].encode()).hexdigest(),'ok':False}
        start=time.monotonic()
        try:
            with urllib.request.urlopen(request,timeout=a.timeout) as response:
                raw=response.read().decode('utf-8')
            row['wire_sha256']=hashlib.sha256(raw.encode()).hexdigest()
            if raw.lstrip().startswith('data:'):
                pieces=[];usage={}
                for line in raw.splitlines():
                    if not line.startswith('data:') or line[5:].strip()=='[DONE]':continue
                    event=json.loads(line[5:].strip())
                    for choice in event.get('choices',[]):pieces.append(choice.get('delta',{}).get('content') or '')
                    if event.get('usage'):usage=event['usage']
                body={'choices':[{'message':{'content':''.join(pieces)}}],'usage':usage}
            else: body=json.loads(raw)
            content=body['choices'][0]['message']['content']
            row.update(raw_content=content,usage=body.get('usage',{}))
            clean=re.sub(r'^```(?:json)?\s*|\s*```$', '',content.strip())
            row.update(ok=True,response=json.loads(clean))
        except urllib.error.HTTPError as exc: row.update(error_class='http_error',status=exc.code)
        except Exception as exc: row['error_class']=type(exc).__name__
        row['elapsed_ms']=round((time.monotonic()-start)*1000)
        payload['results'].append(row);save(path,payload)
        with locked_ledger() as ledger:
            ledger['completed_attempts_confirmed']+=1
            entry=next(x for x in ledger['jobs'] if x.get('reservation')==reservation)
            entry['status']='completed' if row['ok'] else 'failed'
        count+=1
        print(json.dumps({'completed_local':len(payload['results']),'ok':row['ok'],'status':row.get('status')}),flush=True)
        if not row['ok']: return 1
    return 0

if __name__=='__main__':raise SystemExit(main())
