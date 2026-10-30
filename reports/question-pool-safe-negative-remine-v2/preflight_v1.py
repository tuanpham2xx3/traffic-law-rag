import importlib.util,json
from pathlib import Path
from tools.data.question_pool_coverage_execution_v3_2 import provider_lock
ROOT=Path('.').resolve(); V1=ROOT/'reports/question-pool-safe-negative-remine-v1'; OUT=ROOT/'reports/question-pool-safe-negative-remine-v2'; B=ROOT/'reports/question-pool-semantic-review-v1'; RAW=B/'safe-negative-remine-v3'/'raw'
spec=importlib.util.spec_from_file_location('run6',V1/'continue_run_v6.py'); m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
old={p['id']:p for p in map(json.loads,(V1/'review-packets.jsonl').read_text(encoding='utf8').splitlines())}
fresh=[p for p in map(json.loads,(OUT/'candidate-packets-v1.jsonl').read_text(encoding='utf8').splitlines())]
fresh_by_id={p['id']:p for p in fresh}
targets=[('s500_0454','s500_0454::source-safe-remine::1','s500_0454::source-safe-remine-v2::0','s500_0454::source-safe-remine-v2::1'),('s500_0458','s500_0458::source-safe-remine::0','s500_0458::source-safe-remine-v2::0','s500_0458::source-safe-remine-v2::1'),('coverage_ed5e74e476b02bd8',None,'coverage_ed5e74e476b02bd8::source-safe-remine-v2::0','coverage_ed5e74e476b02bd8::source-safe-remine-v2::1'),('wave-b-09',None,'wave-b-09::source-safe-remine-v2::0','wave-b-09::source-safe-remine-v2::1'),('wave-b-10',None,'wave-b-10::source-safe-remine-v2::0','wave-b-10::source-safe-remine-v2::1')]
from tokenizers import Tokenizer
g=m.load_source_gate(ROOT); tok=Tokenizer.from_file(str(m.TOK)); tok.enable_truncation(max_length=384,strategy='longest_first')
schedule=[]
for qid,retry_id,primary_id,fallback_id in targets:
    primary=old[retry_id] if retry_id else fresh_by_id[primary_id]
    fallback=fresh_by_id[fallback_id]
    for p in (primary,fallback): m.source_recheck(g,tok,p)
    assert primary['query_id']==qid and fallback['query_id']==qid
    schedule.append({'query_id':qid,'primary':primary,'fallback':fallback,'primary_type':'retry' if retry_id else 'new-candidate'})
attempts=[]
for entry in schedule:
    for slot in ('primary','fallback'):
        p=entry[slot]; pt=m.prompt([p])
        attempts.append({'query_id':entry['query_id'],'slot':slot,'candidate_id':p['id'],'candidate_chunk_id':p['candidate_chunk_id'],'prompt_sha256':m.sha(pt.encode()),'prompt_bytes':len(pt.encode()),'reservation':len(pt.encode())+8024,'packet_sha256':m.sha(json.dumps(p,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode())})
cfg=m.load_config(); assert cfg['timeout_seconds']<=90
with provider_lock(B):
    req=[json.loads(x.read_text(encoding='utf8')) for x in B.rglob('*.request.json')]
    count=len(req); reserved=sum(x.get('reservation',0) for x in req)
    added=sum(x['reservation'] for x in attempts)
    pre={'schema':'question-pool-safe-negative-remine-v2-preflight-v1','scope':'two single-candidate api581 retries plus three new distinct-chunk candidates; five distinct-chunk fallbacks budgeted and sent only when primary is not strict negative','current_request_count':count,'current_reserved_tokens':reserved,'max_planned_calls':len(attempts),'planned_reservations':added,'projected_request_count':count+len(attempts),'projected_reserved_tokens':reserved+added,'request_limit':600,'reservation_limit':15000000,'fits':count+len(attempts)<=600 and reserved+added<=15000000,'route_config':cfg,'attempts':attempts,'target_query_ids':[e['query_id'] for e in schedule],'root_final_audit_sha256':m.fh(V1/'root-final-audit-v2.json'),'candidate_mining_audit_sha256':m.fh(OUT/'candidate-mining-audit-v1.json'),'candidate_packets_sha256':m.fh(OUT/'candidate-packets-v1.jsonl'),'old_review_packets_sha256':m.fh(V1/'review-packets.jsonl'),'old_results_sha256':m.fh(V1/'results-v2.jsonl'),'sourcegate_module_sha256':m.fh(ROOT/'tools/data/question_pool_admission_guard.py'),'route_v2_sha256':m.fh(ROOT/'tools/data/question_pool_worker_route_v2.py'),'train_admitted':False}
    assert pre['fits']
    m.save(OUT/'preflight-v1.json',pre)
print(json.dumps({k:v for k,v in pre.items() if k!='attempts'},ensure_ascii=False))
