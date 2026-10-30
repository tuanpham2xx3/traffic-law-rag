import hashlib,json
from pathlib import Path
from tokenizers import Tokenizer
from tools.data.question_pool_admission_guard import load_source_gate
ROOT=Path('.').resolve();OUT=ROOT/'reports/question-pool-safe-negative-remine-v2';V1=ROOT/'reports/question-pool-safe-negative-remine-v1'
CHUNKS=ROOT/'reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1/train-chunk-revision-v2/chunks.jsonl';TOK=Path('C:/PROJECT/GP-corpus-clean-v2/models/legal-reranker-v2-int8/tokenizer.json')
def sha(b):return hashlib.sha256(b).hexdigest()
def fh(p):return sha(Path(p).read_bytes())
g=load_source_gate(ROOT);rows={r['chunk_id']:r for r in map(json.loads,CHUNKS.read_text(encoding='utf8').splitlines())}
positives={r['id']:r for r in map(json.loads,(ROOT/'reports/question-pool-semantic-review-v1/packets-v2/packets.jsonl').read_text(encoding='utf8').splitlines())}
specs=[('coverage_ed5e74e476b02bd8','ND-184-2025-PART1::dieu_27::khoan_5::0366'),('wave-b-09','TT-155-2025-BTC::dieu_7::khoan_2::0029'),('wave-b-10','ND-156-2024::dieu_18::khoan_2::0085')]
tok=Tokenizer.from_file(str(TOK));tok.enable_truncation(max_length=384,strategy='longest_first')
used={q:set() for q,_ in specs}
for packet in map(json.loads,(V1/'review-packets.jsonl').read_text(encoding='utf8').splitlines()):
    if packet['query_id'] in used:used[packet['query_id']].add(packet['candidate_chunk_id'])
for packet in map(json.loads,(OUT/'candidate-packets-v1.jsonl').read_text(encoding='utf8').splitlines()):
    if packet['query_id'] in used:used[packet['query_id']].add(packet['candidate_chunk_id'])
new=[]; checks=[]
for qid,cid in specs:
    assert cid not in used[qid],(qid,cid,'previously judged')
    d=g.chunks.get(cid);r=rows.get(cid);assert d is not None and r is not None,(qid,cid,'current chunk mapping missing')
    assert d.get('train_admitted') is True and d.get('split')=='train'
    group=d.get('source_group_id') or d.get('component_id');assert group
    md=ROOT/r['source_md'];assert md.exists() and fh(md)==r.get('source_revision_sha256')
    body=md.read_text(encoding='utf8');text=r['text'];assert text and text in body
    pos=positives[qid];proof=g.eligible[qid]
    assert pos['packet_sha256']==proof['positive_packet_sha256'] and pos['fact_revision_sha256']==proof['fact_revision_sha256']
    query=pos['query'];facts=[f['fact'] for f in pos['facts']]
    e=tok.encode(query,text);ends={s:max((b for seq,(a,b) in zip(e.sequence_ids,e.offsets) if seq==s and b>a),default=0) for s in (0,1)}
    assert ends[0]==len(query) and ends[1]>0 and len(e.ids)<=384
    visible=text[:ends[1]];source={'id':cid,'chunk_id':cid,'canonical_family':d['canonical_family'],'source_group_id':group}
    receipt=g.require({'id':qid,'canonical_family':proof['canonical_family'],'query_id':qid,'fact_revision_sha256':proof['fact_revision_sha256'],'positive_packet_sha256':proof['positive_packet_sha256']},role='negative',sources=[source])
    packet={'id':qid+'::source-safe-remine-v2::2','query_id':qid,'query':query,'required_facts':facts,'fact_revision_sha256':proof['fact_revision_sha256'],'positive_packet_sha256':proof['positive_packet_sha256'],'candidate_chunk_id':cid,'candidate_family':d['canonical_family'],'source_group_id':group,'source_md':Path(r['source_md']).as_posix(),'source_revision_sha256':r['source_revision_sha256'],'source_file_sha256':fh(md),'candidate_train_admitted':True,'candidate_split':'train','candidate_source_text':text,'candidate_source_text_sha256':sha(text.encode()),'candidate_passage_visible':visible,'candidate_visible_sha256':sha(visible.encode()),'pair_tokens':len(e.ids),'query_visible_sha256':sha(query.encode()),'visible_char_end':ends[1],'source_span_literal_verified':True,'source_gate_receipt':receipt,'support_standard':'negative only if zero required facts, no partial/uncertain support, and no external context needed','selection_slot':'root_selected_replacement'}
    new.append(packet);checks.append({'query_id':qid,'chunk_id':cid,'family':d['canonical_family'],'group':group,'source_revision_sha256':r['source_revision_sha256'],'source_file_sha256':fh(md),'body_hash':sha(text.encode()),'visible_hash':sha(visible.encode()),'pair_tokens':len(e.ids),'prior_judged_count':len(used[qid]),'train_admitted':d['train_admitted'],'split':d['split'],'source_gate_receipt':receipt})
Path(OUT/'root-selected-candidate-packets-v1.jsonl').write_text(''.join(json.dumps(x,ensure_ascii=False)+'\n' for x in new),encoding='utf8')
audit={'schema':'safe-negative-remine-v2-root-selected-candidates-v1','root_requested_chunk_ids':[x[1] for x in specs],'checks':checks,'candidate_count':len(new),'all_ids_fresh_for_query':True,'tokenizer_sha256':fh(TOK),'chunk_revision_sha256':fh(CHUNKS),'sourcegate_module_sha256':fh(ROOT/'tools/data/question_pool_admission_guard.py'),'train_admitted':False}
(OUT/'root-selected-candidate-audit-v1.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
print(json.dumps(audit,ensure_ascii=False))
