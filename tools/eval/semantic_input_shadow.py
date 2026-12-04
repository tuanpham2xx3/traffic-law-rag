"""Create-only semantic search proposal and advisory scope-review jobs."""
from dataclasses import asdict
import argparse
import json
from pathlib import Path

from traffic_rag.runtime import semantic_query_proposals as adapter
from traffic_eval.gold_v2.core import load_cases
from tools.eval.proposition_shadow import read,write,sha,valid_result

ROOT=Path('reports/semantic-input-allocation-v1')
GOLD=Path('reports/final-acceptance-next-v1/gold')


def frozen():
    m=read(ROOT/'input-manifest.json')
    for group in ('code_pins','input_pins'):
        if any(sha(Path(p))!=h for p,h in m[group].items()):raise ValueError('frozen_source_drift')


def record_map(name,jobs):
    records=read(ROOT/name)['results'];by_id={r['id']:r for r in records}
    if len(by_id)!=len(records) or set(by_id)-set(jobs):raise ValueError('duplicate_or_unknown_provider_record')
    return by_id


def controls_prepare():
    if (ROOT/'input-manifest.json').exists():raise ValueError('immutable_run_exists')
    cases=read(ROOT/'scope-controls.json')['cases']
    if len(cases)!=24 or len({c['id'] for c in cases})!=24 or sum(c['expected_consistent'] is True for c in cases)!=12:
        raise ValueError('control_inventory')
    jobs=[{'id':c['id'],'prompt':adapter.review_prompt(c['question'],c['proposal'])} for c in cases]
    write(ROOT,'control-jobs.json',jobs)
    paths=[ROOT/'scope-controls.json',ROOT/'control-jobs.json',GOLD/'dev.yaml',GOLD/'validation.yaml']
    write(ROOT,'input-manifest.json',{'max_attempts':204,'retries':0,
      'code_pins':{str(p):sha(p) for p in (Path(__file__),Path(adapter.__file__),
        Path('traffic_rag/runtime/query_aspects.py'),ROOT/'PROTOCOL.md')},
      'input_pins':{str(p):sha(p) for p in paths}})
    return {'planned_controls':24,'max_attempts':204}


def controls_report():
    frozen();jobs={j['id']:j['prompt'] for j in read(ROOT/'control-jobs.json')}
    records=record_map('control-results.json',jobs);rows=[]
    for c in read(ROOT/'scope-controls.json')['cases']:
        try:payload=valid_result(records.get(c['id'],{}),jobs[c['id']])
        except (ValueError,KeyError,TypeError):payload=None
        checked=adapter.validate_review(payload,c['question'],c['proposal'])
        valid=checked.diagnostic is not adapter.Diagnostic.REVIEW
        rows.append({'id':c['id'],'expected':c['expected_consistent'],'contract_valid':valid,
                     'consistent':checked.consistent,'reasons':list(checked.reasons)})
    false_accept=sum(r['contract_valid'] and r['consistent'] and not r['expected'] for r in rows)
    positive=sum(r['contract_valid'] and r['consistent'] and r['expected'] for r in rows)
    report={'planned':24,'observed_attempts':len(records),'valid_contracts':sum(r['contract_valid'] for r in rows),
      'negative_false_accepts':false_accept,'positive_accepted':positive,
      'gate_pass':all(r['contract_valid'] for r in rows) and false_accept==0 and positive>=10,'rows':rows}
    write(ROOT,'control-report.json',report)
    return {k:v for k,v in report.items() if k!='rows'}


def proposals_prepare():
    frozen()
    if not read(ROOT/'control-report.json')['gate_pass']:raise ValueError('scope_control_gate_failed')
    cases=load_cases([GOLD/'dev.yaml',GOLD/'validation.yaml'])
    inputs=[{'id':c['id'],'question':c['question'],'as_of_date':c.get('as_of_date')} for c in cases]
    if len(inputs)!=90 or len({c['id'] for c in inputs})!=90:raise ValueError('query_inventory')
    write(ROOT,'inputs.json',inputs)
    write(ROOT,'proposal-jobs.json',[{'id':c['id'],'prompt':adapter.prompt(c['question'])} for c in inputs])
    write(ROOT,'proposal-manifest.json',{'pins':{n:sha(ROOT/n) for n in ('control-report.json','inputs.json','proposal-jobs.json')}})
    return {'proposal_jobs':90}


def reviews_prepare():
    frozen();m=read(ROOT/'proposal-manifest.json')
    if any(sha(ROOT/n)!=h for n,h in m['pins'].items()):raise ValueError('proposal_input_drift')
    jobs={j['id']:j['prompt'] for j in read(ROOT/'proposal-jobs.json')};records=record_map('proposal-results.json',jobs)
    proposals=[];reviews=[]
    for c in read(ROOT/'inputs.json'):
        try:raw=valid_result(records.get(c['id'],{}),jobs[c['id']])
        except (ValueError,KeyError,TypeError):raw=None
        checked=adapter.validate(raw,c['question'])
        proposals.append({**c,'raw_proposal':raw,'plan':asdict(checked),'deterministic_fallback':checked.fallback_original})
        if not checked.fallback_original:reviews.append({'id':c['id'],'prompt':adapter.review_prompt(c['question'],raw)})
    write(ROOT,'proposals.json',proposals);write(ROOT,'review-jobs.json',reviews)
    write(ROOT,'review-manifest.json',{'pins':{n:sha(ROOT/n) for n in ('proposal-results.json','proposals.json','review-jobs.json')}})
    return {'review_jobs':len(reviews),'deterministic_fallbacks':90-len(reviews)}


def report():
    frozen();m=read(ROOT/'review-manifest.json')
    if any(sha(ROOT/n)!=h for n,h in m['pins'].items()):raise ValueError('review_input_drift')
    jobs={j['id']:j['prompt'] for j in read(ROOT/'review-jobs.json')};records=record_map('review-results.json',jobs)
    rows=[]
    for c in read(ROOT/'proposals.json'):
        plan=adapter.validate(c['raw_proposal'],c['question']);review=None
        if c['id'] in jobs:
            try:payload=valid_result(records.get(c['id'],{}),jobs[c['id']])
            except (ValueError,KeyError,TypeError):payload=None
            review=adapter.validate_review(payload,c['question'],c['raw_proposal'])
        queries=list(adapter.search_queries(plan,review))
        rows.append({k:c[k] for k in ('id','question','as_of_date')}|{'plan':asdict(plan),
          'raw_proposal':c['raw_proposal'],'review':asdict(review) if review else None,
          'search_queries':queries,'fallback_original':len(queries)==1})
    report={'planned_queries':90,'semantic_equivalence_verified':False,'retries':0,
      'advisory_accepted':sum(bool(r['review'] and r['review']['consistent'] is True) for r in rows),
      'fallback_original':sum(r['fallback_original'] for r in rows),'rows':rows}
    write(ROOT,'plans.json',report)
    return {k:v for k,v in report.items() if k!='rows'}


def main():
    stages={'controls-prepare':controls_prepare,'controls-report':controls_report,
      'proposals-prepare':proposals_prepare,'reviews-prepare':reviews_prepare,'report':report}
    p=argparse.ArgumentParser();p.add_argument('stage',choices=stages);a=p.parse_args()
    print(json.dumps(stages[a.stage]()))


if __name__=='__main__':main()
