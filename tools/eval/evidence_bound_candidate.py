"""Frozen K / obligation-bound candidate. No labels in generation or review jobs."""
import argparse
import json
from pathlib import Path
from collections import Counter
from tools.eval.proposition_shadow import read,sha,write,records,valid_result
from tools.eval import answer_evidence_diagnosis as diagnosis
from traffic_rag.runtime import evidence_bound_answer as bound
from traffic_rag.runtime import answer_completeness as completeness
from traffic_rag.runtime import proposition_review as support
from traffic_rag.runtime.legal_candidate_verifier import verify_claim_aware_answer
from tools.eval.final_grounded_shadow import partition
from tools.eval.final_grounded_score import score_rows
from traffic_eval.gold_v2.core import load_cases
from tools.eval.run_source_aware_benchmark_daytona import files

ROOT=Path('reports/answer-evidence-v1/candidate')
CODE=[Path(__file__),Path(bound.__file__),Path(completeness.__file__),Path(support.__file__),
      Path('tools/eval/final_grounded_score.py'),Path('tools/eval/final_grounded_shadow.py')]


def disposition(units):
    statuses={u['status'] for u in units}
    if statuses<={'limitation'}:return 'unsupported_source'
    if statuses & {'limitation','partial'}:return 'partial'
    return 'answer'


def verify():
    m=read(ROOT/'manifest.json')
    if any(sha(Path(p))!=h for group in ('inputs','code','outputs') for p,h in m[group].items()):raise ValueError('frozen_candidate_drift')


def prepare():
    if ROOT.exists():raise ValueError('immutable_run_exists')
    diagnosis.verify()
    r=read(diagnosis.ROOT/'report.json')
    if r['total']!=90 or r['promoted'] is not False:raise ValueError('diagnosis_scope')
    if any(sha(Path(p))!=h for p,h in r['result_pins'].items()):raise ValueError('diagnosis_output_drift')
    cases=read(diagnosis.ROOT/'contracts.json');ledgers=read(diagnosis.ROOT/'ledgers.json')
    jobs=[{'id':c['id'],'prompt':bound.generation_prompt(c['question'],c['trusted_context'],c['admitted_chunks'],ledgers[c['id']])} for c in cases if c['id'] in ledgers]
    ROOT.mkdir(parents=True)
    write(ROOT,'contracts.json',cases);write(ROOT,'ledgers.json',ledgers);write(ROOT,'generation-jobs.json',jobs)
    paths=[diagnosis.ROOT/n for n in ('report.json','contracts.json','ledgers.json')]+[Path('reports/answer-evidence-v1/PLAN.md'),Path('reports/answer-evidence-v1/CANDIDATE_PROTOCOL.md')]
    write(ROOT,'manifest.json',{'shadow_only':True,'promoted':False,'cases':90,'provider_budget':270,
        'retries':0,'repairs':0,'generation_source_arm':'candidate_k','gold_in_prompts':False,
        'inputs':{str(p):sha(p) for p in paths},'code':{str(p):sha(p) for p in CODE},
        'outputs':{str(ROOT/n):sha(ROOT/n) for n in ('contracts.json','ledgers.json','generation-jobs.json')}})
    return {'generation_jobs':len(jobs),'denominator':90}


def review_prepare():
    verify()
    names=('drafts.json','units.json','errors.json','review-jobs.json','review-manifest.json')
    if any((ROOT/n).exists() for n in names):raise ValueError('immutable_output_exists')
    jobs={j['id']:j['prompt'] for j in read(ROOT/'generation-jobs.json')}
    raw=records(ROOT,'generation-results.json',jobs);ledgers=read(ROOT/'ledgers.json')
    drafts,units,errors,reviews={},{},[],[]
    for c in read(ROOT/'contracts.json'):
        cid=c['id']
        try:
            checked=bound.validate_answer(valid_result(raw.get(cid,{}),jobs[cid]),c['question'],c['trusted_context'],c['admitted_chunks'],ledgers[cid])
            units[cid]=checked
            d={k:checked[k] for k in ('answer','citations')};d['generation_disposition_advisory']=disposition(checked['units']);drafts[cid]=d
            reviews.append({'id':'support::'+cid,'prompt':support.review_prompt(c['question'],d['answer'],d['citations'],c['admitted_chunks'],partition(d['answer']))})
            reviews.append({'id':'complete::'+cid,'prompt':completeness.review_prompt(c['question'],c['trusted_context'],d['answer'],d['citations'],c['admitted_chunks'],ledgers[cid])})
        except (ValueError,KeyError,TypeError):errors.append({'id':cid,'error':'generation_or_contract'})
    for n,v in (('drafts.json',drafts),('units.json',units),('errors.json',errors),('review-jobs.json',reviews)):write(ROOT,n,v)
    write(ROOT,'review-manifest.json',{'pins':{str(ROOT/n):sha(ROOT/n) for n in names[:-1]+('generation-results.json',)}})
    return {'drafts':len(drafts),'review_jobs':len(reviews),'generation_errors':len(errors)}


