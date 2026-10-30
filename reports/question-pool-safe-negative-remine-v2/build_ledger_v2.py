import hashlib,json,importlib.util
from collections import Counter,defaultdict
from pathlib import Path
from tokenizers import Tokenizer
from tools.data.question_pool_admission_guard import load_source_gate
from tools.data.question_pool_coverage_execution_v3_2 import parse_json_response
ROOT=Path('.').resolve();V1=ROOT/'reports/question-pool-safe-negative-remine-v1';V2=ROOT/'reports/question-pool-safe-negative-remine-v2';B=ROOT/'reports/question-pool-semantic-review-v1';RAW=B/'safe-negative-remine-v3'/'raw';OUT=ROOT/'reports/question-pool-current-label-ledger-v2';OUT.mkdir(parents=True,exist_ok=True);ROOT_REVIEW=V2/'root-semantic-review-v1.json'
BASE=ROOT/'reports/question-pool-current-label-ledger-v1/per-question-ledger.jsonl'; POS=ROOT/'reports/question-pool-semantic-review-v1/packets-v2/packets.jsonl'; CHUNKS=ROOT/'reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1/train-chunk-revision-v2/chunks.jsonl'; TOK=Path('C:/PROJECT/GP-corpus-clean-v2/models/legal-reranker-v2-int8/tokenizer.json')
spec=importlib.util.spec_from_file_location('run6',V1/'continue_run_v6.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
def sha(b):return hashlib.sha256(b).hexdigest()
def fh(p):return sha(Path(p).read_bytes())
def digest(v):return sha(json.dumps(v,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode())
def loadj(path):return json.loads(Path(path).read_text(encoding='utf-8-sig'))
def lines(path):return [json.loads(x) for x in Path(path).read_text(encoding='utf8').splitlines() if x.strip()]
base=lines(BASE);assert len(base)==138 and len({x['id'] for x in base})==138
positive={r['id']:r for r in lines(POS)};g=load_source_gate(ROOT);tok=Tokenizer.from_file(str(TOK));tok.enable_truncation(max_length=384,strategy='longest_first')
chunkrows={r['chunk_id']:r for r in lines(CHUNKS)}
all_packets={p['id']:p for p in lines(V1/'review-packets.jsonl')}
v1_records=lines(V1/'results-v2.jsonl');batch_by_candidate={}
for br in v1_records:
    for d in br.get('decisions',[]):
        if d.get('id'):batch_by_candidate[d['id']]=(br,d)

def current_source_check(p):
    qid=p['query_id'];proof=g.eligible[qid];assert p['fact_revision_sha256']==proof['fact_revision_sha256'] and p['positive_packet_sha256']==proof['positive_packet_sha256']
    d=g.chunks.get(p['candidate_chunk_id']);assert d is not None
    fam=d['canonical_family'];grp=d.get('source_group_id') or d.get('component_id')
    assert fam==p['candidate_family'] and grp==p['source_group_id'] and d.get('split')=='train' and d.get('train_admitted') is True
    r=chunkrows[p['candidate_chunk_id']];md=ROOT/r['source_md'];assert md.exists() and fh(md)==r['source_revision_sha256']==p['source_revision_sha256']==p['source_file_sha256']
    body=md.read_text(encoding='utf8');assert r['text'] in body and p['candidate_source_text']==r['text']
    e=tok.encode(p['query'],p['candidate_source_text']);ends={s:max((b for seq,(a,b) in zip(e.sequence_ids,e.offsets) if seq==s and b>a),default=0) for s in (0,1)}
    assert ends[0]==len(p['query']) and ends[1]==p['visible_char_end'] and len(e.ids)==p['pair_tokens']<=384
    assert p['candidate_source_text'][:ends[1]]==p['candidate_passage_visible'] and sha(p['candidate_passage_visible'].encode())==p['candidate_visible_sha256']
    proof_source={'id':p['candidate_chunk_id'],'chunk_id':p['candidate_chunk_id'],'canonical_family':fam,'source_group_id':grp}
    receipt=g.require(proof,role='negative',sources=[proof_source]);assert receipt==p['source_gate_receipt']
    return d,r,md,receipt

def negative_entry(p, verdict, receipt, route, root_review=None):
    d,r,md,sg=current_source_check(p)
    assert m.validate(p,verdict)['verified_negative'] is True
    assert verdict.get('support')=='none' and verdict.get('supported_fact_indices')==[] and verdict.get('uncertain') is False and verdict.get('needs_external_context') is False and verdict.get('evidence_quotes')==[]
    assert route.get('ok') is True and route.get('actual_model') in ('gemini-3.8-flash-n',)
    reqsha=receipt['request_sha256'];rawsha=receipt['raw_sha256'];wiresh=receipt['wire_sha256'];rid=receipt['request_id']
    rawdir=Path(route.get('_raw_dir',RAW))
    for suffix,h in [('.request.json',reqsha),('.json',rawsha),('.wire.json',wiresh)]:assert fh(rawdir/(rid+suffix))==h
    req=loadj(rawdir/(rid+'.request.json'));raw=loadj(rawdir/(rid+'.json'));wire=loadj(rawdir/(rid+'.wire.json'))
    assert req.get('prompt_sha256')==route['prompt_sha256'] and wire.get('model')==route['actual_model'] and wire['choices'][0].get('finish_reason')=='stop'
    parsed=parse_json_response(wire['choices'][0]['message']['content']);assert parsed==raw['response'] and verdict in parsed.get('verdicts',[])
    source_row={'chunk_id':p['candidate_chunk_id'],'canonical_family':d['canonical_family'],'source_group_id':p['source_group_id'],'split':'train','train_admitted':True,'source_md':Path(r['source_md']).as_posix(),'source_revision_sha256':r['source_revision_sha256'],'source_file_sha256':fh(md),'page_start':r.get('page_start'),'page_end':r.get('page_end')}
    for key in ('url','source_url','document_url'):
        if r.get(key):source_row['source_url']=r[key];break
    out={'id':p['id'],'query_id':p['query_id'],'label':'negative','method':'source_safe_remine_v2' if p['id'].endswith('::2') else 'source_safe_remine_v1_audited','passage':p['candidate_passage_visible'],'visible_sha256':p['candidate_visible_sha256'],'candidate_body_sha256':p['candidate_source_text_sha256'],'chunk_ids':[p['candidate_chunk_id']],'candidate_family':p['candidate_family'],'source_group_id':p['source_group_id'],'source':source_row,'fact_revision_sha256':p['fact_revision_sha256'],'positive_packet_sha256':p['positive_packet_sha256'],'query_sha256':p['query_visible_sha256'],'required_facts':p['required_facts'],'required_facts_sha256':digest(p['required_facts']),'candidate_packet_sha256':route['packet_sha256'],'prompt_sha256':route['prompt_sha256'],'support_standard':p.get('support_standard','negative only with zero facts supported, no uncertainty or external context'),'verdict':verdict,'reviewer':route.get('reviewer','9router/ag/gemini-3.8-flash-high'),'actual_model':route['actual_model'],'usage':route.get('usage',{}),'finish_reason':'stop','schema_valid':True,'verified_negative':True,'route_receipt':{'request_id':rid,'request_sha256':reqsha,'raw_sha256':rawsha,'wire_sha256':wiresh,'actual_model':route['actual_model'],'usage':route.get('usage',{}),'finish_reason':'stop','reviewer':route.get('reviewer','9router/ag/gemini-3.8-flash-high'),'decision':{'label':'negative','schema_valid':True,'verified_negative':True,'supported_fact_indices':[]}},'source_gate_receipt':sg,'root_semantic_review':root_review,'train_admitted':False}
    return out

v1_negative_entries=[]; seen_ids=set()
# Exactly 69 continuation negatives replayed from per-ID checkpoints and exact packet/raw/wire.
items=[json.loads(x.read_text(encoding='utf8')) for x in (V1/'items-v2').glob('*.json')]
assert len(items)==74 and sum(i.get('verified_negative') is True for i in items)==69
for item in items:
    if item.get('verified_negative') is not True:continue
    cid=item['id'];assert cid not in seen_ids;seen_ids.add(cid)
    assert cid in all_packets and cid in batch_by_candidate
    br,decision=batch_by_candidate[cid];p=all_packets[cid]
    assert decision.get('verified_negative') is True and decision.get('label')=='negative'
    assert item['packet_sha256']==decision['packet_sha256']
    request=loadj(RAW/(br['request_id']+'.request.json'))
    route={'request_id':br['request_id'],'request_sha256':decision['receipt_hashes']['request_sha256'],'raw_sha256':decision['receipt_hashes']['raw_sha256'],'wire_sha256':decision['receipt_hashes']['wire_sha256'],'actual_model':br['actual_model'],'usage':br.get('usage',{}),'prompt_sha256':request.get('prompt_sha256'),'packet_sha256':decision['packet_sha256'],'reviewer':'9router/ag/gemini-3.8-flash-high','ok':br.get('ok')}
    ent=negative_entry(p,decision['verdict'],decision['receipt_hashes'],route)
    v1_negative_entries.append(ent)
# Add the root-reviewed diagnostic negative (outside the 69 continuation rows).
diag=loadj(V1/'diagnostic-v2-result.json');dpacket=all_packets[diag['candidate_id']]
assert diag['label']=='negative' and diag['verified_negative'] is True and diag['candidate_id'] not in seen_ids
seen_ids.add(diag['candidate_id'])
DIAGRAW=B/'safe-negative-remine-v2'/'raw'
diagroute={'request_id':diag['request_id'],'request_sha256':diag['request_sha256'],'raw_sha256':diag['raw_sha256'],'wire_sha256':diag['wire_sha256'],'actual_model':diag['actual_model'],'usage':diag['usage'],'prompt_sha256':loadj(DIAGRAW/(diag['request_id']+'.request.json'))['prompt_sha256'],'packet_sha256':digest(dpacket),'reviewer':'9router/ag/gemini-3.8-flash-high','_raw_dir':str(DIAGRAW),'ok':diag['raw_ok']}
diag_review={'reviewer':'Codex root','artifact':'reports/question-pool-safe-negative-remine-v1/root-pilot-review-v2.json','artifact_sha256':fh(V1/'root-pilot-review-v2.json'),'adjudication':'zero required facts supported; negative'}
v1_negative_entries.append(negative_entry(dpacket,diag['verdict'],{'request_id':diag['request_id'],'request_sha256':diag['request_sha256'],'raw_sha256':diag['raw_sha256'],'wire_sha256':diag['wire_sha256']},diagroute,diag_review))
assert len(v1_negative_entries)==70

# Five independently root-audited negatives: two api581 retries and three root-selected new chunks.
new_ids=['s500_0454::source-safe-remine::1','s500_0458::source-safe-remine::0','coverage_ed5e74e476b02bd8::source-safe-remine-v2::2','wave-b-09::source-safe-remine-v2::2','wave-b-10::source-safe-remine-v2::2']
old_attempts=lines(V2/'attempts-v1.jsonl');new_attempts=lines(V2/'attempts-v2.jsonl')
attempt_map={x['candidate_id']:x for x in old_attempts+new_attempts}
assert all(cid in attempt_map for cid in new_ids)
source_packets={**all_packets,**{p['id']:p for p in lines(V2/'root-selected-candidate-packets-v1.jsonl')}}
for cid in new_ids:
    a=attempt_map[cid];assert a['decisions'][0]['verified_negative'] is True and a['decisions'][0]['label']=='negative' and a['schema_valid'] is True
    assert a['actual_model']=='gemini-3.8-flash-n' and a['finish_reason']=='stop'
    p=source_packets[cid];assert a['candidate_chunk_id']==p['candidate_chunk_id'] and a['packet_sha256']==digest(p)
    root_review={'reviewer':'Codex root','artifact':'reports/question-pool-safe-negative-remine-v2/root-semantic-review-v1.json','artifact_sha256':fh(ROOT_REVIEW),'candidate_id':cid,'adjudication':'zero-fact negative; source/hash/SourceGate/visibility checked'}
    v1_negative_entries.append(negative_entry(p,a['decisions'][0]['verdict'],{'request_id':a['request_id'],'request_sha256':a['request_sha256'],'raw_sha256':a['raw_sha256'],'wire_sha256':a['wire_sha256']},a,root_review))
assert len(v1_negative_entries)==75 and len({x['id'] for x in v1_negative_entries})==75

# Construct immutable v2 rows; retain all former blocked/protected dispositions and admission flags.
byq=defaultdict(list)
for ent in v1_negative_entries:byq[ent['query_id']].append(ent)
rows=[];before={}
for row in base:
    qid=row['id'];assert qid in positive and qid in g.eligible
    pp=positive[qid];proof=g.eligible[qid]
    assert row['fact_revision_sha256']==proof['fact_revision_sha256']==pp['fact_revision_sha256']
    assert row['positive_packet_sha256']==proof['positive_packet_sha256']==pp['packet_sha256']
    old_fields={k:row.get(k) for k in ('blocked_candidates','source_disposition','split_status','controller_admission','train_admitted')}
    old_negs=list(row.get('negatives',[]));add=byq.get(qid,[])
    old_hashes=[]
    for n in old_negs:
        if isinstance(n.get('passage'),str):old_hashes.append(sha(n['passage'].encode()))
        elif n.get('visible_sha256'):old_hashes.append(n['visible_sha256'])
        else:raise RuntimeError('missing_existing_negative_content_hash:'+qid)
    new_hashes=[n['visible_sha256'] for n in add]
    assert len(set(old_hashes+new_hashes))==len(old_hashes)+len(new_hashes),'duplicate negative content:'+qid
    # Each incoming item must use this exact query/fact revision and a previously unjudged chunk.
    previous_chunks={c for n in old_negs for c in n.get('chunk_ids',[])}
    for n in add:
        assert n['fact_revision_sha256']==row['fact_revision_sha256'] and n['positive_packet_sha256']==row['positive_packet_sha256']
        assert n['chunk_ids'][0] not in previous_chunks
        previous_chunks.add(n['chunk_ids'][0])
    row2=dict(row);row2['query']=pp['query'];row2['required_facts']=[f['fact'] for f in pp['facts']];row2['query_sha256']=sha(pp['query'].encode());row2['required_facts_sha256']=digest(row2['required_facts'])
    row2['negatives']=old_negs+add;row2['unique_current_negative_count']=len(set(old_hashes+new_hashes));row2['minimum_two_met']=row2['unique_current_negative_count']>=2;row2['label_stage_ready']=row2['minimum_two_met']
    # No prior blocked, split, Gold/heldout, stage, or admission disposition is cleared by this ledger derivative.
    for k,v in old_fields.items():assert row2.get(k)==v,(qid,k)
    assert row2.get('train_admitted') is False
    rows.append(row2);before[qid]={'old_count':row.get('unique_current_negative_count',0),'new_count':row2['unique_current_negative_count'],'added':len(add),'added_ids':[x['id'] for x in add]}
assert len(rows)==138 and sum(r['unique_current_negative_count']>=2 for r in rows)==138
assert sum(r.get('unique_current_negative_count',0) for r in rows)==sum(r['old_count'] for r in before.values())+75
assert all(r.get('train_admitted') is False for r in rows)
ledger=OUT/'per-question-ledger.jsonl';ledger.write_text(''.join(json.dumps(r,ensure_ascii=False,separators=(',',':'))+'\n' for r in rows),encoding='utf8')
manifest={'schema':'question-pool-current-label-ledger-v2-manifest-v1','derivation':'baseline current-label-ledger-v1 + exactly 70 root-audited source-safe-remine-v1 negatives (69 continuation + api549 diagnostic) + 5 root-audited negatives (api589,590,595,596,597)','baseline_ledger':'reports/question-pool-current-label-ledger-v1/per-question-ledger.jsonl','baseline_ledger_sha256':fh(BASE),'output_ledger':'reports/question-pool-current-label-ledger-v2/per-question-ledger.jsonl','output_ledger_sha256':fh(ledger),'input_hashes':{'v1_root_final_audit':fh(V1/'root-final-audit-v2.json'),'v1_results':fh(V1/'results-v2.jsonl'),'v1_diagnostic':fh(V1/'diagnostic-v2-result.json'),'v1_diagnostic_root_review':fh(V1/'root-pilot-review-v2.json'),'v1_review_packets':fh(V1/'review-packets.jsonl'),'v1_checkpoint':fh(V1/'checkpoint-v2.json'),'v2_attempts_api589_594':fh(V2/'attempts-v1.jsonl'),'v2_attempts_api595_597':fh(V2/'attempts-v2.jsonl'),'v2_candidate_audit':fh(V2/'root-selected-candidate-audit-v1.json'),'v2_preflight':fh(V2/'preflight-root-selected-v1.json'),'v2_candidate_packets':fh(V2/'root-selected-candidate-packets-v1.jsonl'),'source_chunks':fh(CHUNKS),'tokenizer':fh(TOK),'sourcegate_module':fh(ROOT/'tools/data/question_pool_admission_guard.py')},'source_safe_remine_v1_negative_count':70,'source_safe_remine_v2_root_audited_negative_count':5,'total_added_negative_count':75,'new_negative_candidate_ids':[x['id'] for x in v1_negative_entries],'disposition_exclusions':{'api591':'partial; excluded','api592':'request-only unknown; excluded; reservation retained','api593':'partial; excluded','api594':'positive; excluded'},'coverage':{'query_count':len(rows),'queries_with_at_least_2_distinct_negative_passages':sum(r['unique_current_negative_count']>=2 for r in rows),'total_unique_negative_passages':sum(r['unique_current_negative_count'] for r in rows),'baseline_total_unique_negative_passages':sum(r['old_count'] for r in before.values()),'blocked_dispositions_preserved':True,'blocked_or_unresolved_coverage_613':'preserved/excluded','train_admitted':False},'root_semantic_review':{'reviewer':'Codex root','five_new_negative_ids':['s500_0454::source-safe-remine::1','s500_0458::source-safe-remine::0','coverage_ed5e74e476b02bd8::source-safe-remine-v2::2','wave-b-09::source-safe-remine-v2::2','wave-b-10::source-safe-remine-v2::2'],'verdict':'all five independently verified as zero-fact negatives; source/hash/SourceGate/visibility matched'},'all_existing_blocked_fields_preserved':True,'train_admitted':False,'per_query_delta':before}
manifest['input_hashes']['v2_root_semantic_review']=fh(ROOT_REVIEW)
manifest['root_semantic_review']['artifact']='reports/question-pool-safe-negative-remine-v2/root-semantic-review-v1.json'
manifest['root_semantic_review']['artifact_sha256']=fh(ROOT_REVIEW)
(OUT/'manifest-v1.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
print(json.dumps({k:v for k,v in manifest.items() if k!='per_query_delta'},ensure_ascii=False))
