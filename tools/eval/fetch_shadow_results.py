"""Read-only progress/recovery for an isolated job file; never calls provider."""
import argparse
import hashlib
import json
import re
from pathlib import Path
from tools.deploy.daytona_fs import _client


def check(data, jobs):
    expected = {j['id']: hashlib.sha256(j['prompt'].encode('utf-8')).hexdigest() for j in jobs}
    if len(expected)!=len(jobs): raise ValueError('duplicate_jobs')
    if (data.get('provider')!='antigravity' or data.get('model')!='gemini-3.7-flash-medium'
            or data.get('max_output_tokens')!=3072 or data.get('timeout_seconds')!=60):
        raise ValueError('provider_policy_drift')
    rows=data['results']
    if not isinstance(rows,list): raise ValueError('results_schema')
    seen=set()
    for r in rows:
        if (r['id'] in seen or r['id'] not in expected or type(r['ok']) is not bool
                or r['prompt_sha256']!=expected[r['id']]): raise ValueError('result_identity')
        seen.add(r['id'])
    return {'completed':len(rows),'total':len(jobs),'complete':seen==set(expected),
            'transport_ok':sum(r['ok'] for r in rows),'new_provider_calls':0}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--sandbox',required=True);p.add_argument('--run-name',required=True)
    p.add_argument('--jobs',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    args=p.parse_args()
    if not re.fullmatch(r'[a-z0-9-]{1,80}',args.run_name):raise ValueError('run_name')
    raw=_client().get(args.sandbox).fs.download_file('/home/daytona/traffic-rag/incoming/'+args.run_name+'-results.json')
    data=json.loads(raw);jobs=json.loads(args.jobs.read_text(encoding='utf-8'))
    status=check(data,jobs)
    if status['complete']:
        if args.output.exists():
            if args.output.read_bytes()!=raw:raise ValueError('local_output_drift')
        else:
            args.output.parent.mkdir(parents=True,exist_ok=True)
            with args.output.open('xb') as f:f.write(raw)
    print(json.dumps(status))


if __name__=='__main__':
    try:main()
    except Exception:
        print(json.dumps({'ok':False,'error_class':'shadow_fetch_failed'}))
        raise SystemExit(1)
