import hashlib,json
from pathlib import Path
from tools.data import question_pool_coverage_execution_v3_2 as v32
p=Path('reports/question-pool-semantic-review-v1/coverage-ledger-authoring-sonnet-module-v3'); raw=p/'raw'; budget_root=Path('reports/question-pool-semantic-review-v1')
job=json.loads((p/'worker-job-call442-tests-patch.json').read_text(encoding='utf-8')); prompt=json.dumps(job,ensure_ascii=False,separators=(',',':')); policy=json.loads((raw/'budget.json').read_text(encoding='utf-8'))
receipts=[json.loads(x.read_text(encoding='utf-8')) for x in budget_root.rglob('*.request.json')]; reserve=len(prompt.encode())+8024; prior=sum(x['reservation'] for x in receipts)
pre={'call':'411','model':'ag/claude-sonnet-4-6','prior_request_count':len(receipts),'prior_reserved_tokens':prior,'new_reservation':reserve,'projected_request_count':len(receipts)+1,'projected_reserved_tokens':prior+reserve,'request_limit':policy['request_limit'],'token_reservation_limit':policy['token_reservation_limit'],'prompt_sha256':hashlib.sha256(prompt.encode()).hexdigest(),'job_sha256':hashlib.sha256((p/'worker-job-call442-tests-patch.json').read_bytes()).hexdigest(),'source_sha256':hashlib.sha256((p/'proposal-working.py').read_bytes()).hexdigest()}
if pre['projected_request_count']>pre['request_limit'] or pre['projected_reserved_tokens']>pre['token_reservation_limit']: raise RuntimeError('STOP_BUDGET_PREFLIGHT')
(p/'preflight-call442.json').write_text(json.dumps(pre,indent=2),encoding='utf-8')
client=v32.BoundedClient(raw,'ag/claude-sonnet-4-6',send=lambda txt,name:v32._post_router(raw,txt,name,model='ag/claude-sonnet-4-6',timeout_seconds=90),budget_root=budget_root,policy={k:policy[k] for k in ('request_limit','token_reservation_limit','authorization')})
with v32.provider_lock(budget_root): result,name=client.request(prompt)
rp=raw/(name+'.request.json'); ap=raw/(name+'.json'); wp=raw/(name+'.wire.json')
s={'request_id':name,'result':result,'request_sha256':hashlib.sha256(rp.read_bytes()).hexdigest(),'raw_sha256':hashlib.sha256(ap.read_bytes()).hexdigest(),'wire_sha256':hashlib.sha256(wp.read_bytes()).hexdigest() if wp.exists() else None,'request_count_after':len(list(budget_root.rglob('*.request.json'))),'reservation_after':sum(json.loads(x.read_text(encoding='utf-8'))['reservation'] for x in budget_root.rglob('*.request.json'))}
(p/'call442-summary.json').write_text(json.dumps(s,indent=2),encoding='utf-8'); print(json.dumps(s,ensure_ascii=False))