def report():
    verify()
    if any((ROOT/n).exists() for n in ('report.json','matched-gold-score.json')):raise ValueError('immutable_output_exists')
    if any(sha(Path(p))!=h for p,h in read(ROOT/'review-manifest.json')['pins'].items()):raise ValueError('candidate_review_drift')
    jobs={j['id']:j['prompt'] for j in read(ROOT/'review-jobs.json')};raw=records(ROOT,'review-results.json',jobs)
    drafts,ledgers=read(ROOT/'drafts.json'),read(ROOT/'ledgers.json');rows=[]
    for c in read(ROOT/'contracts.json'):
        cid=c['id'];row={'id':cid,'generated':cid in drafts,'support_evaluated':False,'completeness_evaluated':False}
        if cid in drafts:
            d=drafts[cid];row['draft']=d
            row['hard_verifier']=verify_claim_aware_answer(query=c['question'],answer=d['answer'],citations=d['citations'],admitted_chunks=c['admitted_chunks'])
            for stage in ('support','complete'):
                job_id=stage+'::'+cid
                try:
                    payload=valid_result(raw.get(job_id,{}),jobs[job_id])
                    if stage=='support':
                        row['support']=support.validate_review(payload,d['answer'],d['citations'],c['admitted_chunks'],partition(d['answer']));row['support_evaluated']=True
                    else:
                        row['completeness']=completeness.validate_review(payload,c['question'],c['trusted_context'],d['answer'],d['citations'],c['admitted_chunks'],ledgers[cid]);row['completeness_evaluated']=True
                except (ValueError,KeyError,TypeError):row[stage+'_error']='provider_or_contract'
        rows.append(row)
    attempts=sum(len(read(ROOT/n)['results']) for n in ('generation-results.json','review-results.json'))
    if attempts>270:raise ValueError('candidate_attempt_budget')
    report={'shadow_only':True,'promoted':False,'serving_changes':0,'provider_attempts':attempts,'total':90,
        'generated':len(drafts),'support_valid':sum(r['support_evaluated'] for r in rows),
        'completeness_valid':sum(r['completeness_evaluated'] for r in rows),
        'complete_advisory':sum(r.get('completeness',{}).get('complete_advisory',False) for r in rows),
        'semantic_entailment_certified':False,'rows':rows,
        'result_pins':{str(ROOT/n):sha(ROOT/n) for n in ('generation-results.json','review-results.json')}}
    write(ROOT,'report.json',report)
    gold=[files()['dev.yaml'],files()['validation.yaml']]
    request=read(Path('reports/source-aware-retrieval-next-v1/source-aware-request.json'))
    if any(sha(p)!=request['input_pins'][n] for p,n in zip(gold,('dev.yaml','validation.yaml'),strict=True)):raise ValueError('matched_gold_drift')
    score=score_rows(rows,load_cases(gold));score['independent_obligation_review_valid']=report['completeness_valid']
    score['intent_extraction_complete_verified']=False
    score['evaluator_pins']={str(p):sha(p) for p in gold+[ROOT/'report.json',Path('traffic_eval/gold_v2/core.py')]}
    write(ROOT,'matched-gold-score.json',score)
    return {'report':{k:v for k,v in report.items() if k not in ('rows','result_pins')},
            'score':{k:v for k,v in score.items() if k not in ('rows','evaluator_pins')}}


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('stage',choices=('prepare','review-prepare','report'));args=p.parse_args()
    print(json.dumps({'prepare':prepare,'review-prepare':review_prepare,'report':report}[args.stage]()))
