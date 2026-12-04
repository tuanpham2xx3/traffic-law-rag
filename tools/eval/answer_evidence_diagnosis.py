"""Label-free full90 obligation diagnosis using frozen K drafts, create-only outputs."""
import argparse
import json
from pathlib import Path
from collections import Counter
from tools.eval.proposition_shadow import read, sha, write, records, valid_result
from tools.eval.final_grounded_shadow import verify as verify_baseline
from traffic_rag.runtime import answer_completeness as contract

ROOT = Path('reports/answer-evidence-v1/diagnosis')
BASE = Path('reports/source-aware-grounded90-v1')
PLAN = Path('reports/answer-evidence-v1/PLAN.md')
CODE = [Path(__file__), Path(contract.__file__), Path('traffic_rag/runtime/proposition_review.py'),
        Path('tools/eval/proposition_shadow.py')]


def verify():
    m = read(ROOT/'manifest.json')
    for group in ('inputs', 'code', 'outputs'):
        if any(sha(Path(p)) != h for p,h in m[group].items()): raise ValueError('frozen_input_drift')


def prepare():
    if ROOT.exists(): raise ValueError('immutable_run_exists')
    verify_baseline(BASE)
    baseline = read(BASE/'report.json')
    if any(sha(BASE/n) != h for n,h in baseline['provider_output_pins'].items()): raise ValueError('baseline_result_drift')
    cases = read(BASE/'contracts.json')
    if len(cases) != 90 or len({c['id'] for c in cases}) != 90: raise ValueError('full90_contract')
    jobs = [{'id': c['id'], 'prompt': contract.extraction_prompt(c['question'],c['trusted_context'])} for c in cases]
    ROOT.mkdir(parents=True)
    write(ROOT,'contracts.json',cases)
    write(ROOT,'extract-jobs.json',jobs)
    paths = [BASE/'contracts.json', BASE/'drafts.json', BASE/'report.json', PLAN]
    write(ROOT,'manifest.json',{'shadow_only': True, 'promoted': False, 'maximum_attempts': 179,
        'retries':0, 'expected_cases':90, 'no_gold_inputs':True, 'no_draft_or_sources_in_extraction':True,
        'inputs':{str(p):sha(p) for p in paths}, 'code':{str(p):sha(p) for p in CODE},
        'outputs':{str(ROOT/n):sha(ROOT/n) for n in ('contracts.json','extract-jobs.json')}})
    return {'extract_jobs':90, 'provider_calls':0}


def review_prepare():
    verify()
    names = ('ledgers.json','extract-errors.json','review-jobs.json','review-manifest.json')
    if any((ROOT/n).exists() for n in names): raise ValueError('immutable_output_exists')
    jobs = {j['id']:j['prompt'] for j in read(ROOT/'extract-jobs.json')}
    raw = records(ROOT,'extract-results.json',jobs)
    drafts = read(BASE/'drafts.json')
    ledgers,errors,review_jobs = {},[],[]
    for c in read(ROOT/'contracts.json'):
        cid = c['id']
        try:
            ledger = contract.validate_obligations(valid_result(raw.get(cid,{}),jobs[cid]),c['question'],c['trusted_context'])
            ledgers[cid] = ledger
        except (ValueError,KeyError,TypeError):
            errors.append({'id':cid,'stage':'extraction','error':'provider_or_contract'})
            continue
        if cid not in drafts:
            errors.append({'id':cid,'stage':'baseline_draft','error':'baseline_contract_failed'})
            continue
        d = drafts[cid]
        review_jobs.append({'id':cid,'prompt':contract.review_prompt(c['question'],c['trusted_context'],
            d['answer'],d['citations'],c['admitted_chunks'],ledger)})
    if len(review_jobs)>89: raise ValueError('review_budget')
    for n,v in (('ledgers.json',ledgers),('extract-errors.json',errors),('review-jobs.json',review_jobs)): write(ROOT,n,v)
    write(ROOT,'review-manifest.json',{'pins':{str(ROOT/n):sha(ROOT/n) for n in names[:-1]+('extract-results.json',)}})
    return {'ledgers':len(ledgers),'review_jobs':len(review_jobs),'errors':len(errors)}


def report():
    verify()
    if (ROOT/'report.json').exists(): raise ValueError('immutable_output_exists')
    if any(sha(Path(p))!=h for p,h in read(ROOT/'review-manifest.json')['pins'].items()): raise ValueError('review_input_drift')
    jobs={j['id']:j['prompt'] for j in read(ROOT/'review-jobs.json')}
    raw=records(ROOT,'review-results.json',jobs)
    drafts,ledgers=read(BASE/'drafts.json'),read(ROOT/'ledgers.json')
    rows=[]
    for c in read(ROOT/'contracts.json'):
        cid=c['id']; row={'id':cid,'extraction_valid':cid in ledgers,'draft_valid':cid in drafts,'review_valid':False}
        if cid in jobs:
            d=drafts[cid]
            try:
                row['review']=contract.validate_review(valid_result(raw.get(cid,{}),jobs[cid]),c['question'],
                    c['trusted_context'],d['answer'],d['citations'],c['admitted_chunks'],ledgers[cid])
                row['review_valid']=True
            except (ValueError,KeyError,TypeError): row['review_error']='provider_or_contract'
        rows.append(row)
    attempts=sum(len(read(ROOT/n)['results']) for n in ('extract-results.json','review-results.json'))
    if attempts>179: raise ValueError('attempt_budget')
    result={'total':90,'shadow_only':True,'promoted':False,'extraction_completeness_verified':False,
        'model_votes_are_advisory':True,'serving_changes':0,'provider_attempts':attempts,
        'valid_ledgers':len(ledgers),'valid_reviews':sum(r['review_valid'] for r in rows),
        'complete_advisory':sum(r.get('review',{}).get('complete_advisory',False) for r in rows),
        'status_counts':dict(Counter(c['status'] for r in rows for c in r.get('review',{}).get('checks',[]))),
        'stage_errors':read(ROOT/'extract-errors.json'),'rows':rows,
        'result_pins':{str(ROOT/n):sha(ROOT/n) for n in ('extract-results.json','review-results.json')}}
    write(ROOT,'report.json',result)
    return {k:v for k,v in result.items() if k not in ('rows','result_pins','stage_errors')}


if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('stage',choices=('prepare','review-prepare','report'))
    args=p.parse_args(); print(json.dumps({'prepare':prepare,'review-prepare':review_prepare,'report':report}[args.stage]()))
