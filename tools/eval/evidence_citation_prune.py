"""Label-free unused-annotation audit with unchanged hard-guard fallback."""
import copy
import json
from pathlib import Path
from tools.eval.proposition_shadow import read,sha,write
from tools.eval import evidence_bound_candidate as candidate
from tools.eval import bounded_json_recovery as recovery
from traffic_rag.runtime.evidence_bound_answer import validate_answer
from traffic_rag.runtime.legal_candidate_verifier import verify_claim_aware_answer
from tools.eval.final_grounded_score import score_rows
from tools.eval.run_source_aware_benchmark_daytona import files
from traffic_eval.gold_v2.core import load_cases

ROOT=Path('reports/answer-evidence-v1/citation-prune-v1')


def proposal(row,typed):
    if not row.get('generated') or row.get('hard_verifier',{}).get('verdict')!='passed':return None
    if not row.get('support_evaluated') or not row.get('completeness_evaluated'):return None
    if row.get('support',{}).get('supported_advisory') is not True or row.get('completeness',{}).get('complete_advisory') is not True:return None
    used={b['chunk_id'] for key in ('support','completeness') for check in row[key]['checks'] for b in check['bindings']}
    actual=set(row['draft']['citations'])
    if not used or not used<=actual or used==actual:return None
    payload={'units':[]}
    for unit in typed['units']:
        bindings=[{k:b[k] for k in ('chunk_id','source_quote')} for b in unit['bindings'] if b['chunk_id'] in used]
        if unit['status'] in ('answered','partial') and not bindings:return None
        payload['units'].append({k:unit[k] for k in ('obligation_id','status','text')}|{'bindings':bindings})
    return payload


def main():
    candidate.verify();recovery.verify()
    if ROOT.exists():raise ValueError('immutable_proposal_run')
    original=read(recovery.ROOT/'report.json')
    if any(sha(Path(p))!=h for p,h in original['result_pins'].items()):raise ValueError('recovery_output_drift')
    units=read(candidate.ROOT/'units.json')|read(recovery.ROOT/'units.json')
    cases={c['id']:c for c in read(candidate.ROOT/'contracts.json')};ledgers=read(candidate.ROOT/'ledgers.json')
    rows=copy.deepcopy(original['rows']);changes=[]
    for row in rows:
        cid=row['id'];payload=proposal(row,units.get(cid,{}))
        if payload is None:continue
        c=cases[cid];checked=validate_answer(payload,c['question'],c['trusted_context'],c['admitted_chunks'],ledgers[cid])
        if checked['answer']!=row['draft']['answer'] or not set(checked['citations'])<=set(row['draft']['citations']):raise ValueError('text_or_citation_expansion')
        verdict=verify_claim_aware_answer(query=c['question'],answer=checked['answer'],citations=checked['citations'],admitted_chunks=c['admitted_chunks'])
        changes.append({'id':cid,'before':row['draft']['citations'],'proposed':checked['citations'],
            'applied':verdict['verdict']=='passed','post_guard':verdict['verdict']})
        if verdict['verdict']=='passed':
            row['draft']['citations']=checked['citations'];row['hard_verifier']=verdict
    gold=[files()['dev.yaml'],files()['validation.yaml']]
    request=read(Path('reports/source-aware-retrieval-next-v1/source-aware-request.json'))
    if any(sha(p)!=request['input_pins'][n] for p,n in zip(gold,('dev.yaml','validation.yaml'),strict=True)):raise ValueError('matched_gold_drift')
    score=score_rows(rows,load_cases(gold));ROOT.mkdir(parents=True)
    paths=[recovery.ROOT/'report.json',candidate.ROOT/'units.json',recovery.ROOT/'units.json',Path(__file__),
           Path('reports/answer-evidence-v1/CITATION_PRUNE_PROTOCOL.md')]+gold
    report={'shadow_only':True,'promoted':False,'provider_calls':0,'serving_changes':0,'guard_changes':0,
        'answer_text_changes':0,'changed_citations':sum(c['applied'] for c in changes),
        'source_semantic_minimality_certified':False,'changes':changes,'rows':rows,
        'pins':{str(p):sha(p) for p in paths}}
    write(ROOT,'report.json',report);write(ROOT,'matched-gold-score.json',score)
    print(json.dumps({'changed_citations':report['changed_citations'],'score':{k:v for k,v in score.items() if k!='rows'}}))


if __name__=='__main__':main()
