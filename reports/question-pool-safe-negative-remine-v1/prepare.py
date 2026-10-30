import hashlib,json,re,sys
from collections import Counter
from pathlib import Path
from tokenizers import Tokenizer
from tools.data.question_pool_admission_guard import load_source_gate

ROOT=Path('.').resolve(); OUT=ROOT/'reports/question-pool-safe-negative-remine-v1'
CHUNKS=ROOT/'reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1/train-chunk-revision-v2/chunks.jsonl'
JOBS=ROOT/'reports/question-pool-current-label-preparedness-v1/minimum-current-rejudge-jobs.jsonl'
LEDGER=ROOT/'reports/question-pool-current-label-ledger-v1/per-question-ledger.jsonl'
TOK=Path('C:/PROJECT/GP-corpus-clean-v2/models/legal-reranker-v2-int8/tokenizer.json')
def sha_bytes(b):return hashlib.sha256(b).hexdigest()
def sha_file(p):return sha_bytes(Path(p).read_bytes())
def digest(v):return sha_bytes(json.dumps(v,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode())
def save(n,v): (OUT/n).write_text(json.dumps(v,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
g=load_source_gate(ROOT)
rows={r['chunk_id']:r for r in map(json.loads,CHUNKS.read_text(encoding='utf8').splitlines())}
tok=Tokenizer.from_file(str(TOK)); tok.enable_truncation(max_length=384,strategy='longest_first')
source_pool=[]; rejects=Counter()
for cid,d in g.chunks.items():
 r=rows.get(cid)
 if not r: rejects['chunk_revision_missing']+=1; continue
 md=Path(r['source_md'])
 if not md.exists(): rejects['source_md_missing']+=1; continue
 if sha_file(md)!=r.get('source_revision_sha256'): rejects['source_revision_hash_mismatch']+=1; continue
 body=md.read_text(encoding='utf8'); text=r.get('text')
 if not isinstance(text,str) or not text or text not in body: rejects['exact_source_body_missing']+=1; continue
 if d.get('train_admitted') is not True or d.get('split')!='train' or not (d.get('source_group_id') or d.get('component_id')): rejects['sourcegate_split_mismatch']+=1; continue
 try:g.require({'id':next(iter(g.eligible)),'canonical_family':g.eligible[next(iter(g.eligible))]['canonical_family'],'fact_revision_sha256':g.eligible[next(iter(g.eligible))]['fact_revision_sha256'],'positive_packet_sha256':g.eligible[next(iter(g.eligible))]['positive_packet_sha256']},role='negative',sources=[{'id':cid,'chunk_id':cid,'canonical_family':d['canonical_family'],'source_group_id':d.get('source_group_id') or d.get('component_id')}])
 except Exception as e:
  if str(e).startswith('source_id_unknown'):pass
  else: rejects['sourcegate_candidate_reject:'+str(e)]+=1;continue
 source_pool.append({'chunk_id':cid,'canonical_family':d['canonical_family'],'source_group_id':d.get('source_group_id') or d.get('component_id'),'source_md':md.as_posix(),'source_revision_sha256':r['source_revision_sha256'],'source_file_sha256':sha_file(md),'source_train_admitted':True,'source_split':'train','text':text,'text_sha256':sha_bytes(text.encode()),'page_start':r.get('page_start'),'page_end':r.get('page_end')})
# Candidate-specific SourceGate validation is done using each eligible query as the proof anchor.
# Verify mappings and source body are current and exact before ranking.
if not source_pool: raise SystemExit('STOP_NO_SOURCE_BACKED_POOL')
queries={}
eligible=g.eligible
positive_packets={r['id']:r for r in map(json.loads,(ROOT/'reports/question-pool-semantic-review-v1/packets-v2/packets.jsonl').read_text(encoding='utf8').splitlines())}
ledger={r['id']:r for r in map(json.loads,LEDGER.read_text(encoding='utf8').splitlines())}
for qid,proof in eligible.items():
 p=positive_packets.get(qid)
 if not p or p.get('packet_sha256')!=proof.get('positive_packet_sha256') or p.get('fact_revision_sha256')!=proof.get('fact_revision_sha256'):
  raise SystemExit('STOP_POSITIVE_PACKET_BINDING:'+qid)
 q={'id':qid,'canonical_family':proof['canonical_family'],'query_id':qid,'query':p['query'],'required_facts':[f['fact'] for f in p['facts']],'fact_revision_sha256':proof['fact_revision_sha256'],'positive_packet_sha256':proof['positive_packet_sha256'],'positive_family':p.get('source',{}).get('canonical_family'),'positive_chunk_id':p.get('source',{}).get('chunk_id'),'packet':p}
 q['deficit']=max(0,2-ledger[qid]['unique_current_negative_count'])
 if q['deficit']:queries[qid]=q
ledger={r['id']:r for r in map(json.loads,LEDGER.read_text(encoding='utf8').splitlines())}
# Existing selected negatives excluded by exact body hash.
for qid,q in queries.items():
 q['current_negative_hashes']={sha_bytes(n['passage'].encode()) for n in ledger.get(qid,{}).get('negatives',[]) if n.get('label')=='negative' and isinstance(n.get('passage'),str)}
 q['deficit']=max(0,2-sum(1 for n in ledger.get(qid,{}).get('negatives',[]) if n.get('label')=='negative'))
# Keep only deficient queries in natural current ledger order; allocate source candidates by weighted lexical relatedness.
stop=set('the a an to of and or in on for from with by at as if then than is are be was were this that what which how when where why does do did must should can may under according pursuant theo quy định khoản điều điểm nghị định văn bản luật nếu phải gồm được các những nào gì về tại'.split())
def terms(s): return [x for x in re.findall(r'(?u)\b[\w]+\b',s.lower()) if len(x)>1 and x not in stop]
def score(q,c):
 qt=set(terms(q['query']+' '+' '.join(q['required_facts'])))
 ct=set(terms(c['text']))
 overlap=qt&ct
 # reward topical lexical neighbors but temper duplicate overlap; exact quote matches rank high for manual exclusion
 return (len(overlap),len(overlap)/(max(1,len(qt))**0.5),len(c['text']))
packets=[]; dispositions=[]
for qid,q in queries.items():
 if not q['deficit']: continue
 ranked=[]
 for c in source_pool:
  if c['canonical_family'] in {q['canonical_family'],q.get('positive_family')} or c['chunk_id']==q.get('positive_chunk_id'): continue
  if sha_bytes(c['text'].encode()) in q['current_negative_hashes']: continue
  if len(c['text'])<45: continue
  e=tok.encode(q['query'],c['text']); ends={s:max((b for seq,(a,b) in zip(e.sequence_ids,e.offsets) if seq==s and b>a),default=0) for s in (0,1)}
  if ends[0]!=len(q['query']) or not ends[1]: continue
  visible=c['text'][:ends[1]]
  if any(f in visible for f in q['required_facts']): continue
  pscore=score(q,c)
  if pscore[0]==0: continue
  ranked.append((pscore,c,e,ends,visible))
 ranked.sort(key=lambda x:(x[0][0],x[0][1],-abs(len(x[1]['text'])-400)),reverse=True)
 chosen=[]; families=set(); visible_hashes=set()
 for cand in ranked:
  _,c,e,ends,visible=cand; h=sha_bytes(visible.encode())
  if h in visible_hashes: continue
  # spread candidates across different source family where possible
  if c['canonical_family'] in families and any(x[1]['canonical_family'] not in families for x in ranked): continue
  source={'id':c['chunk_id'],'chunk_id':c['chunk_id'],'canonical_family':c['canonical_family'],'source_group_id':c['source_group_id']}
  try:g.require(q,role='negative',sources=[source])
  except Exception as ex: dispositions.append({'query_id':qid,'chunk_id':c['chunk_id'],'disposition':'source_gate_rejected','reason':str(ex)});continue
  packet={'id':qid+'::source-safe-remine::'+str(len(chosen)),'query_id':qid,'query':q['query'],'required_facts':q['required_facts'],'fact_revision_sha256':q['fact_revision_sha256'],'positive_packet_sha256':q['positive_packet_sha256'],'candidate_chunk_id':c['chunk_id'],'candidate_family':c['canonical_family'],'source_group_id':c['source_group_id'],'source_md':c['source_md'],'source_revision_sha256':c['source_revision_sha256'],'source_file_sha256':c['source_file_sha256'],'candidate_train_admitted':c['source_train_admitted'],'candidate_split':c['source_split'],'candidate_source_text':c['text'],'candidate_source_text_sha256':c['text_sha256'],'candidate_passage_visible':visible,'candidate_visible_sha256':h,'pair_tokens':len(e.ids),'query_visible_sha256':sha_bytes(q['query'].encode()),'visible_char_end':ends[1],'source_span_literal_verified':True,'source_gate_receipt':g.require(q,role='negative',sources=[source]),'support_standard':'negative only if zero required facts, no partial/uncertain support, and no external context needed'}
  packets.append(packet);chosen.append(cand);families.add(c['canonical_family']);visible_hashes.add(h)
  if len(chosen)>=q['deficit']: break
 if len(chosen)<q['deficit']: raise SystemExit('STOP_SOURCE_CANDIDATE_SHORTFALL:'+qid+':'+str(len(chosen))+'/'+str(q['deficit']))
# Pilot first two deficit-2 queries, two candidates apiece; require at least four exact candidate packets.
byq={}
for p in packets:byq.setdefault(p['query_id'],[]).append(p)
pilot=[]
for qid,q in queries.items():
 if q['deficit']==2 and len(byq.get(qid,[]))==2:
  pilot.extend(byq[qid]);
  if len(pilot)>=4:break
if len(pilot)<4: raise SystemExit('STOP_PILOT_NOT_FEASIBLE')
(OUT/'packets.jsonl').write_text(''.join(json.dumps(p,ensure_ascii=False)+'\n' for p in packets),encoding='utf8')
(OUT/'pilot-packets.jsonl').write_text(''.join(json.dumps(p,ensure_ascii=False)+'\n' for p in pilot),encoding='utf8')
save('source-preflight.json',{'schema':'question-pool-safe-negative-remine-source-preflight-v1','query_count':len(queries),'deficit_queries':sum(q['deficit']>0 for q in queries.values()),'required_candidate_judgments':sum(q['deficit'] for q in queries.values()),'candidate_judgments_built':len(packets),'exact_source_candidate_pool':len(source_pool),'pool_families':len(set(c['canonical_family'] for c in source_pool)),'pool_groups':len(set(c['source_group_id'] for c in source_pool)),'source_rejections':dict(rejects),'pilot_query_ids':[p['query_id'] for p in pilot[::2]],'pilot_judgments':len(pilot),'pilot_call_count':2,'all_current_sourcegate_checked':True,'train_admitted':False,'source_gate_policy':'exact current g.chunks mapping only; candidate id/chunk/family/group + literal source text + current source file hash verified'})
inputs={str(CHUNKS.relative_to(ROOT)):sha_file(CHUNKS),str(JOBS.relative_to(ROOT)):sha_file(JOBS),str(LEDGER.relative_to(ROOT)):sha_file(LEDGER),str(TOK):sha_file(TOK)}
save('plan-input-hashes.json',inputs)
print(json.dumps({'source_pool':len(source_pool),'families':len(set(c['canonical_family'] for c in source_pool)),'queries':len(queries),'deficit_queries':sum(q['deficit']>0 for q in queries.values()),'judgments':len(packets),'pilot':len(pilot),'rejects':dict(rejects),'pilot_query_ids':[p['query_id'] for p in pilot[::2]]},ensure_ascii=False))


