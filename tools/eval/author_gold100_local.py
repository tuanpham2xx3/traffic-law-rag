"""Bounded source-only Gold authoring via local9router; fail-fast, no retries."""
import argparse
import hashlib
import json
import time
import os
import sqlite3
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

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--limit',type=int,default=1)
    parser.add_argument('--model',choices=['ag/gemini-3.7-flash-medium','ag/gemini-3.7-flash-high'],default='ag/gemini-3.7-flash-medium');a=parser.parse_args()
    if not 1<=a.limit<=20: raise ValueError('invalid_job_limit')
    jobs=json.loads((ROOT/'author-jobs.json').read_text(encoding='utf-8'))
    key=local_key()
    path=ROOT/('author-local-high-results.json' if a.model.endswith('-high') else 'author-local-authenticated-results.json')
    payload=json.loads(path.read_text(encoding='utf-8')) if path.exists() else {'provider':'9router-antigravity','model':a.model,'results':[],'retries':0}
    done={r['id'] for r in payload['results']}
    count=0
    for job in jobs:
        if job['id'] in done: continue
        if count>=a.limit: break
        ledger=json.loads(LEDGER.read_text(encoding='utf-8'))
        if ledger['reserved_attempts']>=ledger['limit']: raise ValueError('budget_exhausted')
        ledger['reserved_attempts']+=1
        ledger['jobs'].append({'stage':'Gold100 local author','id':job['id'],'status':'reserved','attempt_limit':1,'reserved_before_dispatch':True})
        save(LEDGER,ledger)
        data={'model':payload['model'],'temperature':0,'max_tokens':6144,'response_format':{'type':'json_object'},'messages':[{'role':'system','content':'Return one JSON object; use supplied legal source only.'},{'role':'user','content':job['prompt']}]}
        request=urllib.request.Request('http://127.0.0.1:20128/v1/chat/completions',data=json.dumps(data,ensure_ascii=False).encode(),headers={'Content-Type':'application/json','Authorization':'Bearer '+key},method='POST')
        row={'id':job['id'],'prompt_sha256':hashlib.sha256(job['prompt'].encode()).hexdigest(),'ok':False}
        start=time.monotonic()
        try:
            with urllib.request.urlopen(request,timeout=90) as response: body=json.load(response)
            content=body['choices'][0]['message']['content']
            row.update(ok=True,response=json.loads(content),usage=body.get('usage',{}))
        except urllib.error.HTTPError as exc: row.update(error_class='http_error',status=exc.code)
        except Exception as exc: row['error_class']=type(exc).__name__
        row['elapsed_ms']=round((time.monotonic()-start)*1000)
        payload['results'].append(row);save(path,payload)
        ledger=json.loads(LEDGER.read_text(encoding='utf-8'));ledger['completed_attempts_confirmed']+=1;ledger['jobs'][-1]['status']='completed' if row['ok'] else 'failed';save(LEDGER,ledger)
        count+=1
        print(json.dumps({'completed_local':len(payload['results']),'ok':row['ok'],'status':row.get('status')}),flush=True)
        if not row['ok']: break

if __name__=='__main__':main()
