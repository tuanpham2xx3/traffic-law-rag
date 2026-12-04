"""Create-only query-only aspect experiment; provider execution lives elsewhere."""
import argparse
from dataclasses import asdict
import json
from pathlib import Path

from traffic_eval.gold_v2.core import load_cases
from traffic_rag.runtime import query_aspects as adapter
from tools.eval.proposition_shadow import read, sha, write, valid_result

ROOT=Path('reports/multi-intent-allocation-v1/extraction')
GOLD=Path('reports/final-acceptance-next-v1/gold')
PROTOCOL=Path('reports/multi-intent-allocation-v1/PROTOCOL.md')


def prepare(root=ROOT):
    if root.exists():raise ValueError('immutable_run_exists')
    cases=load_cases([GOLD/'dev.yaml',GOLD/'validation.yaml'])
    if len(cases)!=90 or len({c['id'] for c in cases})!=90:raise ValueError('wrong_case_inventory')
    inputs=[{k:c[k] for k in ('id','question')}|{'as_of_date':c.get('as_of_date')} for c in cases]
    jobs=[{'id':c['id'],'prompt':adapter.prompt(c['question'])} for c in inputs]
    sentinel={inputs[i]['id'] for i in range(0,90,9)}
    root.mkdir(parents=True,exist_ok=False)
    write(root,'inputs.json',inputs)
    write(root,'jobs.json',jobs)
    write(root,'sentinel-jobs.json',[j for j in jobs if j['id'] in sentinel])
    write(root,'remaining-jobs.json',[j for j in jobs if j['id'] not in sentinel])
    write(root,'manifest.json',{'provider_budget':90,'retries':0,'sentinel_ids':sorted(sentinel),
        'pins':{n:sha(root/n) for n in ('inputs.json','jobs.json','sentinel-jobs.json','remaining-jobs.json')},
        'code_pins':{str(p):sha(p) for p in (Path(__file__),Path(adapter.__file__),PROTOCOL)},
        'input_pins':{str(GOLD/n):sha(GOLD/n) for n in ('dev.yaml','validation.yaml')}})
    return {'planned':90,'sentinel_jobs':10,'remaining_jobs':80}


def frozen(root):
    manifest=read(root/'manifest.json')
    for k in ('code_pins','input_pins'):
        if any(sha(Path(p))!=h for p,h in manifest[k].items()):raise ValueError('source_pin_drift')
    if any(sha(root/n)!=h for n,h in manifest['pins'].items()):raise ValueError('job_pin_drift')
    return manifest


def evaluate(root=ROOT,sentinel_only=False):
    manifest=frozen(root)
    inputs=read(root/'inputs.json');jobs={j['id']:j['prompt'] for j in read(root/'jobs.json')}
    selected=set(manifest['sentinel_ids']) if sentinel_only else set(jobs)
    names=['sentinel-results.json']+([] if sentinel_only else ['remaining-results.json'])
    results={}
    for n in names:
        for row in read(root/n)['results']:
            if row['id'] in results or row['id'] not in selected:raise ValueError('duplicate_or_unknown_provider_record')
            results[row['id']]=row
    rows=[]
    for c in inputs:
        if c['id'] not in selected:continue
        try:
            value=valid_result(results.get(c['id'],{}),jobs[c['id']])
            plan=adapter.validate(value,c['question'])
            provider_ok=True
        except (ValueError,KeyError,TypeError):
            plan=adapter.validate(None,c['question']);provider_ok=False
        rows.append({**c,'plan':asdict(plan),'search_queries':list(adapter.search_queries(plan)),
                     'provider_ok':provider_ok,'fallback_original':plan.fallback_original})
    valid=sum(not r['fallback_original'] for r in rows)
    report={'planned_queries':len(selected),'provider_attempts_observed':len(results),'valid':valid,
            'fallback_original':len(rows)-valid,'retries':0,'sentinel_gate_pass':valid>=8 if sentinel_only else None,
            'semantic_coverage_verified':False,'rows':rows}
    write(root,'sentinel-report.json' if sentinel_only else 'plans.json',report)
    return {k:v for k,v in report.items() if k!='rows'}


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('stage',choices=['prepare','sentinel','report'])
    a=p.parse_args()
    print(json.dumps(prepare() if a.stage=='prepare' else evaluate(sentinel_only=a.stage=='sentinel')))


if __name__=='__main__':main()
