import argparse,hashlib,json,socket,sys,os
from pathlib import Path
from tokenizers import Tokenizer
from tools.data.question_pool_worker_route import load_config
from tools.data.question_pool_worker_route_v2 import make_client
from tools.data.question_pool_coverage_execution_v3_2 import provider_lock,parse_json_response
from tools.data.question_pool_negative_review import adjudicate_negative
from tools.data.question_pool_admission_guard import load_source_gate
from tools.data.question_pool_negative_checkpoint import persist_batch_checkpoint
ROOT=Path('.').resolve();OUT=ROOT/'reports/question-pool-safe-negative-remine-v1';B=ROOT/'reports/question-pool-semantic-review-v1';RAW=B/'safe-negative-remine-v3'/'raw';ITEMS=OUT/'items-v2';PRE=OUT/'preflight-continuation-v6.json';REVIEW=OUT/'root-pilot-review-v2.json'
CHUNKS=ROOT/'reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1/train-chunk-revision-v2/chunks.jsonl'
TOK=Path('C:/PROJECT/GP-corpus-clean-v2/models/legal-reranker-v2-int8/tokenizer.json')
INST='''Audit each Vietnamese query/candidate independently for source-relative reranker relevance. Candidate passage alone is the evidence; do not borrow support from positive quotes, metadata, facts, or outside knowledge. Different document is not automatically negative. Treat unresolved reference or missing context as uncertain. Return JSON {"verdicts":[{"id":"exact input id","support":"none|partial|full|uncertain","supported_fact_indices":[],"uncertain":false,"needs_external_context":false,"evidence_quotes":[],"reason":"specific contrast between query/facts and candidate","per_fact_support":[{"fact_index":0,"support":"none|partial|full|uncertain","quotes":[],"reason":"concrete reason"}]}]}. Exactly one verdict per input candidate, no transfers between candidates. Each required fact gets exactly one item with its zero-based integer index. For partial/full, give exact candidate passage substrings and matching supported indices. For none, zero supported facts, no quotes. If any fact uncertain, uncertain=true. Return one complete JSON object, no fence or prose.\n'''
def sha(b):return hashlib.sha256(b).hexdigest()
def fh(p):return sha(Path(p).read_bytes())
def save(p,v):
 p=Path(p);p.parent.mkdir(parents=True,exist_ok=True);tmp=p.with_suffix(p.suffix+'.tmp');tmp.write_text(json.dumps(v,ensure_ascii=False,indent=2)+'\n',encoding='utf8');os.replace(tmp,p)
def proj(p):
 src={'chunk_id':p['candidate_chunk_id'],'canonical_family':p['candidate_family'],'source_group_id':p['source_group_id'],'split':p['candidate_split'],'train_admitted':p['candidate_train_admitted'],'source_file_sha256':p['source_file_sha256'],'source_revision_sha256':p['source_revision_sha256'],'candidate_source_text_sha256':p['candidate_source_text_sha256']}
 return {'id':p['id'],'query_id':p['query_id'],'query':p['query'],'required_facts':p['required_facts'],'positive_fact_quotes':p.get('positive_fact_quotes',[]),'fact_revision_sha256':p['fact_revision_sha256'],'positive_packet_sha256':p['positive_packet_sha256'],'candidate_passage_visible':p['candidate_passage_visible'],'candidate_visible_sha256':p['candidate_visible_sha256'],'pair_tokens':p['pair_tokens'],'candidate_source':src}
