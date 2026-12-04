"""Separate one-attempt truncated-JSON recovery. First-pass artifacts stay immutable."""
import argparse
import json
from pathlib import Path
from tools.eval.proposition_shadow import read,sha,write,records,valid_result
from tools.eval import evidence_bound_candidate as candidate
from traffic_rag.runtime import evidence_bound_answer as bound
from traffic_rag.runtime import answer_completeness as completeness
from traffic_rag.runtime import proposition_review as support
from tools.eval.final_grounded_shadow import partition
from traffic_rag.runtime.legal_candidate_verifier import verify_claim_aware_answer
from tools.eval.final_grounded_score import score_rows
from tools.eval.run_source_aware_benchmark_daytona import files
from traffic_eval.gold_v2.core import load_cases

ROOT=Path('reports/answer-evidence-v1/recovery-v1')


def prepare():
    candidate.verify()
    if ROOT.exists():raise ValueError('immutable_run_exists')
    errors=read(candidate.ROOT/'errors.json')
    jobs={j['id']:j for j in read(candidate.ROOT/'generation-jobs.json')}
    results={r['id']:r for r in read(candidate.ROOT/'generation-results.json')['results']}
    if len(errors)!=2:raise ValueError('bounded_two_case_canary')
    selected=[]
    for e in errors:
        r=results[e['id']];response=r.get('response',{})
        if not r['ok'] or set(response)!={'answer','citations'} or not response['answer'].lstrip().startswith('```json') or response['answer'].rstrip().endswith('```'):
            raise ValueError('not_observed_incomplete_json')
        selected.append(jobs[e['id']])
    ROOT.mkdir(parents=True)
    write(ROOT,'generation-jobs.json',selected)
    paths=[candidate.ROOT/n for n in ('report.json','errors.json','generation-jobs.json','generation-results.json')]
    write(ROOT,'manifest.json',{'shadow_only':True,'promoted':False,'max_attempts':6,'max_recovery_per_case':1,
        'generation_max_output_tokens':6144,'review_max_output_tokens':3072,'same_prompts_sources_model':True,
        'first_pass_score_unchanged':True,'no_gold_recovery_selection':True,
        'pins':{str(p):sha(p) for p in paths+[ROOT/'generation-jobs.json',Path(__file__),Path(bound.__file__)]}})
    return {'new_generation_jobs':2,'max_attempts':6,'first_pass_unchanged':True}


def verify():
    candidate.verify()
    if any(sha(Path(p))!=h for p,h in read(ROOT/'manifest.json')['pins'].items()):raise ValueError('recovery_input_drift')


def review_prepare():
    verify()
    jobs={j['id']:j['prompt'] for j in read(ROOT/'generation-jobs.json')}
    raw=records(ROOT,'generation-results.json',jobs)
    cases={c['id']:c for c in read(candidate.ROOT/'contracts.json')};ledgers=read(candidate.ROOT/'ledgers.json')
    drafts,units,reviews,errors={},{},[],[]
    for cid,prompt in jobs.items():
        c=cases[cid]
        try:
            u=bound.validate_answer(valid_result(raw.get(cid,{}),prompt),c['question'],c['trusted_context'],c['admitted_chunks'],ledgers[cid])
            units[cid]=u;d={k:u[k] for k in ('answer','citations')};d['generation_disposition_advisory']=candidate.disposition(u['units']);drafts[cid]=d
            reviews.extend([{'id':'support::'+cid,'prompt':support.review_prompt(c['question'],d['answer'],d['citations'],c['admitted_chunks'],partition(d['answer']))},
                {'id':'complete::'+cid,'prompt':completeness.review_prompt(c['question'],c['trusted_context'],d['answer'],d['citations'],c['admitted_chunks'],ledgers[cid])}])
        except (ValueError,KeyError,TypeError):errors.append({'id':cid,'error':'recovery_contract_failed'})
    for n,v in (('drafts.json',drafts),('units.json',units),('review-jobs.json',reviews),('errors.json',errors)):write(ROOT,n,v)
    write(ROOT,'review-manifest.json',{'pins':{str(ROOT/n):sha(ROOT/n) for n in ('drafts.json','units.json','review-jobs.json','errors.json','generation-results.json')}})
    return {'valid_recovered_drafts':len(drafts),'review_jobs':len(reviews),'errors':len(errors)}


def report():
    verify()
    if any(sha(Path(p))!=h for p,h in read(ROOT/'review-manifest.json')['pins'].items()):raise ValueError('recovery_review_drift')
    jobs={j['id']:j['prompt'] for j in read(ROOT/'review-jobs.json')};raw=records(ROOT,'review-results.json',jobs)
    report=read(candidate.ROOT/'report.json');rows=report['rows'];drafts=read(ROOT/'drafts.json')
    cases={c['id']:c for c in read(candidate.ROOT/'contracts.json')};ledgers=read(candidate.ROOT/'ledgers.json')
    for row in rows:
        cid=row['id']
        if cid not in drafts:continue
        d=drafts[cid];c=cases[cid];row.update(draft=d,generated=True,recovery_attempts=1)
        row['hard_verifier']=verify_claim_aware_answer(query=c['question'],answer=d['answer'],citations=d['citations'],admitted_chunks=c['admitted_chunks'])
        for stage in ('support','complete'):
            try:
                payload=valid_result(raw.get(stage+'::'+cid,{}),jobs[stage+'::'+cid])
                if stage=='support':
                    row['support']=support.validate_review(payload,d['answer'],d['citations'],c['admitted_chunks'],partition(d['answer']));row['support_evaluated']=True
                else:
                    row['completeness']=completeness.validate_review(payload,c['question'],c['trusted_context'],d['answer'],d['citations'],c['admitted_chunks'],ledgers[cid]);row['completeness_evaluated']=True
            except (ValueError,KeyError,TypeError):row[stage+'_error']='recovery_review_failed'
    new_attempts=sum(len(read(ROOT/n)['results']) for n in ('generation-results.json','review-results.json'))
    if new_attempts>6:raise ValueError('recovery_budget')
    gold=[files()['dev.yaml'],files()['validation.yaml']]
    request=read(Path('reports/source-aware-retrieval-next-v1/source-aware-request.json'))
    if any(sha(p)!=request['input_pins'][n] for p,n in zip(gold,('dev.yaml','validation.yaml'),strict=True)):raise ValueError('matched_gold_drift')
    score=score_rows(rows,load_cases(gold))
    result={'shadow_only':True,'promoted':False,'serving_changes':0,'first_pass_unchanged':True,'new_attempts':new_attempts,
        'all_candidate_attempts':report['provider_attempts']+new_attempts,'rows':rows,
        'result_pins':{str(ROOT/n):sha(ROOT/n) for n in ('generation-results.json','review-results.json')},
        'completeness_valid':sum(r['completeness_evaluated'] for r in rows),
        'complete_advisory':sum(r.get('completeness',{}).get('complete_advisory',False) for r in rows)}
    write(ROOT,'report.json',result);write(ROOT,'matched-gold-score.json',score)
    return {'new_attempts':new_attempts,'all_candidate_attempts':result['all_candidate_attempts'],
        'score':{k:v for k,v in score.items() if k!='rows'}}


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('stage',choices=('prepare','review-prepare','report'));a=p.parse_args()
    print(json.dumps({'prepare':prepare,'review-prepare':review_prepare,'report':report}[a.stage]()))
