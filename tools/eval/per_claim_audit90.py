"""Frozen sentence-level source audit on unchanged90; model votes advisory only."""
import argparse
import json
from collections import Counter
from pathlib import Path
from traffic_rag.runtime import conservative_claim_partition as splitter
from traffic_rag.runtime import proposition_review as review
from tools.eval.proposition_shadow import read,sha,write,records,valid_result
from tools.eval.per_claim_calibration import CONTRACTS,REPORT

ROOT=Path('reports/per-claim-evidence-v1/audit90')
CONTROL=Path('reports/per-claim-evidence-v1/deterministic/report.json')


def prepare():
    if ROOT.exists():raise ValueError('immutable_run_exists')
    control=read(CONTROL)
    if control.get('calibration_gate_passed') is not True:raise ValueError('calibration_failed')
    cases={c['id']:c for c in read(CONTRACTS)};rows=read(REPORT)['rows']
    if len(cases)!=90 or len(rows)!=90:raise ValueError('scope')
    parts={};jobs=[]
    for row in rows:
        cid=row['id'];c=cases[cid];d=row['draft']
        parts[cid]=splitter.partition(d['answer'])
        jobs.append({'id':cid,'prompt':review.review_prompt(c['question'],d['answer'],d['citations'],c['admitted_chunks'],parts[cid])})
    if len({j['id'] for j in jobs})!=90:raise ValueError('duplicate_case')
    ROOT.mkdir(parents=True)
    write(ROOT,'partitions.json',parts);write(ROOT,'review-jobs.json',jobs)
    paths=[CONTRACTS,REPORT,CONTROL,Path(__file__),Path(splitter.__file__),Path(review.__file__),
           ROOT.parent/'AUDIT90_PROTOCOL.md',ROOT/'partitions.json',ROOT/'review-jobs.json']
    write(ROOT,'manifest.json',{'shadow_only':True,'promoted':False,'calls_max':90,'retries':0,
        'gold_in_prompts':False,'pins':{str(p):sha(p) for p in paths}})
    return {'review_jobs':len(jobs),'unchanged_answers':90,'new_generation_calls':0}


def report():
    manifest=read(ROOT/'manifest.json')
    if any(sha(Path(p))!=h for p,h in manifest['pins'].items()):raise ValueError('frozen_input_drift')
    jobs={j['id']:j['prompt'] for j in read(ROOT/'review-jobs.json')}
    raw=records(ROOT,'review-results.json',jobs);parts=read(ROOT/'partitions.json')
    cases={c['id']:c for c in read(CONTRACTS)};rows=[];counter=Counter()
    for previous in read(REPORT)['rows']:
        cid=previous['id'];c=cases[cid];d=previous['draft']
        row={'id':cid,'evaluated':False,'guard_verdict':previous['hard_verifier']['verdict'],
             'original_issue_codes':[i['code'] for i in previous['hard_verifier']['issues']],
             'diagnosis':'unresolved','may_override_guard':False}
        try:
            result=review.validate_review(valid_result(raw.get(cid,{}),jobs[cid]),
                    d['answer'],d['citations'],c['admitted_chunks'],parts[cid])
            row.update(evaluated=True,review=result)
            counter.update(x['status'] for x in result['checks'])
            row['requires_independent_source_review']=not result['supported_advisory'] or row['guard_verdict']!='passed'
        except (ValueError,KeyError,TypeError):row['error']='provider_or_contract_unknown'
        rows.append(row)
    result={'shadow_only':True,'promoted':False,'may_override_guard':False,
        'answers_and_citations_unchanged':True,'total':90,'provider_attempts':len(raw),
        'review_valid':sum(r['evaluated'] for r in rows),
        'supported_advisory':sum(r.get('review',{}).get('supported_advisory',False) for r in rows),
        'guard_rejected_but_support_vote_positive':sum(r['guard_verdict']!='passed' and r.get('review',{}).get('supported_advisory',False) for r in rows),
        'guard_passed_but_support_vote_nonpositive':sum(r['evaluated'] and r['guard_verdict']=='passed' and not r['review']['supported_advisory'] for r in rows),
        'claim_vote_status_counts':dict(counter),'semantic_certification':False,
        'results_sha256':sha(ROOT/'review-results.json'),'rows':rows}
    write(ROOT,'report.json',result)
    return {k:v for k,v in result.items() if k not in ('rows','results_sha256')}


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('stage',choices=('prepare','report'))
    print(json.dumps({'prepare':prepare,'report':report}[p.parse_args().stage]()))
