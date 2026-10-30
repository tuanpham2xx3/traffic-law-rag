import hashlib,json
from pathlib import Path
from tools.data.question_pool_worker_route import load_config
from tools.data.question_pool_coverage_execution_v3_2 import provider_lock
ROOT=Path('.').resolve();OUT=ROOT/'reports/question-pool-safe-negative-remine-v1';BUDGET=ROOT/'reports/question-pool-semantic-review-v1'
INST='''Audit each Vietnamese query/candidate independently for source-relative reranker relevance. Candidate passage alone is the evidence; do not borrow support from positive quotes, metadata, facts, or outside knowledge. Different document is not automatically negative. Treat unresolved reference or missing context as uncertain. Return JSON {"verdicts":[{"id":"exact input id","support":"none|partial|full|uncertain","supported_fact_indices":[],"uncertain":false,"needs_external_context":false,"evidence_quotes":[],"reason":"specific contrast between query/facts and candidate","per_fact_support":[{"fact_index":0,"support":"none|partial|full|uncertain","quotes":[],"reason":"concrete reason"}]}]}. Exactly one verdict per input candidate, no transfers between candidates. Each required fact gets exactly one item with its zero-based integer index. For partial/full, give exact candidate passage substrings and matching supported indices. For none, zero supported facts, no quotes. If any fact uncertain, uncertain=true. Return one complete JSON object, no fence or prose.\n'''
def sha(b):return hashlib.sha256(b).hexdigest()
def packet_projection(p):
 src={'chunk_id':p['candidate_chunk_id'],'canonical_family':p['candidate_family'],'source_group_id':p['source_group_id'],'split':p['candidate_split'],'train_admitted':p['candidate_train_admitted'],'source_file_sha256':p['source_file_sha256'],'source_revision_sha256':p['source_revision_sha256'],'candidate_source_text_sha256':p['candidate_source_text_sha256']}
 return {'id':p['id'],'query_id':p['query_id'],'query':p['query'],'required_facts':p['required_facts'],'positive_fact_quotes':p.get('positive_fact_quotes',[]),'fact_revision_sha256':p['fact_revision_sha256'],'positive_packet_sha256':p['positive_packet_sha256'],'candidate_passage_visible':p['candidate_passage_visible'],'candidate_visible_sha256':p['candidate_visible_sha256'],'pair_tokens':p['pair_tokens'],'candidate_source':src}
def prompt(batch):return INST+json.dumps({'candidates':[packet_projection(p) for p in batch]},ensure_ascii=False)
packets=[json.loads(x) for x in (OUT/'packets.jsonl').read_text(encoding='utf8').splitlines()]
# Bind verbatim positive fact quotes to pinned positive packet and add them only as query/fact context.
positives={r['id']:r for r in map(json.loads,(ROOT/'reports/question-pool-semantic-review-v1/packets-v2/packets.jsonl').read_text(encoding='utf8').splitlines())}
for p in packets:p['positive_fact_quotes']=[x['quote'] for x in positives[p['query_id']]['facts']]
(OUT/'review-packets.jsonl').write_text(''.join(json.dumps(p,ensure_ascii=False)+'\n' for p in packets),encoding='utf8')
# all run batches = first query's pair, second query's pair, then pairs of remaining candidates
byq=[];current=[]
for p in packets:
 if current and current[0]['query_id']!=p['query_id']:byq.append(current);current=[]
 current.append(p)
if current:byq.append(current)
assert all(len(x) in (1,2) for x in byq)
pilot_groups=[x for x in byq if x[0]['query_id'] in {json.loads(y)['query_id'] for y in (OUT/'pilot-packets.jsonl').read_text(encoding='utf8').splitlines()}]
assert len(pilot_groups)==2 and all(len(g)==2 for g in pilot_groups)
remaining=[p for group in byq if group not in pilot_groups for p in group]
batches=pilot_groups+[remaining[i:i+2] for i in range(0,len(remaining),2)]
assert sum(len(b) for b in batches)==75 and len(batches)==38
cfg=load_config(); policy={'request_limit':600,'token_reservation_limit':15000000,'authorization':'User authorized source-safe negative re-mining; cumulative request and token reservation history retained.'}
reservations=[len(prompt(b).encode())+8024 for b in batches]
with provider_lock(BUDGET):
 req=[json.loads(p.read_text(encoding='utf8')) for p in BUDGET.rglob('*.request.json')]
 prior_count=len(req);prior_res=sum(r.get('reservation',0) for r in req)
pre={'schema':'question-pool-safe-negative-remine-preflight-v1','configuration':cfg,'request_limit':600,'token_reservation_limit':15000000,'prior_requests':prior_count,'prior_reservation':prior_res,'planned_candidates':75,'planned_requests':len(batches),'planned_reservation':sum(reservations),'projected_requests':prior_count+len(batches),'projected_reservation':prior_res+sum(reservations),'fits':prior_count+len(batches)<=600 and prior_res+sum(reservations)<=15000000,'pilot_requests':len(pilot_groups),'pilot_reservation':sum(reservations[:2]),'pilot_query_ids':[g[0]['query_id'] for g in pilot_groups],'prompt_bytes_by_request':[(r-8024) for r in reservations],'review_packets_sha256':sha((OUT/'review-packets.jsonl').read_bytes()),'train_admitted':False}
(OUT/'preflight.json').write_text(json.dumps(pre,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
print(json.dumps(pre,ensure_ascii=False))
