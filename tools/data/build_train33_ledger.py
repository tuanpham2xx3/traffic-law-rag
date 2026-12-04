"""Account for all33 instruments without weakening any protected split."""
from __future__ import annotations
import json,hashlib
from collections import Counter,defaultdict
from pathlib import Path
from tools.data.source_relative_split_audit import graph_components,base_doc
from tools.data.amendment_train_promotion import _verify_manifest
ROOT=Path(__file__).resolve().parents[2]
H=ROOT/'reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1'
PACKAGE=ROOT/'reports/train332-recovery-v4'
BUNDLE=ROOT/'data/laws/unified37/v1'
OUT=ROOT/'reports/train33-eligibility-ledger-v4'
P1=ROOT/'reports/reranker-balanced-v1/P1-split-v3'
PROTECTED={'gold_blocked','heldout','validation','test'}
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_text(encoding='utf-8'))
def rows(p):return [json.loads(s) for s in p.read_text(encoding='utf-8').splitlines() if s.strip()]
def write(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
def run():
 if OUT.exists():raise FileExistsError(OUT)
 if _verify_manifest(ROOT,PACKAGE):raise ValueError('corrective_package_integrity')
 sources=rows(BUNDLE/'sources.jsonl');bydoc=defaultdict(list)
 for r in sources:
  md=BUNDLE/r['markdown_path']
  if sha(md)!=r['markdown_sha256']:raise ValueError('markdown_source_hash:'+r['source_id'])
  for p in r['pdf_bindings']:
   if sha(BUNDLE/p['path'])!=p['sha256']:raise ValueError('pdf_source_hash:'+r['source_id'])
  bydoc[r['canonical_instrument_id']].append(r)
 if len(sources)!=37 or len(bydoc)!=33:raise ValueError('source_universe')
 splits=read(PACKAGE/'split-decisions.json');families=defaultdict(lambda:defaultdict(set))
 protected=set()
 for r in splits:
  f=r.get('canonical_family')
  if f:
   families[base_doc(f.split('::')[0])][r['split']].add(f)
   if r['split'] in PROTECTED:protected.add(f)
 for c in read(P1/'component-registry.json'):
  protected.update(c.get('gold_members',[]))
  if c.get('split') in PROTECTED:protected.update(c.get('families',[]))
 protected.update(c['canonical_family'] for r in rows(H/'eval-rebind-v8/candidate-pairs.jsonl') for c in r.get('candidates',[]) if c.get('canonical_family'))
 protected_docs={base_doc(f.split('::')[0]) for f in protected}
 owners,groups=graph_components(read(H/'final-acceptance-v13/all-edge-dispositions.json'))
 train=rows(PACKAGE/'train.jsonl');counts=Counter(base_doc(r['canonical_family'].split('::')[0]) for r in train)
 ledger=[];allocations=[]
 for d,src in sorted(bydoc.items()):
  component=owners.get(d,'source-doc-group::'+d);members=groups.get(component,{d});witnesses=sorted(members&protected_docs)
  unprotected_quarantine=sorted(f for f in families[d].get('quarantine',[]) if f not in protected)
  available=[] if witnesses else unprotected_quarantine
  disposition='represented_existing_train' if counts[d] else 'protected_or_relation_protected' if witnesses or any(families[d].get(k) for k in PROTECTED) else 'eligible_source_review_required' if available else 'no_mapped_family_requires_source_review'
  entry={'instrument':d,'source_ids':[r['source_id'] for r in src],'origin':src[0]['origin'],'sources':[{'markdown_path':r['markdown_path'],'markdown_sha256':r['markdown_sha256'],'pdf_sha256s':[p['sha256'] for p in r['pdf_bindings']]} for r in src],
         'train_queries':counts[d],'disposition':disposition,'family_split_counts':{k:len(v) for k,v in families[d].items()},'relation_component':component,'relation_documents':sorted(members),'protected_document_witnesses':witnesses,'unprotected_quarantine_families_before_relation_closure':unprotected_quarantine,'permissible_new_question_families_after_relation_closure':available,'new_question_quota':min(4,len(available)) if counts[d]==0 else 0,'protected_policy_changed':False}
  ledger.append(entry)
  if entry['new_question_quota']:allocations.append({'instrument':d,'quota':entry['new_question_quota'],'families':available[:entry['new_question_quota']],'train_admitted':False})
 OUT.mkdir(parents=True);write(OUT/'instrument-ledger.json',ledger);write(OUT/'question-allocation.json',allocations)
 summary={'gate':'PASS_UNIFIED33_DISPOSITION_LEDGER','source_files_verified':37,'logical_instruments':33,'instruments_with_explicit_disposition':len(ledger),'represented_train_instruments':sum(r['train_queries']>0 for r in ledger),'disposition_counts':dict(Counter(r['disposition'] for r in ledger)),'new_question_quota':sum(r['quota'] for r in allocations),'allocation_gate':'NO_ADDITIONAL_QUESTIONS_WITH_CURRENT_LOCKED_SPLIT' if not allocations else 'SOURCE_AND_FACT_REVIEW_REQUIRED','protected_policy_changed':False,'model_trained':False,'next_step':'training_only_negative_retrieval_review'}
 write(OUT/'summary.json',summary)
 inputs=[PACKAGE/'manifest.json',PACKAGE/'train.jsonl',PACKAGE/'split-decisions.json',P1/'component-registry.json',BUNDLE/'sources.jsonl',BUNDLE/'source-manifest.json',H/'final-acceptance-v13/all-edge-dispositions.json',H/'eval-rebind-v8/candidate-pairs.jsonl',Path(__file__).resolve()]
 write(OUT/'manifest.json',{'inputs':{str(p):sha(p) for p in inputs},'outputs':{p.name:sha(p) for p in OUT.iterdir() if p.is_file()},'protected_policy_changed':False})
 if _verify_manifest(ROOT,OUT):raise ValueError('ledger_manifest')
 print(json.dumps(summary,ensure_ascii=False,indent=2))
if __name__=='__main__':run()
