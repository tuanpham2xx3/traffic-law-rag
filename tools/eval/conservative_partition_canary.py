"""Separate one-stage support canary; frozen controls and no label-bearing jobs."""
import argparse
import json
from pathlib import Path
from traffic_rag.runtime import conservative_claim_partition as splitter
from traffic_rag.runtime import proposition_review as review
from tools.eval.proposition_shadow import read,sha,write,records,valid_result

ROOT=Path('reports/per-claim-evidence-v1/deterministic')
FIXTURE=Path('reports/per-claim-evidence-v1/controls.json')
CODE=[Path(__file__),Path(splitter.__file__),Path(review.__file__)]


def prepare():
    if ROOT.exists():raise ValueError('immutable_run_exists')
    cases=read(FIXTURE)['cases'];jobs=[];parts={}
    for c in cases:
        parts[c['id']]=splitter.partition(c['draft'])
        jobs.append({'id':c['id'],'prompt':review.review_prompt(c['question'],c['draft'],c['cited_ids'],c['admitted_chunks'],parts[c['id']])})
    ROOT.mkdir(parents=True)
    write(ROOT,'partitions.json',parts);write(ROOT,'review-jobs.json',jobs)
    paths=CODE+[FIXTURE,ROOT/'partitions.json',ROOT/'review-jobs.json',
                ROOT.parent/'DETERMINISTIC_PROTOCOL.md']
    write(ROOT,'manifest.json',{'promoted':False,'shadow_only':True,'calls_max':16,
        'retries':0,'labelled_holdout':False,'pins':{str(p):sha(p) for p in paths}})
    return {'review_jobs':len(jobs),'new_extraction_calls':0}


def report():
    manifest=read(ROOT/'manifest.json')
    if any(sha(Path(p))!=h for p,h in manifest['pins'].items()):raise ValueError('frozen_input_drift')
    jobs={j['id']:j['prompt'] for j in read(ROOT/'review-jobs.json')}
    raw=records(ROOT,'review-results.json',jobs);parts=read(ROOT/'partitions.json');rows=[]
    for c in read(FIXTURE)['cases']:
        row={'id':c['id'],'expected_supported':c['expected_supported'],'evaluated':False,'matched':False}
        try:
            result=review.validate_review(valid_result(raw.get(c['id'],{}),jobs[c['id']]),
                c['draft'],c['cited_ids'],c['admitted_chunks'],parts[c['id']])
            row.update(evaluated=True,review=result,matched=result['supported_advisory']==c['expected_supported'])
        except (ValueError,KeyError,TypeError):row['error']='provider_or_contract_unknown'
        rows.append(row)
    result={'promoted':False,'shadow_only':True,'population_accuracy':False,
        'total':len(rows),'evaluated':sum(r['evaluated'] for r in rows),
        'matched':sum(r['matched'] for r in rows),
        'false_accepts':sum(r['evaluated'] and not r['expected_supported'] and r['review']['supported_advisory'] for r in rows),
        'provider_attempts':len(raw),'rows':rows,'results_sha256':sha(ROOT/'review-results.json')}
    result['calibration_gate_passed']=result['evaluated']==result['total']==result['matched'] and result['false_accepts']==0
    write(ROOT,'report.json',result)
    return {k:v for k,v in result.items() if k not in ('rows','results_sha256')}


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('stage',choices=('prepare','report'))
    print(json.dumps({'prepare':prepare,'report':report}[p.parse_args().stage]()))
