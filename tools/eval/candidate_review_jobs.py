"""Split independent public review tracks; merge exact attempted records, no inference."""
import argparse
import hashlib
import json
from pathlib import Path
from tools.eval.evidence_bound_candidate import ROOT,verify
from tools.eval.proposition_shadow import read,sha,write


def prepare():
    verify()
    jobs=read(ROOT/'review-jobs.json')
    paths=[]
    for stage in ('support','complete'):
        part=[j for j in jobs if j['id'].startswith(stage+'::')]
        if len(part)>90:raise ValueError('review_budget')
        name=stage+'-jobs.json';write(ROOT,name,part);paths.append(ROOT/name)
    write(ROOT,'review-split-manifest.json',{'parent_sha256':sha(ROOT/'review-jobs.json'),
        'code_sha256':sha(Path(__file__)),'parts':{str(p):sha(p) for p in paths},
        'provider_calls':0,'max_simultaneous_review_workers':2,'extra_attempts':0})
    return {'review_jobs':len(jobs),'tracks':2,'extra_attempts':0}


def merge():
    verify();m=read(ROOT/'review-split-manifest.json')
    if sha(ROOT/'review-jobs.json')!=m['parent_sha256'] or sha(Path(__file__))!=m['code_sha256'] or any(sha(Path(p))!=h for p,h in m['parts'].items()):raise ValueError('split_input_drift')
    jobs=read(ROOT/'review-jobs.json');expected={j['id']:hashlib.sha256(j['prompt'].encode()).hexdigest() for j in jobs}
    by_id={};meta=None;paths=[]
    for stage in ('support','complete'):
        p=ROOT/(stage+'-results.json');data=read(p);paths.append(p)
        policy={k:v for k,v in data.items() if k!='results'}
        if (data['provider'],data['model'],data['max_output_tokens'],data['timeout_seconds'])!=('antigravity','gemini-3.7-flash-medium',3072,60):raise ValueError('provider_policy')
        if meta is not None and policy!=meta:raise ValueError('track_policy_mismatch')
        meta=policy
        intended={j['id'] for j in read(ROOT/(stage+'-jobs.json'))}
        if len(data['results'])!=len(intended) or {r['id'] for r in data['results']}!=intended:raise ValueError('partial_or_duplicate_results')
        for row in data['results']:
            if row['id'] in by_id or row['prompt_sha256']!=expected[row['id']]:raise ValueError('result_identity')
            by_id[row['id']]=row
    if set(by_id)!=set(expected):raise ValueError('review_denominator')
    write(ROOT,'review-results.json',{**meta,'results':[by_id[j['id']] for j in jobs]})
    write(ROOT,'review-merge-manifest.json',{'raw_parts':{str(p):sha(p) for p in paths},
        'merged_sha256':sha(ROOT/'review-results.json'),'code_sha256':sha(Path(__file__)),
        'attempts':len(by_id),'provider_calls':0,'result_text_rewritten':False})
    return {'merged':len(by_id),'new_provider_calls':0}


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('stage',choices=('prepare','merge'));a=p.parse_args()
    print(json.dumps(prepare() if a.stage=='prepare' else merge()))
