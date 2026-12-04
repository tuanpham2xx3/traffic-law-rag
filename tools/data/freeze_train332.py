"""Admit only manually reviewed mined negatives into the corrected derivative."""
from __future__ import annotations
import copy,hashlib,json
from collections import Counter
from pathlib import Path
from tokenizers import Tokenizer
from tools.data.amendment_train_promotion import _verify_manifest
from tools.data.source_relative_negative_wave import validate_negative
from tools.data.source_relative_split_audit import graph_components,base_doc
ROOT=Path(__file__).resolve().parents[2]
H=ROOT/'reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1'
DATA=ROOT/'reports/train332-recovery-v4'
LEDGER=ROOT/'reports/train33-eligibility-ledger-v4'
MINE=ROOT/'reports/train332-negative-mining-v2'
REVIEW=ROOT/'reports/train332-mined-negative-review-v2'
OUT=ROOT/'reports/train332-freeze-v1'
TOKENIZER=Path('C:/PROJECT/GP-corpus-clean-v2/models/legal-reranker-v2-int8/tokenizer.json')
CORE=ROOT/'reports/reranker-source-correction-20261027/candidate-v5/source-corpus.candidate.jsonl'
def read(p):return json.loads(p.read_text(encoding='utf-8'))
def rows(p):return [json.loads(s) for s in p.read_text(encoding='utf-8').splitlines() if s.strip()]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def digest(x):return hashlib.sha256(json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def text(c):return c.get('candidate_passage_visible') or c.get('passage') or ''
def cid(c):return c.get('chunk_id') or c.get('candidate_chunk_id') or c.get('positive_chunk_id')
def write(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
def jsonl(p,x):p.write_text(''.join(json.dumps(r,ensure_ascii=False,sort_keys=True)+'\n' for r in x),encoding='utf-8')
def run():
 if OUT.exists():raise FileExistsError(OUT)
 for p in [DATA,LEDGER,MINE,REVIEW]:
  if _verify_manifest(ROOT,p):raise ValueError('input_manifest:'+str(p))
 data=rows(DATA/'train.jsonl');byid={r['id']:r for r in data}
 slate={r['review_id']:r for r in rows(MINE/'review-slate50.jsonl')};pool={r['chunk_id']:r for r in rows(MINE/'train-only-chunks.jsonl')}
 core={r['chunk_id']:r for r in rows(CORE)};split={r['chunk_id']:r for r in read(DATA/'split-decisions.json')}
 tok=Tokenizer.from_file(str(TOKENIZER));tok.no_truncation();receipts=[]
 owners,_=graph_components(read(H/'final-acceptance-v13/all-edge-dispositions.json'))
 for receipt in rows(REVIEW/'reviews.jsonl'):
  if receipt['verdict']!='PASS_ZERO_FACT_NEGATIVE':continue
  candidate=slate[receipt['review_id']];r=byid[receipt['query_id']];source=pool[receipt['candidate_chunk_id']]
  if digest(r['required_facts'])!=receipt['fact_revision_sha256']:raise ValueError('fact_revision_changed:'+r['id'])
  if hashlib.sha256(candidate['candidate_text'].encode()).hexdigest()!=receipt['candidate_passage_sha256']:raise ValueError('reviewed_passage_changed')
  k=source['chunk_id'];w=split.get(k)
  if not w or w['split']!='train' or w['canonical_family']!=source['canonical_family']:raise ValueError('new_negative_split:'+r['id'])
  body=candidate['candidate_text'];tokens=len(tok.encode(r['query'],body).ids)
  if tokens>384:raise ValueError('negative_pair384')
  c={k:copy.deepcopy(v) for k,v in source.items() if k!='text'}
  if not source.get('source_revision_sha256'):
   snap=core.get(k)
   if not snap or snap['text']!=body:raise ValueError('legacy_negative_source')
   c['source_locator']={'source_md':source.get('source_md'),'page_start':source.get('page_start'),'page_end':source.get('page_end')}
   c.pop('source_md',None);c['source_sha256']=hashlib.sha256(body.encode()).hexdigest();c['source_snapshot_path']=str(CORE.relative_to(ROOT))
  else:
   md=ROOT/source['source_md']
   if sha(md)!=source['source_revision_sha256']:raise ValueError('negative_markdown_hash')
  doc=base_doc(source['canonical_family'].split('::')[0])
  c.update(label='negative',verified=True,verified_negative=True,uncertain=False,passage=body,candidate_passage_visible=body,
   query=r['query'],fact_revision_sha256=digest(r['required_facts']),fact_strings=[f['fact'] for f in r['required_facts']],facts_supported=[False]*len(r['required_facts']),supported_fact_indexes=[],
   per_fact_reasons=receipt['per_fact_reasons'],reason=receipt['reason'],pair_tokens=tokens,candidate_split='train',current_split='train',train_admitted=True,
   difficulty='runtime_retrieved_top5_reviewed_zero_fact',mining_method='bm25_safe_router_on_isolated_train_only_index',runtime_rank=receipt['runtime_rank'],
   mining_pool_manifest_sha256=sha(MINE/'manifest.json'),review_receipt_sha256=digest(receipt),reviewer='Codex /root',independent_review=False,
   source_group=owners.get(doc,'source-doc-group::'+doc),source_group_basis='actual_candidate_document_relation_component')
  issues=validate_negative(c,r['required_facts'],digest(r['required_facts']))
  if issues:raise ValueError({'negative_gate':r['id'],'issues':issues})
  if any(' '.join(text(n).split()).casefold()==' '.join(body.split()).casefold() for n in r['verified_negatives']):raise ValueError('duplicate_new_negative')
  oldindex=min(range(len(r['verified_negatives'])),key=lambda i:('easy' not in str(r['verified_negatives'][i].get('difficulty') or r['verified_negatives'][i].get('mining_kind') or ''),i))
  replaced=r['verified_negatives'][oldindex];r['verified_negatives'][oldindex]=c;r['candidates']=[copy.deepcopy(r['positive']),*copy.deepcopy(r['verified_negatives'])]
  r['freeze_revision']=OUT.name
  receipts.append({'query_id':r['id'],'replaced_negative_index':oldindex,'old_chunk_id':cid(replaced),'new_chunk_id':k,'new_negative':c,'review_id':receipt['review_id'],'review_receipt_sha256':digest(receipt),'wording_recheck':'Same reviewed intent/facts; current full-diacritic query used for pair384.','verdict':'PASS_ZERO_FACT_AND_TRAIN_SPLIT'})
 if len(receipts)!=33:raise ValueError('accepted_count')
 pairs=[]
 for r in data:
  for i,c in enumerate([r['positive'],*r['verified_negatives']]):
   if split[cid(c)]['split']!='train':raise ValueError('final_actual_candidate_split')
   if len(tok.encode(r['query'],text(c)).ids)>384:raise ValueError('final_pair384')
   pairs.append({'query_id':r['id'],'query':r['query'],'passage':text(c),'label':1.0 if i==0 else 0.0})
 if len(data)!=332 or len(pairs)!=1041:raise ValueError('final_counts')
 OUT.mkdir(parents=True);jsonl(OUT/'train.jsonl',data);jsonl(OUT/'training-pairs.jsonl',pairs);jsonl(OUT/'mined-negative-admission-receipts.jsonl',receipts)
 for name in ['split-decisions.json','family-component-registry.json','split-isolation-audit.json','source-context-receipts.jsonl','regression-checks.json']:(OUT/name).write_bytes((DATA/name).read_bytes())
 summary={'gate':'PASS_FROZEN_TRAIN332_CORRECTED_AND_MINED','queries':len(data),'training_pairs':len(pairs),'positive_pairs':len(data),'negative_pairs':len(pairs)-len(data),'new_runtime_mined_verified_negatives':len(receipts),'reviewed_candidates':50,'rejected_or_uncertain_candidates':17,'protected_policy_changed':False,'model_trained':False,'current_law_certified':False,'represented_instruments':18,'accounted_instruments':33,'new_question_generation_allowed':False,'review_is_independent':False,'limits':['Self-reviewed data, not certified zero semantic defects.','The mined ranks come from an isolated TRAIN-only index, not a serving-quality benchmark.','Model benefit must be measured on unchanged evaluation data.']}
 write(OUT/'summary.json',summary)
 generator=OUT/'generator.py';generator.write_bytes(Path(__file__).read_bytes())
 inputs=[DATA/'manifest.json',DATA/'train.jsonl',LEDGER/'manifest.json',MINE/'manifest.json',MINE/'review-slate50.jsonl',MINE/'train-only-chunks.jsonl',REVIEW/'manifest.json',REVIEW/'reviews.jsonl',TOKENIZER,CORE,generator]
 write(OUT/'manifest.json',{'inputs':{str(p):sha(p) for p in inputs},'outputs':{p.name:sha(p) for p in OUT.iterdir() if p.is_file()},'model_trained':False,'dataset_frozen':True})
 if _verify_manifest(ROOT,OUT):raise ValueError('output_manifest')
 print(json.dumps(summary,ensure_ascii=False,indent=2))
if __name__=='__main__':run()
