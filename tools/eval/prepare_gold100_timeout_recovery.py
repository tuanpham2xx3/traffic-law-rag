"""Reserve one create-only author timeout recovery, preserving first failure."""
import json
from pathlib import Path

ROOT=Path('reports/production-candidate-20261010/P4/draft-v2')

def main():
    failed=json.loads((ROOT/'author-local-38-high-results.json').read_text(encoding='utf-8'))['results']
    eligible={r['id'] for r in failed if not r['ok'] and r.get('error_class')=='TimeoutError'}
    jobs=json.loads((ROOT/'author-jobs.json').read_text(encoding='utf-8'))
    selected=[job for job in jobs if job['id'] in eligible]
    if not selected:raise ValueError('no_timeout_jobs')
    out=ROOT/'timeout-recovery-v1';out.mkdir(exist_ok=False)
    with (out/'author-jobs.json').open('x',encoding='utf-8') as f:json.dump(selected,f,ensure_ascii=False,indent=2)
    print(json.dumps({'timeout_jobs':len(selected),'retry_limit':1,'first_errors_preserved':True}))

if __name__=='__main__':main()
