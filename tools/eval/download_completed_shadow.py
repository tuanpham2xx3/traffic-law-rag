"""Read-only completed-job download; no inference, retries or remote execution."""
import argparse
import hashlib
import json
import re
from tools.deploy.daytona_fs import _client
from tools.eval.next_identity_retrieval import SANDBOX
from pathlib import Path


def download(jobs,output,run_name):
    if not re.fullmatch(r'[a-z0-9-]{1,80}',run_name):raise ValueError('run_name')
    requested=json.loads(jobs.read_text(encoding='utf-8'))
    pins={j['id']:hashlib.sha256(j['prompt'].encode()).hexdigest() for j in requested}
    if len(pins)!=len(requested):raise ValueError('duplicate_jobs')
    raw=_client().get(SANDBOX).fs.download_file('/home/daytona/traffic-rag/incoming/'+run_name+'-results.json')
    data=json.loads(raw);rows=data['results']
    if len(rows)!=len(pins) or {r['id'] for r in rows}!=set(pins):raise ValueError('jobs_not_complete')
    if any(r['prompt_sha256']!=pins[r['id']] for r in rows):raise ValueError('prompt_drift')
    if (data['provider'],data['model'],data['max_output_tokens'],data['timeout_seconds'])!=('antigravity','gemini-3.7-flash-medium',3072,60):raise ValueError('policy_drift')
    if output.exists():
        if output.read_bytes()!=raw:raise ValueError('output_drift')
    else:
        with output.open('xb') as f:f.write(raw)
    return {'complete_jobs':len(rows),'download_only':True,'new_provider_calls':0}


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--jobs',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--run-name',required=True);a=p.parse_args()
    try:print(json.dumps(download(a.jobs,a.output,a.run_name)))
    except Exception:
        print(json.dumps({'download_failed':True}));raise SystemExit(1)
