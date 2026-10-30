import hashlib,json,os
from pathlib import Path
from tools.data.question_pool_worker_route import make_client,load_config
from tools.data.question_pool_coverage_execution_v3_2 import provider_lock,parse_json_response
from tools.data.question_pool_negative_review import adjudicate_negative
from tools.data.question_pool_admission_guard import load_source_gate
ROOT=Path('.').resolve();OUT=ROOT/'reports/question-pool-safe-negative-remine-v1';BUDGET=ROOT/'reports/question-pool-semantic-review-v1';RAW=BUDGET/'safe-negative-remine-v1'/'raw'
INST='''Audit each Vietnamese query/candidate independently for source-relative reranker relevance. Candidate passage alone is the evidence; do not borrow support from positive quotes, metadata, facts, or outside knowledge. Different document is not automatically negative. Treat unresolved reference or missing context as uncertain. Return JSON {"verdicts":[{"id":"exact input id","support":"none|partial|full|uncertain","supported_fact_indices":[],"uncertain":false,"needs_external_context":false,"evidence_quotes":[],"reason":"specific contrast between query/facts and candidate","per_fact_support":[{"fact_index":0,"support":"none|partial|full|uncertain","quotes":[],"reason":"concrete reason"}]}]}. Exactly one verdict per input candidate, no transfers between candidates. Each required fact gets exactly one item with its zero-based integer index. For partial/full, give exact candidate passage substrings and matching supported indices. For none, zero supported facts, no quotes. If any fact uncertain, uncertain=true. Return one complete JSON object, no fence or prose.\n'''
def sha(b):return hashlib.sha256(b).hexdigest()
def filehash(p):return sha(Path(p).read_bytes())
def save(path,obj):Path(path).write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
def proj(p):
 src={'chunk_id':p['candidate_chunk_id'],'canonical_family':p['candidate_family'],'source_group_id':p['source_group_id'],'split':p['candidate_split'],'train_admitted':p['candidate_train_admitted'],'source_file_sha256':p['source_file_sha256'],'source_revision_sha256':p['source_revision_sha256'],'candidate_source_text_sha256':p['candidate_source_text_sha256']}
 return {'id':p['id'],'query_id':p['query_id'],'query':p['query'],'required_facts':p['required_facts'],'positive_fact_quotes':p.get('positive_fact_quotes',[]),'fact_revision_sha256':p['fact_revision_sha256'],'positive_packet_sha256':p['positive_packet_sha256'],'candidate_passage_visible':p['candidate_passage_visible'],'candidate_visible_sha256':p['candidate_visible_sha256'],'pair_tokens':p['pair_tokens'],'candidate_source':src}
def prompt(batch):return INST+json.dumps({'candidates':[proj(p) for p in batch]},ensure_ascii=False)
pre=json.loads((OUT/'preflight.json').read_text(encoding='utf8'));assert pre['fits'] is True and pre['prior_requests']==548 and pre['prior_reservation']==10263949
review=[json.loads(x) for x in (OUT/'review-packets.jsonl').read_text(encoding='utf8').splitlines()]
qids=pre['pilot_query_ids']; batches=[[p for p in review if p['query_id']==qid] for qid in qids];assert all(len(b)==2 for b in batches)
assert [len(prompt(b).encode())+8024 for b in batches]==[pre['prompt_bytes_by_request'][i]+8024 for i in range(2)]
# Revalidate exact current source-gate IDs and all packet source file/body bindings before sending.
g=load_source_gate(ROOT)
for p in [x for b in batches for x in b]:
 d=g.chunks.get(p['candidate_chunk_id']);assert d and d['canonical_family']==p['candidate_family'] and d.get('train_admitted') is True and d.get('split')=='train' and (d.get('source_group_id') or d.get('component_id'))==p['source_group_id']
 sf=ROOT/p['source_md'];assert sf.exists() and filehash(sf)==p['source_file_sha256']==p['source_revision_sha256'] and p['candidate_source_text'] in sf.read_text(encoding='utf8')
 receipt=g.require(g.eligible[p['query_id']],role='negative',sources=[{'id':p['candidate_chunk_id'],'chunk_id':p['candidate_chunk_id'],'canonical_family':p['candidate_family'],'source_group_id':p['source_group_id']}]);assert receipt['source_prerequisite_pass'] is True
