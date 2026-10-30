import hashlib,json,runpy,os
from pathlib import Path
from tokenizers import Tokenizer
from tools.data.question_pool_worker_route import load_config
from tools.data.question_pool_coverage_execution_v3_2 import parse_json_response
from tools.data.question_pool_admission_guard import load_source_gate
ROOT=Path('.').resolve();OUT=ROOT/'reports/question-pool-safe-negative-remine-v1';B=ROOT/'reports/question-pool-semantic-review-v1';RAW=B/'safe-negative-remine-v3'/'raw';rid='api-550-b81e4310ed6476ce';
def sha(b):return hashlib.sha256(b).hexdigest()
def fh(p):return sha(Path(p).read_bytes())
def save(p,v):
 p=Path(p);p.parent.mkdir(parents=True,exist_ok=True);tmp=p.with_suffix(p.suffix+'.tmp');tmp.write_text(json.dumps(v,ensure_ascii=False,indent=2)+'\n',encoding='utf8');os.replace(tmp,p)
ns=runpy.run_path(str(OUT/'continue_run_v2.py'),run_name='recovery_module')
packets=[json.loads(x) for x in (OUT/'review-packets.jsonl').read_text(encoding='utf8').splitlines()]
first='authoring-wave-09::source-safe-remine::0';remaining=[p for p in packets if p['id']!=first];
request=json.loads((RAW/(rid+'.request.json')).read_text(encoding='utf8'));raw=json.loads((RAW/(rid+'.json')).read_text(encoding='utf8'));wire=json.loads((RAW/(rid+'.wire.json')).read_text(encoding='utf8'))
batch=[p for p in remaining if p['id'] in {v['id'] for v in raw['response']['verdicts']}]
assert len(batch)==2 and [p['id'] for p in batch]==[v['id'] for v in raw['response']['verdicts']]
pt=ns['prompt'](batch);cfg=load_config()
assert request['prompt']==pt and request['prompt_sha256']==sha(pt.encode())
assert raw.get('ok') is True and request.get('model')==cfg['model'] and wire.get('model') in cfg['actual_models']
assert wire['choices'][0].get('finish_reason')=='stop' and raw['finish_reason']=='stop'
assert parse_json_response(wire['choices'][0]['message']['content'])==raw['response']
g=load_source_gate(ROOT);tok=Tokenizer.from_file('C:/PROJECT/GP-corpus-clean-v2/models/legal-reranker-v2-int8/tokenizer.json');tok.enable_truncation(max_length=384,strategy='longest_first')
for p in batch:ns['source_recheck'](g,tok,p)
receipt_refs={'request_id':rid,'request_sha256':fh(RAW/(rid+'.request.json')),'raw_sha256':fh(RAW/(rid+'.json')),'wire_sha256':fh(RAW/(rid+'.wire.json'))}
record={'request_id':rid,'batch_index':0,'candidate_ids':[p['id'] for p in batch],'query_ids':[p['query_id'] for p in batch],'request_sha256':receipt_refs['request_sha256'],'raw_sha256':receipt_refs['raw_sha256'],'wire_sha256':receipt_refs['wire_sha256'],'actual_model':wire['model'],'usage':raw.get('usage',{}),'ok':True,'finish_reason':'stop','schema_valid':True,'decisions':[],'train_admitted':False,'recovery':'derived from immutable successful raw/request/wire after local checkpoint serializer bug; no API retry'}
for p in batch:
 v=next(v for v in raw['response']['verdicts'] if v['id']==p['id']);d=ns['validate'](p,v)
 record['decisions'].append({'id':p['id'],'query_id':p['query_id'],'label':d['label'],'schema_valid':d['schema_valid'],'verified_negative':d['verified_negative'],'verdict':v,'packet_sha256':sha(json.dumps(p,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()),'fact_revision_sha256':p['fact_revision_sha256'],'positive_packet_sha256':p['positive_packet_sha256'],'candidate_chunk_id':p['candidate_chunk_id'],'candidate_family':p['candidate_family'],'source_group_id':p['source_group_id'],'candidate_body_sha256':p['candidate_source_text_sha256'],'candidate_visible_sha256':p['candidate_visible_sha256'],'source_gate_receipt':p['source_gate_receipt'],'receipt_hashes':receipt_refs})
# Local checkpoint serialization regression: both artifacts must serialize before any later provider call.
json.dumps(record,ensure_ascii=False);[json.dumps(d,ensure_ascii=False) for d in record['decisions']]
items=OUT/'items-v2';
for d in record['decisions']:save(items/(hashlib.sha256(d['id'].encode()).hexdigest()+'.json'),d)
results=OUT/'results-v2.jsonl'
with results.open('a',encoding='utf8') as f:f.write(json.dumps(record,ensure_ascii=False)+'\n');f.flush();os.fsync(f.fileno())
all_ids={p['id'] for p in remaining};done={d['id'] for d in record['decisions']};summary={'attempted_batches':1,'candidate_results':len(done),'verified_negative':sum(d['verified_negative'] for d in record['decisions']),'partial':0,'positive':0,'unlabeled':0,'pending_ids':sorted(all_ids-done),'train_admitted':False,'stopped':False,'checkpoint_recovered_from_raw':rid,'serializer_cycle_fixed':True}
save(OUT/'checkpoint-v2.json',summary)
save(OUT/'api550-recovery-v2.json',{'request_id':rid,'request_sha256':receipt_refs['request_sha256'],'raw_sha256':receipt_refs['raw_sha256'],'wire_sha256':receipt_refs['wire_sha256'],'record_sha256':sha(json.dumps(record,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()),'candidate_ids':[d['id'] for d in record['decisions']],'labels':[d['label'] for d in record['decisions']],'schema_valid':record['schema_valid'],'actual_model':wire['model'],'finish_reason':wire['choices'][0]['finish_reason'],'usage':record['usage'],'serialization_test':'json.dumps(batch record and each ID record passed','retry_sent':False,'train_admitted':False})
print(json.dumps({'request_id':rid,'candidates':record['candidate_ids'],'labels':[d['label'] for d in record['decisions']],'valid':record['schema_valid'],'pending':len(summary['pending_ids']),'record_hash':sha(json.dumps(record,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode())},ensure_ascii=False))
