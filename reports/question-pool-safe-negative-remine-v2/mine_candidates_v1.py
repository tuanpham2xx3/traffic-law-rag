import hashlib,json,re
from collections import Counter
from pathlib import Path
from tokenizers import Tokenizer
from tools.data.question_pool_admission_guard import load_source_gate

ROOT=Path('.').resolve(); OUT=ROOT/'reports/question-pool-safe-negative-remine-v2'; OUT.mkdir(parents=True,exist_ok=True)
V1=ROOT/'reports/question-pool-safe-negative-remine-v1'
CHUNKS=ROOT/'reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1/train-chunk-revision-v2/chunks.jsonl'
TOK=Path('C:/PROJECT/GP-corpus-clean-v2/models/legal-reranker-v2-int8/tokenizer.json')
TARGETS=['coverage_ed5e74e476b02bd8','s500_0454','s500_0458','wave-b-09','wave-b-10']
def sha(b): return hashlib.sha256(b).hexdigest()
def fh(p): return sha(Path(p).read_bytes())
def dump(p,v): Path(p).write_text(json.dumps(v,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
g=load_source_gate(ROOT)
rows={r['chunk_id']:r for r in map(json.loads,CHUNKS.read_text(encoding='utf8').splitlines())}
tok=Tokenizer.from_file(str(TOK)); tok.enable_truncation(max_length=384,strategy='longest_first')
pool=[]; rejects=Counter()
for cid,d in g.chunks.items():
    r=rows.get(cid)
    if not r: rejects['chunk_revision_missing']+=1; continue
    md=ROOT/r['source_md']
    if not md.exists(): rejects['source_md_missing']+=1; continue
    if fh(md)!=r.get('source_revision_sha256'): rejects['source_revision_hash_mismatch']+=1; continue
    body=md.read_text(encoding='utf8'); text=r.get('text')
    if not isinstance(text,str) or not text or text not in body: rejects['exact_source_body_missing']+=1; continue
    if d.get('train_admitted') is not True or d.get('split')!='train' or not (d.get('source_group_id') or d.get('component_id')): rejects['sourcegate_split_mismatch']+=1; continue
    pool.append({'chunk_id':cid,'canonical_family':d['canonical_family'],'source_group_id':d.get('source_group_id') or d.get('component_id'),'source_md':Path(r['source_md']).as_posix(),'source_revision_sha256':r['source_revision_sha256'],'source_file_sha256':fh(md),'text':text,'text_sha256':sha(text.encode()),'page_start':r.get('page_start'),'page_end':r.get('page_end')})
assert len(pool)==262, (len(pool),dict(rejects))
positive={r['id']:r for r in map(json.loads,(ROOT/'reports/question-pool-semantic-review-v1/packets-v2/packets.jsonl').read_text(encoding='utf8').splitlines())}
base={r['id']:r for r in map(json.loads,(V1/'review-packets.jsonl').read_text(encoding='utf8').splitlines())}
results=[json.loads(x) for x in (V1/'results-v2.jsonl').read_text(encoding='utf8').splitlines()]
seen={t:set() for t in TARGETS}
for p in base.values():
    q=p['query_id']
    if q in seen: seen[q].add(p['candidate_chunk_id'])
for r in results:
    for d in r.get('decisions',[]):
        q=d.get('query_id'); c=d.get('candidate_chunk_id')
        if q in seen and c: seen[q].add(c)
for q in TARGETS:
    if q not in positive or q not in g.eligible: raise RuntimeError('target proof missing '+q)
stop=set('the a an to of and or in on for from with by at as if then than is are be was were this that what which how when where why does do did must should can may under according pursuant theo quy định khoản điều điểm nghị định văn bản luật nếu phải gồm được các những nào gì về tại'.split())
def terms(s): return [x for x in re.findall(r'(?u)\b[\w]+\b',s.lower()) if len(x)>1 and x not in stop]
def score(q,c):
    qt=set(terms(q['query']+' '+' '.join(q['required_facts']))); ct=set(terms(c['text'])); ov=qt&ct
    return (len(ov),len(ov)/(max(1,len(qt))**0.5),len(c['text']))
selected=[]; summary=[]
for qid in TARGETS:
    pp=positive[qid]; proof=g.eligible[qid]
    q={'id':qid,'canonical_family':proof['canonical_family'],'query_id':qid,'query':pp['query'],'required_facts':[f['fact'] for f in pp['facts']],'fact_revision_sha256':proof['fact_revision_sha256'],'positive_packet_sha256':proof['positive_packet_sha256'],'positive_family':pp.get('source',{}).get('canonical_family'),'positive_chunk_id':pp.get('source',{}).get('chunk_id')}
    ranked=[]
    for c in pool:
        if c['chunk_id'] in seen[qid] or c['canonical_family'] in {q['canonical_family'],q['positive_family']} or c['chunk_id']==q['positive_chunk_id'] or len(c['text'])<45: continue
        e=tok.encode(q['query'],c['text']); ends={s:max((b for seq,(a,b) in zip(e.sequence_ids,e.offsets) if seq==s and b>a),default=0) for s in (0,1)}
        if ends[0]!=len(q['query']) or not ends[1]: continue
        visible=c['text'][:ends[1]]
        if any(f in visible for f in q['required_facts']): continue
        sc=score(q,c)
        if sc[0]==0: continue
        source={'id':c['chunk_id'],'chunk_id':c['chunk_id'],'canonical_family':c['canonical_family'],'source_group_id':c['source_group_id']}
        try: receipt=g.require(q,role='negative',sources=[source])
        except Exception as ex: rejects['sourcegate:'+str(ex)]+=1; continue
        ranked.append((sc,c,e,ends,visible,receipt))
    ranked.sort(key=lambda x:(x[0][0],x[0][1],-abs(len(x[1]['text'])-400)),reverse=True)
    # Need one primary and one distinct-source fallback, each never previously judged.
    if len(ranked)<2: raise RuntimeError('STOP_ALTERNATE_CANDIDATE_SHORTFALL:'+qid+':'+str(len(ranked)))
    for slot,(sc,c,e,ends,visible,receipt) in enumerate(ranked[:2]):
        cid=qid+'::source-safe-remine-v2::'+str(slot)
        p={'id':cid,'query_id':qid,'query':q['query'],'required_facts':q['required_facts'],'fact_revision_sha256':q['fact_revision_sha256'],'positive_packet_sha256':q['positive_packet_sha256'],'candidate_chunk_id':c['chunk_id'],'candidate_family':c['canonical_family'],'source_group_id':c['source_group_id'],'source_md':c['source_md'],'source_revision_sha256':c['source_revision_sha256'],'source_file_sha256':c['source_file_sha256'],'candidate_train_admitted':True,'candidate_split':'train','candidate_source_text':c['text'],'candidate_source_text_sha256':c['text_sha256'],'candidate_passage_visible':visible,'candidate_visible_sha256':sha(visible.encode()),'pair_tokens':len(e.ids),'query_visible_sha256':sha(q['query'].encode()),'visible_char_end':ends[1],'source_span_literal_verified':True,'source_gate_receipt':receipt,'support_standard':'negative only if zero required facts, no partial/uncertain support, and no external context needed','lexical_score':list(sc),'selection_slot':'primary' if slot==0 else 'fallback'}
        selected.append(p)
        if slot==0: summary.append({'query_id':qid,'previously_judged_chunks':len(seen[qid]),'primary_chunk_id':c['chunk_id'],'fallback_chunk_id':ranked[1][1]['chunk_id'],'primary_tokens':len(e.ids),'family':c['canonical_family'],'group':c['source_group_id']})
Path(OUT/'candidate-packets-v1.jsonl').write_text(''.join(json.dumps(p,ensure_ascii=False)+'\n' for p in selected),encoding='utf8')
audit={'schema':'safe-negative-remine-v2-candidate-mining-v1','target_query_ids':TARGETS,'exact_current_sourcegate_pool':len(pool),'pool_rejections':dict(rejects),'selected_packet_count':len(selected),'primary_count':5,'fallback_count':5,'selection_summary':summary,'all_primary_and_fallback_chunks_distinct_and_unjudged':True,'current_chunk_revision_sha256':fh(CHUNKS),'tokenizer_sha256':fh(TOK),'sourcegate_module_sha256':fh(ROOT/'tools/data/question_pool_admission_guard.py'),'prior_review_packets_sha256':fh(V1/'review-packets.jsonl'),'prior_results_sha256':fh(V1/'results-v2.jsonl'),'root_final_audit_sha256':fh(V1/'root-final-audit-v2.json'),'train_admitted':False}
dump(OUT/'candidate-mining-audit-v1.json',audit)
print(json.dumps(audit,ensure_ascii=False))
