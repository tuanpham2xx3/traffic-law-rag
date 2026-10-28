"""Single bounded advisory protocol critique through the actual local router."""
import hashlib
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parent
REPO=ROOT.parents[2]
sys.path.insert(0,str(REPO))
from tools.data import pilot_synthetic_questions as api


def write(name,value):
    p=ROOT/name
    if p.exists():raise FileExistsError('immutable_artifact_exists:'+str(p))
    p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf8')


def main():
    if (ROOT/'budget.json').exists():raise FileExistsError('review_already_started')
    model='ag/gemini-3.8-flash-high'
    budget={'request_limit':1,'reported_token_limit':20000,'timeout_seconds':180,
            'max_output_tokens':7000,'model':model,'retries':0,'scope':'protocol_advisory_only'}
    facts={'canonical_families':507,'explicit_gold_families':142,
           'old_groups':{'train':124,'validation':21,'test':21},
           'v3_family_dispositions':{'gold_blocked':408,'quarantine':76,'train':18,'validation':2,'test':3},
           'default_max_queries_per_article':6,'default_query_bound':108,
           'minimum_distinct_coverage_units':350,'target_training_queries':550,
           'table_groups':41,'train_table_groups':0,
           'verified_constraints':['No explicit Gold/heldout family may enter train positive or negative.',
               'Original/amendment relationships and exact/near duplicate controls must be retained.',
               'Document-level amendment and table-to-all-article/generic-document closures are intentionally conservative.',
               'LLM judges produce Silver only; raw response and provenance mandatory.',
               'No evidence supplied that production model trained on conflicting samples; do not claim model contamination.']}
    prompt='''Critique this research dataset protocol, using supplied facts only. User wants broad balanced 550 training questions with at least 350 distinct semantic coverage units. Analyze whether document-level amendment transitive closure is overly strict for measuring reranker generalization, versus proposition/semantic dependency closure. Distinguish old frozen benchmark from a NEW independently source-heldout validation/test set. Never recommend using explicit Gold/heldout families as train, releasing sources just to reach quota, silently changing old editions, or declaring model contamination. If current constraints are mathematically infeasible, say so. Propose bounded alternatives with measurable validation gates, leakage controls, pros/cons, and which policy decision changes. No sources or split are changed by this advisory call. Do not imply any alternative is already authorized or proven. Return JSON {"assessment":{"current_policy_feasible":false,"reason":"...","uncertainties":["..."]},"options":[{"id":"...","proposal":"...","policy_changes":["..."],"must_preserve":["..."],"validation_gates":["..."],"risks":["..."],"bounded_experiment":"..."}],"recommended_next":"...","advisory_only":true}. Facts:\n'''+json.dumps(facts,ensure_ascii=False)
    reservation=len(prompt.encode('utf8'))+7000
    if reservation>20000:raise RuntimeError('STOP_BUDGET_PROMPT_RESERVATION')
    write('budget.json',budget)
    write('facts.json',facts)
    digest=hashlib.sha256(prompt.encode()).hexdigest()
    name='api-protocol-'+digest[:20]
    write('raw/'+name+'.request.json',{'model':model,'prompt':prompt,'prompt_sha256':digest,
        'state':'reserved_before_send','token_reservation_proxy':reservation})
    api.ROOT=ROOT/'raw';api.MODEL=model
    result=api.call(prompt,name,timeout_seconds=180)
    errors=[]
    if result.get('ok'):
        payload=result.get('response')
        if not isinstance(payload,dict):errors.append('invalid_payload')
        else:
            if payload.get('advisory_only') is not True:errors.append('invalid_advisory_boolean')
            if not isinstance(payload.get('assessment'),dict):errors.append('missing_assessment')
            elif type(payload['assessment'].get('current_policy_feasible')) is not bool:errors.append('invalid_feasibility_boolean')
            if not isinstance(payload.get('options'),list) or not payload['options']:errors.append('missing_options')
    else:errors.append('provider_request_failed')
    write('summary.json',{'gate':'SILVER_PROTOCOL_ADVISORY' if not errors else 'STOP_NOT_MET_PROTOCOL_REVIEW',
        'errors':errors,'model':model,'usage':result.get('usage',{}),'requests':1,
        'seconds':result.get('seconds'),'raw':'raw/'+name+'.json',
        'source_or_split_modified':False,'promotion_allowed':False,
        'reported_token_budget_exceeded':result.get('usage',{}).get('total_tokens',0)>20000,
        'limitations':['LLM protocol advice has not been validated experimentally.',
            'Only one call; no independent judge or legal review is claimed.']})
    write('manifest.json',{'code_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        'outputs':{p.relative_to(ROOT).as_posix():hashlib.sha256(p.read_bytes()).hexdigest()
                   for p in sorted(ROOT.rglob('*')) if p.is_file() and p.name!='run_review.py'}})


if __name__=='__main__':main()
