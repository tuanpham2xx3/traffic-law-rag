import json,hashlib,sys
from pathlib import Path
from collections import Counter,defaultdict
ROOT=Path.cwd(); OUT=ROOT/'reports/question-pool-source-coverage-risk-closure-v1/semantic-retry3-v3'; BUD=ROOT/'reports/question-pool-semantic-review-v1'
sys.path.insert(0,str(ROOT))
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def h(x):return hashlib.sha256(json.dumps(x,ensure_ascii=False,sort_keys=True).encode()).hexdigest()
def read(p):return json.loads(Path(p).read_text(encoding='utf-8'))
def rows(p):return [json.loads(x) for x in Path(p).read_text(encoding='utf-8').splitlines() if x.strip()]
def write(p,x):Path(p).write_text(json.dumps(x,ensure_ascii=False,indent=2),encoding='utf-8')
def jl(p,x):Path(p).write_text(''.join(json.dumps(y,ensure_ascii=False)+'\n' for y in x),encoding='utf-8')
PROMPT='''Review Vietnamese road-law source-relative coverage extraction. Source is the supplied immutable body only; heading is scope context, never evidence for missing obligations. No certification of current legal validity or TRAIN eligibility. Evaluate EVERY unit fact against body: actor, action, polarity, conditions, thresholds/units, exceptions, enumeration scope and actual road domain. A narrow fact covering one point can pass; do not claim it covers the full list. Generic topics, unsupported actor or modified numerical condition fail. Amendment instructions may be valid source-relative units if concrete; headings/reference-only dependencies are not independent answer units. Administrative/validity text should be excluded from normative-road denominator (keep disposition). For EVERY body assess whether all independently useful substantive road answer units are represented by supplied facts; missing scope/nearby context => unresolved, never complete. Return JSON only {"units":[{"id":"...","verdict":"supported|unsupported|unresolved|exclude_non_normative|exclude_nonroad","reason":"short precise Vietnamese reason","evidence":"exact contiguous body substring (required for supported)","actor_scope":true,"polarity_conditions_numbers":true,"enumeration_scope":true,"road_domain":true}],"bodies":[{"id":"...","verdict":"complete_local|gap|excluded_locator|excluded_dependency|excluded_non_normative|unresolved","reason":"specific missing fact or reason"}]}. Booleans must be literal. A body complete_local means only supplied local body, never whole article/corpus. Do not silently repair.\n'''
def prepare():
 s=ROOT/'reports/question-pool-supported-split-proof-v1';m=read(s/'manifest.json');checks=[]
 for p,v in m['inputs'].items():
  expected=v if isinstance(v,str) else v['sha256'];checks.append({'path':p,'expected':expected,'actual':sha(p),'match':sha(p)==expected})
 assert all(c['match'] for c in checks)
 q=rows(s/'quarantined40.jsonl');eligible=rows(s/'eligible138.jsonl');assert not {r['id'] for r in q}&{r['id'] for r in eligible}
 blocks=[]
 for r in q:
  blocks.append({**r,'previous_proof_sha256':sha(s/'quarantined40.jsonl'),'reviewer':'Codex /root/source_coverage_risks','disposition':'excluded_from_all_dataset_splits_pending_relation_closure','dataset_eligible':False,'positive_eligible':False,'negative_eligible':False,'train_admitted':False,'effective_exclusion':{'by_id':r['id'],'by_family':r['canonical_family'],'scope':'current supported178 derivative; source text retained'},'verified_findings':{'direct_gold_match':r['direct_gold_registry_match'],'protected_components':r['protected_component_matches'],'current_admission_decisions':r['latest_admission_family_decisions']},'required_evidence_to_release':'new reconciled article/document relation component and protected Gold registry closure; no automatic release by correct quote'})
 jl(OUT/'source-block-ledger.jsonl',blocks);jl(OUT/'dataset-source-eligible138.jsonl',[{**r,'source_block_ledger_sha256':sha(OUT/'source-block-ledger.jsonl'),'train_admitted':False,'other_label_gates_pending':True} for r in eligible]);write(OUT/'source-input-verification.json',checks)
 write(OUT/'source-summary.json',{'supported':178,'explicitly_excluded':40,'excluded_families':len({r['canonical_family'] for r in q}),'source_only_eligible':138,'input_hash_checks':len(checks),'hash_errors':0,'direct_gold_match':sum(r['direct_gold_registry_match'] for r in q),'relation_resolution':'not newly resolved; containment enforced by perID/family exclusion derivative','current_validity_certified':False,'train_admitted':False})
 base=ROOT/'reports/question-pool-coverage-receipt-ledger-v1';units=rows(base/'units.silver.jsonl');ds=rows(base/'body-dispositions.jsonl');orig=read(BUD/'coverage-full92-v11-execution-v3_4b/packets.json');bybody={}
 for p in orig:
  for b in p['bodies']:bybody[(p['id'],b['unit_id'])]=(p,b)
 grouped=defaultdict(list)
 for u in units:grouped[(u['packet_id'],u['source_unit_id'])].append(u)
 bodies=[]
 for d in ds:
  p,b=bybody[(d['packet_id'],d['source_unit_id'])];assert hashlib.sha256(b['text'].encode()).hexdigest()==b['body_sha256']
  us=grouped[(d['packet_id'],d['source_unit_id'])];bodies.append({'id':d['packet_id']+'|'+d['source_unit_id'],'canonical_family':p['canonical_family'],'body_sha256':b['body_sha256'],'body':b['text'],'heading_context':b['source_records'][0].get('heading_chain',[]),'extracted_disposition':d['status'],'units':[{'id':u['stable_unit_id'],'fact':u['fact'],'classification':u['classification'],'claimed_road_domain':u['road_domain']} for u in us]})
 batches=[bodies[i:i+6] for i in range(0,len(bodies),6)]
 jl(OUT/'semantic-review-packets.jsonl',[{'batch':i,'bodies':b,'packet_sha256':h(b),'prompt_sha256':hashlib.sha256((PROMPT+json.dumps(b,ensure_ascii=False)).encode()).hexdigest()} for i,b in enumerate(batches)])
 prior=[read(p) for p in BUD.rglob('*.request.json')];reservation=sum(len((PROMPT+json.dumps(b,ensure_ascii=False)).encode())+8024 for b in batches)
 pre={'prior_requests':len(prior),'prior_reservations':sum(r['reservation'] for r in prior),'planned_requests':len(batches),'planned_reservations':reservation,'labels_reserved_requests':75,'labels_reserved_tokens':1800000,'request_limit':700,'token_reservation_limit':15000000,'feasible_with_label_priority':len(prior)+len(batches)+75<=700 and sum(r['reservation'] for r in prior)+reservation+1800000<=15000000,'bodies':len(bodies),'units':len(units),'families':len({b['canonical_family'] for b in bodies}),'denominator_scope':'bounded92 source-relative families; not whole corpus','train_admitted':False}
 write(OUT/'preflight.json',pre);write(OUT/'prompt.json',{'prompt':PROMPT});print(json.dumps(pre))