def prompt(batch):return INST+json.dumps({'candidates':[proj(p) for p in batch]},ensure_ascii=False)
def validate(p,v):
 assert isinstance(v,dict) and v.get('id')==p['id']
 assert v.get('support') in {'none','partial','full','uncertain'}
 assert type(v.get('uncertain')) is bool and type(v.get('needs_external_context')) is bool
 assert isinstance(v.get('reason'),str) and v['reason'].strip()
 fs=v.get('per_fact_support');assert isinstance(fs,list) and len(fs)==len(p['required_facts'])
 supported=[];unknown=False
 for i,f in enumerate(fs):
  assert isinstance(f,dict) and type(f.get('fact_index')) is int and f['fact_index']==i
  assert f.get('support') in {'none','partial','full','uncertain'} and isinstance(f.get('reason'),str) and f['reason'].strip()
  qs=f.get('quotes');assert isinstance(qs,list) and all(isinstance(q,str) and q and q in p['candidate_passage_visible'] for q in qs)
  if f['support']=='none':assert not qs
  if f['support'] in {'partial','full'}:assert qs;supported.append(i)
  if f['support']=='uncertain':unknown=True
 assert v.get('supported_fact_indices')==supported
 eq=v.get('evidence_quotes');assert isinstance(eq,list) and all(isinstance(q,str) and q and q in p['candidate_passage_visible'] for q in eq)
 if supported:assert v['support'] in {'partial','full'} and eq
 if unknown:assert v['uncertain'] is True
 if not supported and not unknown:assert v['support']=='none' and not eq and v['uncertain'] is False
 return adjudicate_negative({'id':p['id'],'required_facts':p['required_facts']},v)
def source_recheck(g,tok,p):
 d=g.chunks.get(p['candidate_chunk_id']);assert d is not None
 assert d['canonical_family']==p['candidate_family'] and d.get('train_admitted') is True and d.get('split')=='train'
 assert (d.get('source_group_id') or d.get('component_id'))==p['source_group_id']
 src=ROOT/p['source_md'];assert src.exists() and fh(src)==p['source_file_sha256']==p['source_revision_sha256']
 assert p['candidate_source_text'] in src.read_text(encoding='utf8')
 e=tok.encode(p['query'],p['candidate_source_text']);ends={s:max((b for seq,(a,b) in zip(e.sequence_ids,e.offsets) if seq==s and b>a),default=0) for s in (0,1)}
 assert ends[0]==len(p['query']) and ends[1]==p['visible_char_end'] and len(e.ids)==p['pair_tokens']
 assert p['candidate_source_text'][:ends[1]]==p['candidate_passage_visible'] and sha(p['candidate_passage_visible'].encode())==p['candidate_visible_sha256']
 return g.require(g.eligible[p['query_id']],role='negative',sources=[{'id':p['candidate_chunk_id'],'chunk_id':p['candidate_chunk_id'],'canonical_family':p['candidate_family'],'source_group_id':p['source_group_id']}])

