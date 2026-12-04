"""Run the runtime BM25-safe code against an isolated TRAIN-only index."""
from __future__ import annotations
import json,hashlib,re
from pathlib import Path
from collections import Counter
from tokenizers import Tokenizer
from traffic_rag.runtime.retriever import RuntimeRetriever,RuntimeRetrieverConfig
from tools.data.amendment_train_promotion import _verify_manifest
ROOT=Path(__file__).resolve().parents[2]
H=ROOT/'reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1'
DATA=ROOT/'reports/train332-recovery-v2'
OUT=ROOT/'reports/train332-negative-mining-v2'
TOKENIZER=Path('C:/PROJECT/GP-corpus-clean-v2/models/legal-reranker-v2-int8/tokenizer.json')
CORE=ROOT/'reports/reranker-source-correction-20261027/candidate-v5/source-corpus.candidate.jsonl'
def rows(p):return [json.loads(s) for s in p.read_text(encoding='utf-8').splitlines() if s.strip()]
def read(p):return json.loads(p.read_text(encoding='utf-8'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def norm(x):return ' '.join(re.sub(r'<!--[\s\S]*?-->',' ',x).casefold().split())
def text(c):return c.get('candidate_passage_visible') or c.get('passage') or ''
def cid(c):return c.get('chunk_id') or c.get('candidate_chunk_id') or c.get('positive_chunk_id')
def jsonl(p,rs):p.write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in rs),encoding='utf-8')
def write(p,r):p.write_text(json.dumps(r,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
def run():
 if OUT.exists():raise FileExistsError(OUT)
 if _verify_manifest(ROOT,DATA):raise ValueError('data_manifest')
 data=rows(DATA/'train.jsonl');dec={r['chunk_id']:r for r in read(DATA/'split-decisions.json')}
 tokenizer=Tokenizer.from_file(str(TOKENIZER));tokenizer.no_truncation()
 allchunks=rows(CORE)+rows(H/'train-chunk-revision-v2/chunks.jsonl');pool={};excluded=Counter()
 for c in allchunks:
  d=dec.get(c['chunk_id'])
  if not d or d['split']!='train':continue
  n=len(tokenizer.encode(c['text'],add_special_tokens=False).ids)
  if n<20 or n>280:excluded['outside_20_280_token_pool_budget']+=1;continue
  if c.get('source_revision_sha256') and c.get('source_md'):
   s=(ROOT/c['source_md']).read_text(encoding='utf-8');prefix=re.split(r'(?mi)^\s*(?:#{1,6}\s*)?Phụ lục\s+[IVXLC0-9]+\s*$',s,maxsplit=1)[0]
   if norm(c['text']) not in norm(prefix):excluded['not_contiguous_in_main_legal_body']+=1;continue
  pool[c['chunk_id']]={**c,'canonical_family':d['canonical_family']}
 for r in data:
  for i,c in enumerate([r['positive'],*r['verified_negatives']]):
   k=cid(c);f=c.get('canonical_family') or c.get('candidate_family') or r['canonical_family']
   if k not in dec or dec[k]['split']!='train':raise ValueError('candidate_not_in_merged_train_ledger:'+r['id'])
   if i and k in pool:continue
   pool[k]={**pool.get(k,{}),'chunk_id':k,'doc_id':f.split('::')[0],'canonical_family':f,'text':text(c),'article_path':c.get('article_path') or pool.get(k,{}).get('article_path',{}),'source_md':c.get('source_md'),'source_revision_sha256':c.get('source_revision_sha256'),'source_snapshot_sha256':c.get('source_sha256'),'page_start':c.get('page_start'),'page_end':c.get('page_end')}
 OUT.mkdir(parents=True);corpus=OUT/'train-only-chunks.jsonl';jsonl(corpus,list(pool.values()))
 retriever=RuntimeRetriever(RuntimeRetrieverConfig(variant='bm25_safe_router',chunks_path=corpus,top_k=10,candidate_k=50,reranker_enabled=False))
 results=[];queue=[];known=[]
 for r in data:
  output=retriever.retrieve(r['query']);candidates=output['candidate_pool'];pk=cid(r['positive']);existing={norm(text(c)) for c in r['verified_negatives']}
  ranks=[c['rank'] for c in candidates if c['chunk_id']==pk]
  results.append({'id':r['id'],'query':r['query'],'positive_chunk_id':pk,'positive_rank':min(ranks) if ranks else None,'retriever_variant':output['retriever_variant'],'candidate_pool':candidates,'latency_ms':output['latency_ms']})
  chosen=0
  for candidate in candidates:
   c=pool[candidate['chunk_id']];body=c['text'];tokens=len(tokenizer.encode(r['query'],body).ids)
   if candidate['chunk_id']==pk or norm(body)==norm(text(r['positive'])) or tokens>384:continue
   if norm(body) in existing:
    known.append({'query_id':r['id'],'candidate_chunk_id':c['chunk_id'],'runtime_rank':candidate['rank'],'score':candidate['score'],'existing_verified_negative':True});continue
   if any(len(norm(f['quote']))>25 and norm(f['quote']) in norm(body) for f in r['required_facts']):continue
   if chosen>=3:continue
   queue.append({'review_id':f"{r['id']}::{candidate['chunk_id']}",'query_id':r['id'],'query':r['query'],'required_facts':r['required_facts'],'candidate_chunk_id':c['chunk_id'],'candidate_family':c['canonical_family'],'candidate_text':body,'candidate_source_md':c.get('source_md'),'candidate_source_sha256':c.get('source_revision_sha256') or c.get('source_snapshot_sha256'),'rank':candidate['rank'],'score':candidate['score'],'same_family':c['canonical_family']==r['canonical_family'],'pair_tokens':tokens,'split_witness':dec[c['chunk_id']],'label':None,'review_status':'PENDING_FACT_REVIEW'})
   chosen+=1
 jsonl(OUT/'retrieval-pools.jsonl',results);jsonl(OUT/'candidate-review-queue.jsonl',queue);jsonl(OUT/'retrieved-known-negatives.jsonl',known)
 # Pick a bounded fresh review slate, one candidate per query with document spread.
 first={}
 for r in queue:first.setdefault(r['query_id'],r)
 remaining=list(first.values());slate=[];docs=Counter()
 while remaining and len(slate)<50:
  best=min(remaining,key=lambda r:(docs[r['candidate_family'].split('::')[0]],not r['same_family'],r['rank'],r['query_id']))
  slate.append(best);docs[best['candidate_family'].split('::')[0]]+=1;remaining.remove(best)
 jsonl(OUT/'review-slate50.jsonl',slate)
 summary={'gate':'PASS_TRAIN_ONLY_RETRIEVAL_PENDING_LABEL_REVIEW','queries':len(results),'indexed_chunks':len(pool),'candidate_reviews_pending':len(queue),'bounded_review_slate':len(slate),'known_verified_negatives_found_in_top50':len(known),'positive_reference_found_top50':sum(r['positive_rank'] is not None for r in results),'pool_exclusions':dict(excluded),'retriever':'RuntimeRetriever/bm25_safe_router','scope':'isolated train-only index; not a serving benchmark','new_negative_labels_admitted':0,'provider_calls':0}
 write(OUT/'summary.json',summary)
 inputs=[DATA/'manifest.json',DATA/'train.jsonl',DATA/'split-decisions.json',CORE,H/'train-chunk-revision-v2/chunks.jsonl',TOKENIZER,Path(__file__).resolve(),ROOT/'traffic_rag/runtime/retriever.py',ROOT/'traffic_corpus/chunking/bm25.py']
 write(OUT/'manifest.json',{'inputs':{str(p):sha(p) for p in inputs},'outputs':{p.name:sha(p) for p in OUT.iterdir() if p.is_file()},'new_labels_admitted':False})
 print(json.dumps(summary,ensure_ascii=False,indent=2))
if __name__=='__main__':run()
