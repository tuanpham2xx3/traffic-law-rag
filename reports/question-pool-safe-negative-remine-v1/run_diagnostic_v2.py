import hashlib,json,socket
from pathlib import Path
from tools.data.question_pool_worker_route import load_config
from tools.data.question_pool_worker_route_v2 import make_client
from tools.data.question_pool_coverage_execution_v3_2 import provider_lock,parse_json_response
from tools.data.question_pool_negative_review import adjudicate_negative
from tools.data.question_pool_admission_guard import load_source_gate
ROOT=Path('.').resolve();OUT=ROOT/'reports/question-pool-safe-negative-remine-v1';B=ROOT/'reports/question-pool-semantic-review-v1';RAW=B/'safe-negative-remine-v2'/'raw';PRE=OUT/'retry-preflight-v2.json'
INST='''Audit each Vietnamese query/candidate independently for source-relative reranker relevance. Candidate passage alone is the evidence; do not borrow support from positive quotes, metadata, facts, or outside knowledge. Different document is not automatically negative. Treat unresolved reference or missing context as uncertain. Return JSON {"verdicts":[{"id":"exact input id","support":"none|partial|full|uncertain","supported_fact_indices":[],"uncertain":false,"needs_external_context":false,"evidence_quotes":[],"reason":"specific contrast between query/facts and candidate","per_fact_support":[{"fact_index":0,"support":"none|partial|full|uncertain","quotes":[],"reason":"concrete reason"}]}]}. Exactly one verdict per input candidate, no transfers between candidates. Each required fact gets exactly one item with its zero-based integer index. For partial/full, give exact candidate passage substrings and matching supported indices. For none, zero supported facts, no quotes. If any fact uncertain, uncertain=true. Return one complete JSON object, no fence or prose.\n'''
def sha(b):return hashlib.sha256(b).hexdigest()
def fh(p):return sha(Path(p).read_bytes())
def save(p,v):Path(p).write_text(json.dumps(v,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
def proj(p):
 src={'chunk_id':p['candidate_chunk_id'],'canonical_family':p['candidate_family'],'source_group_id':p['source_group_id'],'split':p['candidate_split'],'train_admitted':p['candidate_train_admitted'],'source_file_sha256':p['source_file_sha256'],'source_revision_sha256':p['source_revision_sha256'],'candidate_source_text_sha256':p['candidate_source_text_sha256']}
 return {'id':p['id'],'query_id':p['query_id'],'query':p['query'],'required_facts':p['required_facts'],'positive_fact_quotes':p.get('positive_fact_quotes',[]),'fact_revision_sha256':p['fact_revision_sha256'],'positive_packet_sha256':p['positive_packet_sha256'],'candidate_passage_visible':p['candidate_passage_visible'],'candidate_visible_sha256':p['candidate_visible_sha256'],'pair_tokens':p['pair_tokens'],'candidate_source':src}
def prompt(batch):return INST+json.dumps({'candidates':[proj(p) for p in batch]},ensure_ascii=False)
pre=json.loads(PRE.read_text(encoding='utf8'));cfg=load_config();assert pre['fits'] is True and pre['configuration']['model']==cfg['model'] and tuple(pre['configuration']['actual_models'])==cfg['actual_models'] and pre['configuration']['timeout_seconds']==cfg['timeout_seconds']
packets=[json.loads(x) for x in (OUT/'review-packets.jsonl').read_text(encoding='utf8').splitlines()]
p=next(x for x in packets if x['id']=='authoring-wave-09::source-safe-remine::0');text=prompt([p]);assert len(text.encode())==pre['prompt_bytes_by_request'][0]
g=load_source_gate(ROOT);d=g.chunks.get(p['candidate_chunk_id']);assert d and d.get('train_admitted') is True and d.get('split')=='train' and d['canonical_family']==p['candidate_family'] and (d.get('source_group_id') or d.get('component_id'))==p['source_group_id']
sf=ROOT/p['source_md'];assert sf.exists() and fh(sf)==p['source_file_sha256']==p['source_revision_sha256'] and p['candidate_source_text'] in sf.read_text(encoding='utf8')
assert g.require(g.eligible[p['query_id']],role='negative',sources=[{'id':p['candidate_chunk_id'],'chunk_id':p['candidate_chunk_id'],'canonical_family':p['candidate_family'],'source_group_id':p['source_group_id']}])['source_prerequisite_pass'] is True
# TCP listener check only; no /v1/models request is made here.
socket.create_connection(('127.0.0.1',20128),timeout=2).close()
policy={'request_limit':600,'token_reservation_limit':15000000,'authorization':'User authorized single source-safe diagnostic retry; cumulative request/reservation history retained.'}
client=make_client(RAW,B,policy);cfg=load_config()
with provider_lock(B):
 req=[json.loads(x.read_text(encoding='utf8')) for x in B.rglob('*.request.json')]; live_res=sum(x.get('reservation',0) for x in req)
 if len(req)!=pre['prior_requests'] or live_res!=pre['prior_reservation']:raise SystemExit('STOP_LIVE_BUDGET_CHANGED')
 reserve=len(text.encode())+8024
 if len(req)+1>600 or live_res+reserve>15000000:raise SystemExit('STOP_BUDGET')
 raw,name=client.request(text)
paths={s:RAW/(name+s) for s in ('.request.json','.json','.wire.json')}
report={'schema':'question-pool-safe-negative-remine-diagnostic-v2','request_id':name,'candidate_id':p['id'],'query_id':p['query_id'],'candidate_source':{'chunk_id':p['candidate_chunk_id'],'family':p['candidate_family'],'source_group_id':p['source_group_id'],'split':p['candidate_split'],'train_admitted':p['candidate_train_admitted'],'source_body_sha256':p['candidate_source_text_sha256'],'visible_sha256':p['candidate_visible_sha256']},'fact_revision_sha256':p['fact_revision_sha256'],'positive_packet_sha256':p['positive_packet_sha256'],'request_path':str(paths['.request.json'].relative_to(ROOT)),'request_sha256':fh(paths['.request.json']),'raw_path':str(paths['.json'].relative_to(ROOT)),'raw_sha256':fh(paths['.json']),'wire_path':str(paths['.wire.json'].relative_to(ROOT)) if paths['.wire.json'].exists() else None,'wire_sha256':fh(paths['.wire.json']) if paths['.wire.json'].exists() else None,'raw_ok':raw.get('ok'),'raw_error':raw.get('error'),'raw_detail':raw.get('detail'),'actual_model':raw.get('actual_model'),'usage':raw.get('usage',{}),'finish_reason':None,'schema_valid':False,'label':'unlabeled','verified_negative':False,'train_admitted':False}
if raw.get('ok') is True and paths['.wire.json'].exists():
 req=json.loads(paths['.request.json'].read_text(encoding='utf8'));wire=json.loads(paths['.wire.json'].read_text(encoding='utf8'));report['finish_reason']=wire.get('choices',[{}])[0].get('finish_reason')
 assert wire.get('model') in cfg['actual_models'] and report['finish_reason']=='stop'
 assert req['prompt']==text and req['prompt_sha256']==sha(text.encode())
 response=parse_json_response(wire['choices'][0]['message']['content']);assert response==raw['response']
 vs=response.get('verdicts');assert isinstance(vs,list) and len(vs)==1 and vs[0].get('id')==p['id'];v=vs[0]
 assert isinstance(v.get('per_fact_support'),list) and len(v['per_fact_support'])==len(p['required_facts'])
 supported=[];unknown=False
 for i,f in enumerate(v['per_fact_support']):
  assert type(f.get('fact_index')) is int and f['fact_index']==i and f.get('support') in {'none','partial','full','uncertain'}
  assert isinstance(f.get('quotes'),list) and all(isinstance(q,str) and q and q in p['candidate_passage_visible'] for q in f['quotes'])
  if f['support']=='none':assert not f['quotes']
  if f['support'] in {'partial','full'}:assert f['quotes'];supported.append(i)
  if f['support']=='uncertain':unknown=True
 assert v.get('supported_fact_indices')==supported
 assert isinstance(v.get('evidence_quotes'),list) and all(q in p['candidate_passage_visible'] for q in v['evidence_quotes'])
 assert v.get('uncertain') is unknown or (not unknown and v.get('uncertain') is False)
 if supported:assert v.get('support') in {'partial','full'} and v['evidence_quotes']
 if not supported and not unknown:assert v.get('support')=='none' and v['evidence_quotes']==[] and v.get('needs_external_context') is False
 dec=adjudicate_negative({'id':p['id'],'required_facts':p['required_facts']},v);report.update(schema_valid=dec['schema_valid'],label=dec['label'],verified_negative=dec['verified_negative'],verdict=v,decision=dec)
(OUT/'diagnostic-v2-result.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
print(json.dumps(report,ensure_ascii=False))