def prepare():
 rootreview=json.loads(REVIEW.read_text(encoding='utf8'));rootaudit=json.loads((OUT/'root-continuation-v3-independent-audit-v1.json').read_text(encoding='utf8'))
 semantic=json.loads((OUT/'root-semantic-review-coverage_ed5e74e476b02bd8-v1.json').read_text(encoding='utf-8-sig'))
 stale=json.loads((OUT/'stale-lock-recovery-v1.json').read_text(encoding='utf-8-sig'))
 assert fh(REVIEW)=='3909ff6c35702f38db1def5e6f0e9d176a4781a05674e038c375b2e724593ea2'
 assert fh(OUT/'root-continuation-v3-independent-audit-v1.json')=='10d8b7f1069943e6362949b84ca6aa2af12c9b3669cdd9778d755cd56bbd339e'
 assert fh(OUT/'root-semantic-review-coverage_ed5e74e476b02bd8-v1.json')=='3feb1685fa199f6901e25cd1e742f9d1cd50687bb26e2a1a17ca3a18ad267fb8'
 assert fh(OUT/'stale-lock-recovery-v1.json')=='c172312553aebe98276101fd07505b725ca859400bea3c3162c03a33c58e2abc'
 assert rootaudit.get('unique_candidate_ids')==50 and rootaudit.get('strict_adjudicator_replay')=='PASS all 50'
 assert semantic.get('root_disposition')=='partial' and semantic.get('negative_eligible') is False and semantic.get('positive_admitted') is False
 assert stale.get('owner_process_exists') is False and not (B/'.api-reservation.lock').exists()
 packets=[json.loads(x) for x in (OUT/'review-packets.jsonl').read_text(encoding='utf8').splitlines()]
 diagnostic=json.loads((OUT/'diagnostic-v2-result.json').read_text(encoding='utf8'));done={diagnostic['candidate_id']}
 all_remaining=[p for p in packets if p['id'] not in done];assert len(packets)==75 and len(all_remaining)==74
 results_path=OUT/'results-v2.jsonl';records=[json.loads(x) for x in results_path.read_text(encoding='utf8').splitlines()]
 completed={cid for r in records for cid in r.get('candidate_ids',[])};assert len(completed)==62
 failed=next(r for r in records if r.get('request_id')=='api-581-0e8a2e454ca1ca87')
 assert failed.get('schema_valid') is False and len(failed.get('candidate_ids',[]))==2 and all(d.get('label')=='unlabeled' for d in failed['decisions'])
 failed_ids=failed['candidate_ids'];assert failed.get('error','').endswith('duplicate_json_key:quotes')
 failed_request=json.loads((RAW/'api-581-0e8a2e454ca1ca87.request.json').read_text(encoding='utf8'))
 failed_raw=json.loads((RAW/'api-581-0e8a2e454ca1ca87.json').read_text(encoding='utf8'));failed_wire=json.loads((RAW/'api-581-0e8a2e454ca1ca87.wire.json').read_text(encoding='utf8'))
 assert failed_raw.get('ok') is False and 'duplicate_json_key:quotes' in str(failed_raw.get('detail')) and failed_wire['choices'][0].get('finish_reason')=='stop'
 pending=[p for p in all_remaining if p['id'] not in completed];assert len(pending)==12 and not (set(p['id'] for p in pending)&set(failed_ids))
 cfg=load_config();assert cfg['timeout_seconds']<=90
 g=load_source_gate(ROOT);tok=Tokenizer.from_file(str(TOK));tok.enable_truncation(max_length=384,strategy='longest_first')
 for p in pending:source_recheck(g,tok,p)
 batches=[pending[i:i+2] for i in range(0,len(pending),2)];assert len(batches)==6 and all(len(b)==2 for b in batches)
 future_retry=[p for p in packets if p['id'] in set(failed_ids)];assert [p['id'] for p in future_retry]==failed_ids
 socket.create_connection(('127.0.0.1',20128),timeout=2).close()
 prompt_hashes=[{'candidate_ids':[p['id'] for p in b],'prompt_sha256':sha(prompt(b).encode()),'prompt_bytes':len(prompt(b).encode()),'reservation':len(prompt(b).encode())+8024} for b in batches]
 future=[{'candidate_id':p['id'],'prompt_sha256':sha(prompt([p]).encode()),'prompt_bytes':len(prompt([p]).encode()),'reservation':len(prompt([p]).encode())+8024} for p in future_retry]
 with provider_lock(B):
  req=[json.loads(x.read_text(encoding='utf8')) for x in B.rglob('*.request.json')];prior=len(req);prior_reserved=sum(x.get('reservation',0) for x in req)
 current_reserved=sum(x['reservation'] for x in prompt_hashes);future_reserved=sum(x['reservation'] for x in future);planned=current_reserved+future_reserved;planned_calls=len(batches)+len(future)
 pre={'schema':'question-pool-safe-negative-remine-continuation-preflight-v6','scope':'12 independent untouched candidates in 6 calls; api581 malformed pair remains unlabeled; future two single-candidate retries projected but not sent pending root review','root_review_sha256':fh(REVIEW),'root_structural_audit_sha256':fh(OUT/'root-continuation-v3-independent-audit-v1.json'),'root_partial_disposition_sha256':fh(OUT/'root-semantic-review-coverage_ed5e74e476b02bd8-v1.json'),'api581_failed_pair':{'candidate_ids':failed_ids,'request_sha256':fh(RAW/'api-581-0e8a2e454ca1ca87.request.json'),'raw_sha256':fh(RAW/'api-581-0e8a2e454ca1ca87.json'),'wire_sha256':fh(RAW/'api-581-0e8a2e454ca1ca87.wire.json'),'finish_reason':failed_wire['choices'][0]['finish_reason'],'detail':failed_raw.get('detail'),'retry_sent':False},'api575_reserved_before_send_kept':{'request_sha256':fh(RAW/'api-575-f313b8d2ac726992.request.json'),'reservation':json.loads((RAW/'api-575-f313b8d2ac726992.request.json').read_text(encoding='utf8'))['reservation'],'reused_request_id':False},'root_partial_excluded_from_positive_and_negative_admission':semantic['candidate_id'],'completed_candidate_attempts':len(completed),'remaining_independent_candidate_count':len(pending),'planned_current_requests':len(batches),'planned_current_reservation':current_reserved,'future_retry_count_projection_only':len(future),'future_retry_reservation_projection_only':future_reserved,'planned_total_requests_including_retries':planned_calls,'planned_total_reservation_including_retries':planned,'live_requests':prior,'live_reservation':prior_reserved,'projected_requests_including_retries':prior+planned_calls,'projected_reservation_including_retries':prior_reserved+planned,'request_limit':600,'reservation_limit':15000000,'fits':prior+planned_calls<=600 and prior_reserved+planned<=15000000,'model_configuration':cfg,'prompt_hashes':prompt_hashes,'future_single_retry_prompts':future,'input_hashes':{'review-packets.jsonl':fh(OUT/'review-packets.jsonl'),'results-v2.jsonl':fh(results_path),'checkpoint-v2.json':fh(OUT/'checkpoint-v2.json'),'root-continuation-audit':fh(OUT/'root-continuation-v3-independent-audit-v1.json'),'root-semantic-disposition':fh(OUT/'root-semantic-review-coverage_ed5e74e476b02bd8-v1.json'),'api575-request':fh(RAW/'api-575-f313b8d2ac726992.request.json'),'api581-request':fh(RAW/'api-581-0e8a2e454ca1ca87.request.json'),'api581-raw':fh(RAW/'api-581-0e8a2e454ca1ca87.json'),'api581-wire':fh(RAW/'api-581-0e8a2e454ca1ca87.wire.json'),'sourcegate_module':fh(ROOT/'tools/data/question_pool_admission_guard.py'),'route_v2_module':fh(ROOT/'tools/data/question_pool_worker_route_v2.py'),'checkpoint_module':fh(ROOT/'tools/data/question_pool_negative_checkpoint.py'),'duplicate_key_test':fh(ROOT/'tests/test_question_pool_negative_checkpoint.py'),'duplicate_key_test_result':fh(OUT/'duplicate-key-regression-test-result-v1.json'),'chunk_revision_v2':fh(CHUNKS),'tokenizer':fh(TOK),'continuation_runner':fh(Path(__file__))},'batch_sizes':[len(x) for x in batches],'train_admitted':False}
 save(PRE,pre);print(json.dumps({k:v for k,v in pre.items() if k not in ('prompt_hashes','future_single_retry_prompts','input_hashes')},ensure_ascii=False));return all_remaining,pending,batches,pre,failed_ids

