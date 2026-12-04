import hashlib,json,time
from pathlib import Path
from tools.data import question_pool_coverage_execution_v3_2 as v32
base=Path('reports/question-pool-semantic-review-v1/coverage-ledger-authoring-sonnet-module-v3'); raw=base/'raw'; budget_root=Path('reports/question-pool-semantic-review-v1')
job=json.loads((base/'worker-job-call403.json').read_text(encoding='utf-8')); prompt=json.dumps(job,ensure_ascii=False,separators=(',',':'))
policy=json.loads((raw/'budget.json').read_text(encoding='utf-8'))
receipts=[json.loads(p.read_text(encoding='utf-8')) for p in budget_root.rglob('*.request.json')]
reservation=len(prompt.encode())+8024
pre={'call':'403','model':'ag/claude-sonnet-4-6','prior_request_count':len(receipts),'prior_reserved_tokens':sum(x['reservation'] for x in receipts),'new_reservation':reservation,'projected_request_count':len(receipts)+1,'projected_reserved_tokens':sum(x['reservation'] for x in receipts)+reservation,'request_limit':policy['request_limit'],'token_reservation_limit':policy['token_reservation_limit'],'prompt_sha256':hashlib.sha256(prompt.encode()).hexdigest(),'job_sha256':hashlib.sha256((base/'worker-job-call403.json').read_bytes()).hexdigest(),'source_sha256':hashlib.sha256((base/'proposal-working.py').read_bytes()).hexdigest(),'purpose':'single function correction after root review; no package semantic use'}
if pre['projected_request_count']>pre['request_limit'] or pre['projected_reserved_tokens']>pre['token_reservation_limit']: raise RuntimeError('STOP_BUDGET_PREFLIGHT')
(base/'preflight-call403.json').write_text(json.dumps(pre,indent=2),encoding='utf-8')
client=v32.BoundedClient(raw,'ag/claude-sonnet-4-6',send=lambda txt,name:v32._post_router(raw,txt,name,model='ag/claude-sonnet-4-6',timeout_seconds=90),budget_root=budget_root,policy={k:policy[k] for k in ('request_limit','token_reservation_limit','authorization')})
with v32.provider_lock(budget_root):
    result,name=client.request(prompt)
wire=raw/(name+'.wire.json'); rawfile=raw/(name+'.json'); req=raw/(name+'.request.json')
summary={'request_id':name,'result':result,'request_sha256':hashlib.sha256(req.read_bytes()).hexdigest(),'raw_sha256':hashlib.sha256(rawfile.read_bytes()).hexdigest(),'wire_sha256':hashlib.sha256(wire.read_bytes()).hexdigest() if wire.exists() else None,'request_count_after':len(list(budget_root.rglob('*.request.json'))),'reservation_after':sum(json.loads(x.read_text(encoding='utf-8'))['reservation'] for x in budget_root.rglob('*.request.json'))}
(base/'call403-summary.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
print(json.dumps(summary,ensure_ascii=False))
