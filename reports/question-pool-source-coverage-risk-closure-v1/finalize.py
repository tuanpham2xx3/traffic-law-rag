import json,hashlib
from pathlib import Path
from collections import Counter
R=Path('reports/question-pool-source-coverage-risk-closure-v1');S=Path('reports/question-pool-coverage-receipt-ledger-v1')
def read(p):return json.loads(Path(p).read_text(encoding='utf-8'))
def rows(p):return [json.loads(l) for l in Path(p).read_text(encoding='utf-8').splitlines() if l.strip()]
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def write(p,x):Path(p).write_text(json.dumps(x,ensure_ascii=False,indent=2),encoding='utf-8')
def jl(p,x):Path(p).write_text(''.join(json.dumps(y,ensure_ascii=False)+'\n' for y in x),encoding='utf-8')
units=rows(S/'units.silver.jsonl');disp=rows(S/'body-dispositions.jsonl');curu={};curb={};attempts=[];inputs={}
for rev in ['semantic-smaller-v2','semantic-retry3-v3']:
 d=R/rev
 for f in ['unit-verdicts.jsonl','body-verdicts.jsonl','attempts.jsonl']:
  if (d/f).exists():inputs[str(d/f)]=sha(d/f)
 if (d/'attempts.jsonl').exists():attempts+=rows(d/'attempts.jsonl')
 if (d/'unit-verdicts.jsonl').exists():
  for u in rows(d/'unit-verdicts.jsonl'):
   if u.get('schema_valid') is True:curu[u['id']]={**u,'derived_revision':rev}
 if (d/'body-verdicts.jsonl').exists():
  for b in rows(d/'body-verdicts.jsonl'):
   if b.get('schema_valid') is True:curb[b['id']]={**b,'derived_revision':rev}
finalu=[]
for u in units:
 v=curu.get(u['stable_unit_id'],{'id':u['stable_unit_id'],'verdict_effective':'unreviewed_blocked','reason':'No completed verified model semantic receipt for this exact source/fact revision.'})
 finalu.append({**v,'canonical_family':u['canonical_family'],'source_unit_id':u['source_unit_id'],'body_sha256':u['body_sha256'],'fact_sha256':hashlib.sha256(u['fact'].encode()).hexdigest(),'classification':u['classification'],'denominator_candidate':v.get('verdict_effective')=='supported' and u['classification']=='normative','denominator_certified':False,'dataset_eligible':False,'train_admitted':False})
finalb=[]
for b in disp:
 key=b['packet_id']+'|'+b['source_unit_id'];v=curb.get(key,{'id':key,'verdict_effective':'unreviewed_blocked','reason':'Local-body completeness not semantically certified.'});finalb.append({**v,'original_disposition':b['status'],'dataset_eligible':False,'denominator_certified':False,'train_admitted':False})
jl(R/'coverage-final-unit-ledger.jsonl',finalu);jl(R/'coverage-final-body-ledger.jsonl',finalb)
failed=[]
for folder in ['coverage-semantic-risk-v1/raw','coverage-semantic-risk-v2/raw','coverage-semantic-risk-v3/raw']:
 p=Path('reports/question-pool-semantic-review-v1')/folder
 if not p.exists():continue
 for f in p.glob('*.json'):inputs[str(f)]=sha(f)
 for f in p.glob('api-*.json'):
  if f.name.endswith(('.request.json','.wire.json')):continue
  raw=read(f);inputs[str(f)]=sha(f)
  if raw.get('ok') is not True:failed.append({'raw':str(f),'sha256':sha(f),'seconds':raw.get('seconds'),'timeout_seconds':raw.get('timeout_seconds'),'error':raw.get('error'),'wire_present':f.with_suffix('.wire.json').exists(),'reservation_retained':True})
summary={'gate':'STOP_NOT_MET_PROVIDER_LATENCY','scope':'613 extracted Silver facts /555 local bodies /92 already eligible families only; not whole-corpus denominator','unit_counts':dict(Counter(u['verdict_effective'] for u in finalu)),'body_counts':dict(Counter(b['verdict_effective'] for b in finalb)),'verified_semantic_units':len(curu),'verified_local_bodies':len(curb),'unassessed_units':len(units)-len(curu),'unassessed_bodies':len(disp)-len(curb),'all613_semantically_certified':False,'denominator':None,'whole_corpus_denominator_verified':False,'failed_provider_attempts':failed,'source40_effectively_excluded':True,'coverage_all_dataset_excluded':True,'train_admitted':False,'provider_latency_is_quota_evidence':False,'next_locked_action':'No coverage denominator or TRAIN promotion. Need a new preflight/review execution revision with reliable provider completion and exact semantic dispositions; all currently unassessed units stay excluded.'}
write(R/'coverage-final-summary.json',summary)
for p in [S/'units.silver.jsonl',S/'body-dispositions.jsonl',S/'manifest.json',Path('reports/question-pool-supported-split-proof-v1/manifest.json'),R/'semantic-smaller-v2/semantic-review-packets.jsonl',R/'semantic-retry3-v3/semantic-review-packets.jsonl',R/'semantic-smaller-v2/independent-pilot-assessment.json',Path('tools/data/question_pool_admission_guard.py')]:
 inputs[str(p)]=sha(p)
write(R/'final-manifest.json',{'inputs':inputs,'outputs':{str(R/n):sha(R/n) for n in ['source-block-ledger.jsonl','dataset-source-eligible138.jsonl','source-summary.json','source-input-verification.json','coverage-final-unit-ledger.jsonl','coverage-final-body-ledger.jsonl','coverage-final-summary.json','admission-enforcement-check.json','README.md','finalize.py','semantic-smaller-v2/review.py','semantic-smaller-v2/verify.py','semantic-retry3-v3/review.py','semantic-retry3-v3/verify.py']}})
print(json.dumps(summary))