def run():
 from tools.data.question_pool_worker_route import make_client
 import contextlib,os,time
 @contextlib.contextmanager
 def provider_lock(root):
  lock=root/'.api-reservation.lock';start=time.monotonic()
  while True:
   try:fd=os.open(lock,os.O_CREAT|os.O_EXCL|os.O_WRONLY);break
   except FileExistsError:
    if time.monotonic()-start>700:raise RuntimeError('legitimate_lock_wait_timeout_no_provider_attempt')
    time.sleep(0.01)
  try:
   os.write(fd,json.dumps({'pid':os.getpid(),'worker':'coverage_semantic_risk'}).encode());os.close(fd);yield
  finally:lock.unlink()
 packets=rows(OUT/'semantic-review-packets.jsonl');pre=read(OUT/'preflight.json');assert pre['feasible_with_label_priority']
 client=make_client(BUD/'coverage-semantic-risk-v3/raw',BUD,{'request_limit':700,'token_reservation_limit':15000000,'authorization':'2026-10-30 root approved smaller retry and 700 cumulative request cap; shared history retained; no training'})
 entries=rows(OUT/'attempts.jsonl') if (OUT/'attempts.jsonl').exists() else []
 for p in packets:
  if any(e['batch']==p['batch'] for e in entries):continue
  prompt=PROMPT+json.dumps(p['bodies'],ensure_ascii=False)
  with provider_lock(BUD):raw,name=client.request(prompt)
  rp=client.root/(name+'.json');entry={'batch':p['batch'],'packet_sha256':p['packet_sha256'],'prompt_sha256':p['prompt_sha256'],'raw':str(rp),'raw_sha256':sha(rp),'ok':raw.get('ok') is True,'actual_model':raw.get('actual_model'),'response':raw.get('response'),'error':raw.get('error')};entries.append(entry);jl(OUT/'attempts.jsonl',entries)
  print(json.dumps({'batch':p['batch'],'ok':entry['ok'],'actual_model':entry['actual_model']}),flush=True)
  import subprocess
  checked=subprocess.run([sys.executable,str(OUT/'verify.py')],capture_output=True,text=True)
  if checked.returncode:raise RuntimeError('durable_semantic_checkpoint_verifier_failed:'+checked.stderr[:200])
  report=read(OUT/'coverage-summary.json')
  if report['errors']:break
  if not entry['ok'] or sys.argv[-1]=='pilot':break
  time.sleep(1.2)
if __name__=='__main__':prepare() if sys.argv[-1]=='prepare' else run()




