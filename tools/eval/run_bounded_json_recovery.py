"""Explicit isolated two-call budget canary. Never forwards raw SDK output."""
import json
from pathlib import Path
from tools.deploy.daytona_fs import _client
from tools.eval.next_identity_retrieval import SANDBOX
from tools.eval.bounded_json_recovery import ROOT,verify
from tools.eval.proposition_shadow import sha,write


def main():
    verify();jobs=ROOT/'generation-jobs.json';worker=Path('tools/eval/budgeted_shadow_worker.py')
    if (ROOT/'generation-results.json').exists():raise ValueError('immutable_output')
    root='/home/daytona/traffic-rag/incoming/evidence-bound-json-recovery-v1';box=_client().get(SANDBOX)
    response=box.process.exec('mkdir '+root,timeout=30)
    if response.exit_code!=0:raise ValueError('remote_run_exists')
    box.fs.upload_file(str(jobs.resolve()),root+'/jobs.json');box.fs.upload_file(str(worker.resolve()),root+'/worker.py')
    write(ROOT,'request.json',{'remote_root':root,'worker_sha256':sha(worker),'jobs_sha256':sha(jobs),'max_attempts':2,'retries':0,'serving_changes':0})
    command="bash -c 'set -e; set -a; source /home/daytona/traffic-rag/secrets/runtime-antigravity.env; set +a; export PYTHONPATH=/home/daytona/traffic-rag/app/current; exec /home/daytona/traffic-rag/venv/bin/python -B "+root+'/worker.py --jobs '+root+'/jobs.json --output '+root+"/results.json'"
    r=box.process.exec(command,timeout=300)
    if r.exit_code!=0:raise ValueError('worker_failed')
    with (ROOT/'generation-results.json').open('xb') as f:f.write(box.fs.download_file(root+'/results.json'))
    print(json.dumps({'downloaded':True,'attempt_limit':2,'serving_changes':0}))


if __name__=='__main__':
    try:main()
    except Exception:
        print(json.dumps({'recovery_transport_failed':True}));raise SystemExit(1)
