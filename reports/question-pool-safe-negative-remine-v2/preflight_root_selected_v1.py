import importlib.util,json
from pathlib import Path
from tools.data.question_pool_coverage_execution_v3_2 import provider_lock
ROOT=Path('.').resolve();V1=ROOT/'reports/question-pool-safe-negative-remine-v1';OUT=ROOT/'reports/question-pool-safe-negative-remine-v2';B=ROOT/'reports/question-pool-semantic-review-v1';RAW=B/'safe-negative-remine-v3'/'raw'
spec=importlib.util.spec_from_file_location('run6',V1/'continue_run_v6.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
packets=[json.loads(x) for x in (OUT/'root-selected-candidate-packets-v1.jsonl').read_text(encoding='utf8').splitlines()]
assert [p['id'] for p in packets]==['coverage_ed5e74e476b02bd8::source-safe-remine-v2::2','wave-b-09::source-safe-remine-v2::2','wave-b-10::source-safe-remine-v2::2']
from tokenizers import Tokenizer
g=m.load_source_gate(ROOT);tok=Tokenizer.from_file(str(m.TOK));tok.enable_truncation(max_length=384,strategy='longest_first')
for p in packets:m.source_recheck(g,tok,p)
prompts=[m.prompt([p]) for p in packets];reservations=[len(x.encode())+8024 for x in prompts];cfg=m.load_config();assert cfg['timeout_seconds']<=90
with provider_lock(B):
    req=[json.loads(x.read_text(encoding='utf8')) for x in B.rglob('*.request.json')];count=len(req);reserved=sum(x.get('reservation',0) for x in req);hashes={x.get('prompt_sha256') for x in req}
    assert not(hashes&{m.sha(x.encode()) for x in prompts})
    api592=RAW/'api-592-39cbd58f5619a40d.request.json'
    pre={'schema':'safe-negative-remine-v2-root-selected-preflight-v1','candidate_ids':[p['id'] for p in packets],'chunk_ids':[p['candidate_chunk_id'] for p in packets],'current_request_count':count,'current_reserved_tokens':reserved,'planned_calls':3,'planned_reserved_tokens':sum(reservations),'projected_request_count':count+3,'projected_reserved_tokens':reserved+sum(reservations),'request_limit':600,'reservation_limit':15000000,'fits':count+3<=600 and reserved+sum(reservations)<=15000000,'prompt_hashes':[m.sha(x.encode()) for x in prompts],'prompt_reservations':reservations,'route_config':cfg,'api592_request_only_unknown_sha256':m.fh(api592),'api592_request_only_reservation':json.loads(api592.read_text(encoding='utf8'))['reservation'],'root_candidate_audit_sha256':m.fh(OUT/'root-selected-candidate-audit-v1.json'),'candidate_packets_sha256':m.fh(OUT/'root-selected-candidate-packets-v1.jsonl'),'previous_attempts_sha256':m.fh(OUT/'attempts-v1.jsonl'),'previous_preflight_sha256':m.fh(OUT/'preflight-two-primaries-v1.json'),'root_final_audit_sha256':m.fh(V1/'root-final-audit-v2.json'),'train_admitted':False}
    assert pre['fits'];m.save(OUT/'preflight-root-selected-v1.json',pre)
print(json.dumps({k:v for k,v in pre.items() if k not in ('prompt_hashes','prompt_reservations')},ensure_ascii=False))