policy={'request_limit':600,'token_reservation_limit':15000000,'authorization':'User authorized current source-safe negative re-mining; cumulative requests and reservations retained.'}
client=make_client(RAW,BUDGET,policy);cfg=load_config();results=[]
for idx,batch in enumerate(batches):
 text=prompt(batch)
 # Verify the cumulative limit immediately before each send while holding the shared provider lock.
 with provider_lock(BUDGET):
  live=[json.loads(p.read_text(encoding='utf8')) for p in BUDGET.rglob('*.request.json')]
  reserve=sum(r.get('reservation',0) for r in live);planned_after=sum(len(prompt(x).encode())+8024 for x in batches[idx:])
  if len(live)+1>600 or reserve+planned_after>15000000:
   save(OUT/'pilot-stop.json',{'reason':'STOP_BUDGET_LIVE_RECHECK','live_requests':len(live),'live_reservation':reserve,'remaining_pilot_and_planned_reservation':planned_after,'train_admitted':False});raise SystemExit('STOP_BUDGET_LIVE_RECHECK')
  raw,name=client.request(text)
 paths=[RAW/(name+s) for s in ('.request.json','.json','.wire.json')];hashes={p.suffix+'.'+p.stem:filehash(p) for p in paths if p.exists()}
 entry={'request_id':name,'candidate_ids':[p['id'] for p in batch],'query_ids':[p['query_id'] for p in batch],'packet_hashes':{p['id']:hashlib.sha256(json.dumps(p,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()).hexdigest() for p in batch},'source_candidate_ids':{p['id']:{'chunk_id':p['candidate_chunk_id'],'family':p['candidate_family'],'source_group_id':p['source_group_id'],'train_admitted':p['candidate_train_admitted'],'split':p['candidate_split'],'body_sha256':p['candidate_source_text_sha256'],'visible_sha256':p['candidate_visible_sha256']} for p in batch},'receipt_hashes':{str(p):filehash(p) for p in paths if p.exists()},'valid':False,'train_admitted':False,'reviewer':'9router/'+cfg['model'],'actual_model':raw.get('actual_model'),'prompt_sha256':hashlib.sha256(text.encode()).hexdigest(),'usage':raw.get('usage',{})}
 try:
  assert raw.get('ok') is True,str(raw.get('error'))+':'+str(raw.get('detail'))
  req=json.loads(paths[0].read_text(encoding='utf8'));wire=json.loads(paths[2].read_text(encoding='utf8'))
  assert req.get('prompt')==text and req.get('prompt_sha256')==entry['prompt_sha256']
  assert wire.get('model') in cfg['actual_models'] and wire['choices'][0]['finish_reason']=='stop'
  response=parse_json_response(wire['choices'][0]['message']['content']);assert response==raw['response']
  vs=response.get('verdicts');assert isinstance(vs,list) and len(vs)==len(batch) and {v.get('id') for v in vs}=={p['id'] for p in batch}
  decisions=[]
  for p in batch:
   v=next(v for v in vs if v.get('id')==p['id'])
   assert isinstance(v.get('per_fact_support'),list) and len(v['per_fact_support'])==len(p['required_facts'])
   supported=[];unknown=False
   for i,f in enumerate(v['per_fact_support']):
    assert type(f.get('fact_index')) is int and f['fact_index']==i and f.get('support') in {'none','partial','full','uncertain'}
    qs=f.get('quotes');assert isinstance(qs,list) and all(isinstance(z,str) and z and z in p['candidate_passage_visible'] for z in qs)
    if f['support']=='none':assert not qs
    if f['support'] in {'partial','full'}:assert qs;supported.append(i)
    if f['support']=='uncertain':unknown=True
   assert v.get('supported_fact_indices')==supported
   assert isinstance(v.get('evidence_quotes'),list) and all(z in p['candidate_passage_visible'] for z in v['evidence_quotes'])
   assert type(v.get('uncertain')) is bool and type(v.get('needs_external_context')) is bool
   if supported:assert v['support'] in {'partial','full'} and v['evidence_quotes']
   if unknown:assert v['uncertain'] is True
   if not supported and not unknown:assert v['support']=='none' and v['evidence_quotes']==[] and v['uncertain'] is False and v['needs_external_context'] is False
   dec=adjudicate_negative({'id':p['id'],'required_facts':p['required_facts']},v);decisions.append({'id':p['id'],'decision':dec,'verdict':v})
  entry.update(valid=True,decisions=decisions)
 except Exception as e:entry['error']=type(e).__name__+':'+str(e);entry['decisions']=[]
 results.append(entry);save(OUT/'pilot-results.json',{'schema':'question-pool-safe-negative-remine-pilot-v1','results':results,'pilot_complete':len(results)==2,'train_admitted':False})
 print(json.dumps({'request':name,'ok':raw.get('ok'),'actual_model':entry['actual_model'],'valid':entry['valid'],'decisions':[{x['id']:x['decision']['label'] for x in entry.get('decisions',[])}],'error':entry.get('error')},ensure_ascii=False),flush=True)
 if not entry['valid']:raise SystemExit('STOP_PILOT_SCHEMA_OR_ROUTE_FAILURE')
# immutable pilot artifact hashes and source/budget facts
save(OUT/'pilot-manifest.json',{'preflight_sha256':filehash(OUT/'preflight.json'),'review_packets_sha256':filehash(OUT/'review-packets.jsonl'),'pilot_results_sha256':filehash(OUT/'pilot-results.json'),'outputs':{str(p.relative_to(OUT)):filehash(p) for p in RAW.iterdir() if p.is_file()},'pilot_requests':2,'pilot_candidates':4,'train_admitted':False,'independent_root_review_required_before_next_batch':True})

