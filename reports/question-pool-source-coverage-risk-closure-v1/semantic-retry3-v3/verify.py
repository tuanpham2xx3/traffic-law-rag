import sys,json,hashlib
from pathlib import Path
sys.path.insert(0,str(Path.cwd()))
from collections import Counter
from tools.data.question_pool_source_rebind import verify_manifest
O=Path('reports/question-pool-source-coverage-risk-closure-v1/semantic-retry3-v3'); B=Path('reports/question-pool-coverage-receipt-ledger-v1')
def read(p):return json.loads(Path(p).read_text(encoding='utf-8'))
def rows(p):return [json.loads(x) for x in Path(p).read_text(encoding='utf-8').splitlines() if x.strip()]
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def write(p,x):Path(p).write_text(json.dumps(x,ensure_ascii=False,indent=2),encoding='utf-8')
def jl(p,x):Path(p).write_text(''.join(json.dumps(y,ensure_ascii=False)+'\n' for y in x),encoding='utf-8')
packets=rows(O/'semantic-review-packets.jsonl'); attempts=rows(O/'attempts.jsonl') if (O/'attempts.jsonl').exists() else [];errors=[];unit_results=[];body_results=[]
for a in attempts:
 p=next(x for x in packets if x['batch']==a['batch']);raw=read(a['raw']);wirepath=Path(a['raw']).with_suffix('.wire.json');wire=read(wirepath) if wirepath.exists() else {};response=raw.get('response');issues=[]
 if sha(a['raw'])!=a['raw_sha256'] or a['packet_sha256']!=p['packet_sha256'] or a['prompt_sha256']!=p['prompt_sha256']:issues.append('hash_drift')
 requestpath=Path(a['raw']).with_suffix('.request.json');request=read(requestpath) if requestpath.exists() else {}
 if request.get('prompt_sha256')!=p['prompt_sha256'] or hashlib.sha256(request.get('prompt','').encode()).hexdigest()!=p['prompt_sha256']:issues.append('request_prompt_drift')
 if hashlib.sha256(json.dumps(p['bodies'],ensure_ascii=False,sort_keys=True).encode()).hexdigest()!=p['packet_sha256']:issues.append('packet_payload_drift')
 if raw.get('ok') is not True or wire.get('model')!='gemini-3.8-flash-n' or wire.get('choices',[{}])[0].get('finish_reason')!='stop':issues.append('wire_route_or_completion')
 if not isinstance(response,dict):response={};issues.append('missing_response')
 us=response.get('units',[]);bs=response.get('bodies',[]);expectedu={u['id']:(b,u) for b in p['bodies'] for u in b['units']};expectedb={b['id']:b for b in p['bodies']}
 if not isinstance(us,list) or Counter(x.get('id') for x in us if isinstance(x,dict))!=Counter(expectedu.keys()):issues.append('unit_ID_coverage');us=[]
 if not isinstance(bs,list) or Counter(x.get('id') for x in bs if isinstance(x,dict))!=Counter(expectedb.keys()):issues.append('body_ID_coverage');bs=[]
 for u in us:
  b,orig=expectedu[u['id']];valid=bool(u.get('reason')) and u.get('verdict') in {'supported','unsupported','unresolved','exclude_non_normative','exclude_nonroad'} and all(type(u.get(k)) is bool for k in ['actor_scope','polarity_conditions_numbers','enumeration_scope','road_domain'])
  if u.get('verdict')=='supported':valid=valid and bool(u.get('evidence')) and u['evidence'] in b['body'] and all(u[k] for k in ['actor_scope','polarity_conditions_numbers','enumeration_scope','road_domain'])
  if not valid:issues.append('invalid_unit:'+u['id'])
 for b in bs:
  if b.get('verdict') not in {'complete_local','gap','excluded_locator','excluded_dependency','excluded_non_normative','unresolved'} or not b.get('reason'):issues.append('invalid_body:'+str(b.get('id')))
 if issues:errors.append({'batch':a['batch'],'issues':issues})
 for u in us:unit_results.append({**u,'batch':a['batch'],'schema_valid':not issues,'verdict_effective':u['verdict'] if not issues else 'unresolved_receipt_invalid','raw':a['raw'],'raw_sha256':a['raw_sha256'],'packet_sha256':p['packet_sha256'],'reviewer':'9router/gemini-3.8-flash-n','train_admitted':False})
 for b in bs:body_results.append({**b,'batch':a['batch'],'schema_valid':not issues,'verdict_effective':b['verdict'] if not issues else 'unresolved_receipt_invalid','reviewer':'9router/gemini-3.8-flash-n','train_admitted':False})
seen={u['id'] for u in unit_results};seenb={b['id'] for b in body_results};sourceunits=rows(B/'units.silver.jsonl');sourcebodies=[b for p in packets for b in p['bodies']]
for u in sourceunits:
 if u['stable_unit_id'] not in seen:unit_results.append({'id':u['stable_unit_id'],'verdict_effective':'unreviewed_blocked','train_admitted':False})
for b in sourcebodies:
 if b['id'] not in seenb:body_results.append({'id':b['id'],'verdict_effective':'unreviewed_blocked','train_admitted':False})
jl(O/'unit-verdicts.jsonl',unit_results);jl(O/'body-verdicts.jsonl',body_results)
summary={'attempts':len(attempts),'planned_calls':len(packets),'units':len(unit_results),'bodies':len(body_results),'unit_verdicts':dict(Counter(u['verdict_effective'] for u in unit_results)),'body_verdicts':dict(Counter(b['verdict_effective'] for b in body_results)),'errors':errors,'bounded_families':92,'whole_corpus_denominator_verified':False,'source_relative_only':True,'train_admitted':False,'gate':'PASS_BOUNDED_SEMANTIC_ASSESSMENT_WITH_GAPS' if len(attempts)==len(packets) and not errors else 'BLOCKED_PENDING_OR_INVALID_SEMANTIC_RECEIPTS'}
write(O/'coverage-summary.json',summary);print(json.dumps(summary))