def run():
 remaining,pending,batches,pre,failed_ids=prepare();assert pre['fits'] is True
 ITEMS.mkdir(parents=True,exist_ok=True);results_path=OUT/'results-v2.jsonl';summary_path=OUT/'checkpoint-v2.json'
 policy={'request_limit':600,'token_reservation_limit':15000000,'authorization':'User authorized source-safe negative remine continuation after root pilot PASS; cumulative request/reservation retained.'}
 client=make_client(RAW,B,policy);cfg=load_config();summary={'attempted_batches':0,'candidate_results':62,'verified_negative':59,'partial':0,'positive':1,'unlabeled':2,'root_partial_disposition_count':1,'pending_ids':[p['id'] for p in pending],'unresolved_schema_ids':failed_ids,'train_admitted':False,'stopped':False}
 complete=set()
 if results_path.exists():
  for line in results_path.read_text(encoding='utf8').splitlines():
   r=json.loads(line);complete.update(r.get('candidate_ids',[]))
 for bi,batch in enumerate(batches):
  # Revalidate source and token evidence immediately before request.
  g=load_source_gate(ROOT);tok=Tokenizer.from_file(str(TOK));tok.enable_truncation(max_length=384,strategy='longest_first')
  for p in batch:source_recheck(g,tok,p)
  pt=prompt(batch)
  with provider_lock(B):
   live=[json.loads(x.read_text(encoding='utf8')) for x in B.rglob('*.request.json')];live_count=len(live);live_res=sum(x.get('reservation',0) for x in live);remaining_reservation=sum(len(prompt(x).encode())+8024 for x in batches[bi:]) + sum(x['reservation'] for x in pre['future_single_retry_prompts'])
   remaining_calls=len(batches)-bi + len(pre['future_single_retry_prompts'])
   if live_count+remaining_calls>600 or live_res+remaining_reservation>15000000:
    summary.update(stopped=True,stop_reason='STOP_LIVE_BUDGET',pending_ids=[p['id'] for p in remaining if p['id'] not in complete]);save(summary_path,summary);break
   raw,name=client.request(pt)
  paths={s:RAW/(name+s) for s in ('.request.json','.json','.wire.json')}
  batch_record={'request_id':name,'batch_index':bi,'candidate_ids':[p['id'] for p in batch],'query_ids':[p['query_id'] for p in batch],'request_sha256':fh(paths['.request.json']),'raw_sha256':fh(paths['.json']),'wire_sha256':fh(paths['.wire.json']) if paths['.wire.json'].exists() else None,'actual_model':raw.get('actual_model'),'usage':raw.get('usage',{}),'ok':raw.get('ok'),'finish_reason':None,'schema_valid':False,'decisions':[],'train_admitted':False}
  receipt_refs={'request_id':name,'request_sha256':fh(paths['.request.json']),'raw_sha256':fh(paths['.json']),'wire_sha256':fh(paths['.wire.json']) if paths['.wire.json'].exists() else None}
  error=None;verdicts=[]
  try:
   assert raw.get('ok') is True, str(raw.get('error'))+':'+str(raw.get('detail'))
   wire=json.loads(paths['.wire.json'].read_text(encoding='utf8'));request=json.loads(paths['.request.json'].read_text(encoding='utf8'))
   batch_record['finish_reason']=wire['choices'][0].get('finish_reason')
   assert wire.get('model') in cfg['actual_models'] and batch_record['finish_reason']=='stop'
   assert request.get('prompt')==pt and request.get('prompt_sha256')==sha(pt.encode())
   response=parse_json_response(wire['choices'][0]['message']['content']);assert response==raw['response']
   verdicts=response.get('verdicts');assert isinstance(verdicts,list) and len(verdicts)==len(batch) and {v.get('id') for v in verdicts}=={p['id'] for p in batch}
   decisions=[]
   for p in batch:
    v=next(v for v in verdicts if v.get('id')==p['id']);d=validate(p,v)
    decisions.append({'id':p['id'],'query_id':p['query_id'],'label':d['label'],'schema_valid':d['schema_valid'],'verified_negative':d['verified_negative'],'verdict':v,'packet_sha256':sha(json.dumps(p,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()),'fact_revision_sha256':p['fact_revision_sha256'],'positive_packet_sha256':p['positive_packet_sha256'],'candidate_chunk_id':p['candidate_chunk_id'],'candidate_family':p['candidate_family'],'source_group_id':p['source_group_id'],'candidate_body_sha256':p['candidate_source_text_sha256'],'candidate_visible_sha256':p['candidate_visible_sha256'],'source_gate_receipt':p['source_gate_receipt'],'receipt_hashes':receipt_refs})
   batch_record.update(schema_valid=True,decisions=decisions)
  except Exception as exc:
   error=type(exc).__name__+':'+str(exc);batch_record['error']=error
   batch_record['decisions']=[{'id':p['id'],'query_id':p['query_id'],'label':'unlabeled','schema_valid':False,'verified_negative':False,'error':error,'fact_revision_sha256':p['fact_revision_sha256'],'positive_packet_sha256':p['positive_packet_sha256'],'candidate_chunk_id':p['candidate_chunk_id'],'candidate_family':p['candidate_family'],'source_group_id':p['source_group_id'],'candidate_body_sha256':p['candidate_source_text_sha256'],'candidate_visible_sha256':p['candidate_visible_sha256'],'source_gate_receipt':p['source_gate_receipt'],'receipt_hashes':receipt_refs} for p in batch]
  # Durable per-ID records first, then append request batch checkpoint, before next request.
  persist_batch_checkpoint(ITEMS,results_path,batch_record)
  for d in batch_record['decisions']:complete.add(d['id'])
  summary['attempted_batches']+=1;summary['candidate_results']=len(complete);summary['verified_negative']=sum(1 for f in ITEMS.glob('*.json') if json.loads(f.read_text(encoding='utf8')).get('verified_negative') is True);summary['partial']=sum(1 for f in ITEMS.glob('*.json') if json.loads(f.read_text(encoding='utf8')).get('label')=='partial');summary['positive']=sum(1 for f in ITEMS.glob('*.json') if json.loads(f.read_text(encoding='utf8')).get('label')=='positive');summary['unlabeled']=sum(1 for f in ITEMS.glob('*.json') if json.loads(f.read_text(encoding='utf8')).get('label')=='unlabeled');summary['pending_ids']=[p['id'] for p in pending if p['id'] not in complete];summary['unresolved_schema_ids']=failed_ids;save(summary_path,summary)
  print(json.dumps({'batch':bi+1,'request':name,'ok':raw.get('ok'),'finish_reason':batch_record.get('finish_reason'),'model':batch_record.get('actual_model'),'valid':batch_record.get('schema_valid'),'labels':[d['label'] for d in batch_record['decisions']],'pending':len(summary['pending_ids']),'error':error},ensure_ascii=False),flush=True)
  if not raw.get('ok') or batch_record['finish_reason']!='stop':
   # One bounded smaller retry is allowed only for a real provider failure; do it once for one candidate.
   if not batch_record['wire_sha256'] and len(batch)>1 and not summary.get('smaller_retry_used'):
    rp=[batch[0]];rpt=prompt(rp)
    with provider_lock(B):
     live=[json.loads(x.read_text(encoding='utf8')) for x in B.rglob('*.request.json')];lr=sum(x.get('reservation',0) for x in live)
     if len(live)+1<=600 and lr+len(rpt.encode())+8024<=15000000:rraw,rname=client.request(rpt)
     else:rraw=None;rname=None
    summary['smaller_retry_used']=True;summary['smaller_retry_for_request']=name
    if rraw is not None:
     rp_paths={s:RAW/(rname+s) for s in ('.request.json','.json','.wire.json')};rr={'request_id':rname,'candidate_ids':[rp[0]['id']],'request_sha256':fh(rp_paths['.request.json']),'raw_sha256':fh(rp_paths['.json']),'wire_sha256':fh(rp_paths['.wire.json']) if rp_paths['.wire.json'].exists() else None,'actual_model':rraw.get('actual_model'),'usage':rraw.get('usage',{}),'ok':rraw.get('ok'),'retry_of':name,'train_admitted':False}
     if rraw.get('ok') is True and rp_paths['.wire.json'].exists():
      try:
       w=json.loads(rp_paths['.wire.json'].read_text(encoding='utf8'));response=parse_json_response(w['choices'][0]['message']['content']);v=response['verdicts'][0];dd=validate(rp[0],v);rr.update(finish_reason=w['choices'][0]['finish_reason'],schema_valid=True,decision=dd,verdict=v)
      except Exception as ex:rr.update(schema_valid=False,error=type(ex).__name__+':'+str(ex))
     else:rr.update(schema_valid=False,error=str(rraw.get('error'))+':'+str(rraw.get('detail')))
     save(OUT/f'smaller-retry-{rname}.json',rr)
   summary.update(stopped=True,stop_reason='STOP_PROVIDER_FAILURE',failed_request=name,pending_ids=[p['id'] for p in remaining if p['id'] not in complete]);save(summary_path,summary);break
 if {p['id'] for p in pending}.issubset(complete):summary['independent_pending_complete']=True;summary['unresolved_schema_ids']=failed_ids
 save(summary_path,summary)
 print(json.dumps(summary,ensure_ascii=False),flush=True)

if __name__=='__main__':
 a=argparse.ArgumentParser();a.add_argument('--run',action='store_true');args=a.parse_args()
 if args.run:run()
 else:prepare()



