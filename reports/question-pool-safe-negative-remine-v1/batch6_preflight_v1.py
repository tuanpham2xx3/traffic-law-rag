import importlib.util, json
from pathlib import Path
from tools.data.question_pool_coverage_execution_v3_2 import provider_lock

ROOT=Path('.').resolve(); OUT=ROOT/'reports/question-pool-safe-negative-remine-v1'
B=ROOT/'reports/question-pool-semantic-review-v1'; RAW=B/'safe-negative-remine-v3'/'raw'
spec=importlib.util.spec_from_file_location('run6',OUT/'continue_run_v6.py')
m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
packets=[json.loads(x) for x in (OUT/'review-packets.jsonl').read_text(encoding='utf8').splitlines()]
records=[json.loads(x) for x in (OUT/'results-v2.jsonl').read_text(encoding='utf8').splitlines()]
done={cid for r in records for cid in r.get('candidate_ids',[])}
ids=['wave-b-11::source-safe-remine::0','wave-b-12::source-safe-remine::0']
batch=[p for p in packets if p['id'] in ids]
assert [p['id'] for p in batch]==ids and not (set(ids)&done)
from tokenizers import Tokenizer
g=m.load_source_gate(ROOT); tok=Tokenizer.from_file(str(m.TOK)); tok.enable_truncation(max_length=384,strategy='longest_first')
for p in batch: m.source_recheck(g,tok,p)
pt=m.prompt(batch)
future_ids={'s500_0454::source-safe-remine::1','s500_0458::source-safe-remine::0'}
future_packets=[p for p in packets if p['id'] in future_ids]
assert len(future_packets)==2
current=[{'candidate_ids':ids,'prompt_sha256':m.sha(pt.encode()),'prompt_bytes':len(pt.encode()),'reservation':len(pt.encode())+8024}]
future=[{'candidate_id':p['id'],'prompt_sha256':m.sha(m.prompt([p]).encode()),'prompt_bytes':len(m.prompt([p]).encode()),'reservation':len(m.prompt([p]).encode())+8024} for p in future_packets]
cfg=m.load_config(); assert cfg['timeout_seconds']<=90
with provider_lock(B):
    req=[json.loads(x.read_text(encoding='utf8')) for x in B.rglob('*.request.json')]
    count=len(req); reserved=sum(x.get('reservation',0) for x in req)
    planned=sum(x['reservation'] for x in current+future); calls=1+len(future)
    pre={'schema':'question-pool-safe-negative-remine-batch6-preflight-v1','scope':'only untouched wave-b-11 and wave-b-12; api581 retry packets projected but not sent','current_request_count':count,'current_reserved_tokens':reserved,'planned_calls_including_future_api581_retries':calls,'planned_reserved_tokens_including_future_api581_retries':planned,'projected_request_count':count+calls,'projected_reserved_tokens':reserved+planned,'request_limit':600,'reservation_limit':15000000,'fits':count+calls<=600 and reserved+planned<=15000000,'route_config':cfg,'prompt_hashes':current,'future_single_retry_prompts':future,'input_hashes':{'runner':m.fh(OUT/'continue_run_v6.py'),'results':m.fh(OUT/'results-v2.jsonl'),'checkpoint':m.fh(OUT/'checkpoint-v2.json'),'api586_raw':m.fh(RAW/'api-586-cf3e65b507fbf7ce.json'),'api587_recovery':m.fh(OUT/'api587-smaller-retry-recovery-v1.json'),'sourcegate':m.fh(ROOT/'tools/data/question_pool_admission_guard.py'),'route_v2':m.fh(ROOT/'tools/data/question_pool_worker_route_v2.py'),'checkpoint_module':m.fh(ROOT/'tools/data/question_pool_negative_checkpoint.py')},'candidate_ids':ids,'api586_timeout_ids_unlabeled':['wave-b-09::source-safe-remine::0','wave-b-10::source-safe-remine::0'],'api587_partial_id':'wave-b-09::source-safe-remine::0','train_admitted':False}
    assert pre['fits']
    m.save(OUT/'preflight-batch6-v1.json',pre)
print(json.dumps({k:v for k,v in pre.items() if k not in ('prompt_hashes','future_single_retry_prompts','input_hashes')},ensure_ascii=False))
