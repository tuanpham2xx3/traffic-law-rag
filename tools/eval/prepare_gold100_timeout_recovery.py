"""Reserve one create-only author timeout recovery, preserving first failure."""
import argparse
import json
import re
from pathlib import Path

ROOT=Path('reports/production-candidate-20261010/P4/draft-v2')

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--draft-dir',type=Path,default=ROOT)
    parser.add_argument('--job-id',action='append')
    parser.add_argument('--output-name',default='timeout-recovery-v1')
    args=parser.parse_args();root=args.draft_dir
    if not re.fullmatch(r'timeout-recovery-[A-Za-z0-9_-]+',args.output_name):
        raise ValueError('invalid_output_name')
    out=root/args.output_name
    if out.exists():raise FileExistsError('immutable_recovery_output')
    failed=json.loads((root/'author-local-38-high-results.json').read_text(encoding='utf-8'))['results']
    if len({r['id'] for r in failed})!=len(failed):raise ValueError('duplicate_original_job_id')
    eligible={r['id'] for r in failed if not r['ok'] and r.get('error_class')=='TimeoutError'}
    jobs=json.loads((root/'author-jobs.json').read_text(encoding='utf-8'))
    known={job['id'] for job in jobs}
    if len(known)!=len(jobs):raise ValueError('duplicate_author_job_id')
    requested=set(args.job_id) if args.job_id is not None else eligible
    if requested-known:raise ValueError('unknown_requested_job')
    if requested-eligible:raise ValueError('requested_job_not_timeout')
    retried=set()
    for directory in root.glob('timeout-recovery-*'):
        if not directory.is_dir():continue
        for path in directory.glob('*.json'):
            payload=json.loads(path.read_text(encoding='utf-8'))
            rows=payload if isinstance(payload,list) else payload.get('results',[])
            if isinstance(rows,list):
                retried.update(r['id'] for r in rows if isinstance(r,dict) and 'id' in r)
    if requested&retried:raise ValueError('transport_retry_already_reserved')
    fallback=root/'author-fallback-results.json'
    if fallback.exists():
        done={r['id'] for r in json.loads(fallback.read_text(encoding='utf-8'))['results'] if r.get('ok') is True}
        if requested&done:raise ValueError('requested_job_already_recovered')
    selected=[job for job in jobs if job['id'] in requested]
    if not selected:raise ValueError('no_timeout_jobs')
    out.mkdir(exist_ok=False)
    with (out/'author-jobs.json').open('x',encoding='utf-8') as f:json.dump(selected,f,ensure_ascii=False,indent=2)
    print(json.dumps({'timeout_jobs':len(selected),'retry_limit':1,'first_errors_preserved':True}))

if __name__=='__main__':main()
