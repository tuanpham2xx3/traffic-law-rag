"""Generic explicit two-job6144 canary runner, no raw remote output/secrets."""
import argparse
import re
from pathlib import Path
from tools.deploy.daytona_fs import _client
from tools.eval.proposition_shadow import read


def main():
    p=argparse.ArgumentParser();p.add_argument('--sandbox',required=True);p.add_argument('--jobs',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True);p.add_argument('--run-name',required=True)
    a=p.parse_args()
    if not re.fullmatch(r'[a-z0-9-]{1,80}',a.run_name) or a.output.exists() or len(read(a.jobs))!=2:
        raise ValueError('explicit_two_job_create_only')
    box=_client().get(a.sandbox)
    root='/home/daytona/traffic-rag/incoming/'+a.run_name
    if box.process.exec('mkdir '+root,timeout=30).exit_code!=0: raise ValueError('remote_run_exists')
    box.fs.upload_file(str(a.jobs.resolve(strict=True)),root+'/jobs.json')
    box.fs.upload_file(str(Path('tools/eval/budgeted_shadow_worker.py').resolve()),root+'/worker.py')
    command="bash -c 'set -e; set -a; source /home/daytona/traffic-rag/secrets/runtime-antigravity.env; set +a; export PYTHONDONTWRITEBYTECODE=1; export PYTHONPATH=/home/daytona/traffic-rag/app/current; exec /home/daytona/traffic-rag/venv/bin/python -B "+root+'/worker.py --jobs '+root+'/jobs.json --output '+root+"/results.json'"
    result=box.process.exec(command,timeout=300)
    raw=box.fs.download_file(root+'/results.json')
    a.output.parent.mkdir(parents=True,exist_ok=True)
    with a.output.open('xb') as f: f.write(raw)
    print({'downloaded':True,'additional_attempt_limit':2,'max_output_tokens':6144,'serving_changes':0})
    if result.exit_code!=0: raise ValueError('worker_unknown')


if __name__=='__main__':
    try:main()
    except Exception:
        print({'ok':False,'error_class':'isolated_budget_transport_failed'});raise SystemExit(1)
