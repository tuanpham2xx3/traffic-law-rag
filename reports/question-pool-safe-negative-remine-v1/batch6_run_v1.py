import importlib.util, json
from pathlib import Path
from tools.data.question_pool_worker_route_v2 import make_client
from tools.data.question_pool_coverage_execution_v3_2 import provider_lock, parse_json_response
from tools.data.question_pool_negative_checkpoint import persist_batch_checkpoint

ROOT=Path('.').resolve(); OUT=ROOT/'reports/question-pool-safe-negative-remine-v1'
B=ROOT/'reports/question-pool-semantic-review-v1'; RAW=B/'safe-negative-remine-v3'/'raw'
spec=importlib.util.spec_from_file_location('run6',OUT/'continue_run_v6.py')
m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
PRE=OUT/'preflight-batch6-v1.json'; pre=json.loads(PRE.read_text(encoding='utf8'))
assert pre['fits'] is True and pre['candidate_ids']==['wave-b-11::source-safe-remine::0','wave-b-12::source-safe-remine::0']
assert pre['input_hashes']['results']==m.fh(OUT/'results-v2.jsonl')
packets=[json.loads(x) for x in (OUT/'review-packets.jsonl').read_text(encoding='utf8').splitlines()]
batch=[p for p in packets if p['id'] in pre['candidate_ids']]; assert [p['id'] for p in batch]==pre['candidate_ids']
from tokenizers import Tokenizer
g=m.load_source_gate(ROOT); tok=Tokenizer.from_file(str(m.TOK)); tok.enable_truncation(max_length=384,strategy='longest_first')
for p in batch: m.source_recheck(g,tok,p)
pt=m.prompt(batch); cfg=m.load_config(); assert cfg['timeout_seconds']<=90
policy={'request_limit':600,'token_reservation_limit':15000000,'authorization':'User authorized source-safe negative remine continuation after root pilot PASS; cumulative request/reservation retained.'}
client=make_client(RAW,B,policy)
with provider_lock(B):
    live=[json.loads(x.read_text(encoding='utf8')) for x in B.rglob('*.request.json')]
    assert len(live)+3<=600 and sum(x.get('reservation',0) for x in live)+pre['planned_reserved_tokens_including_future_api581_retries']<=15000000
    raw,name=client.request(pt)
paths={s:RAW/(name+s) for s in ('.request.json','.json','.wire.json')}
rec={'request_id':name,'batch_index':6,'candidate_ids':[p['id'] for p in batch],'query_ids':[p['query_id'] for p in batch],'request_sha256':m.fh(paths['.request.json']),'raw_sha256':m.fh(paths['.json']),'wire_sha256':m.fh(paths['.wire.json']) if paths['.wire.json'].exists() else None,'actual_model':raw.get('actual_model'),'usage':raw.get('usage',{}),'ok':raw.get('ok'),'finish_reason':None,'schema_valid':False,'decisions':[],'train_admitted':False,'preflight_sha256':m.fh(PRE)}
refs={'request_id':name,'request_sha256':rec['request_sha256'],'raw_sha256':rec['raw_sha256'],'wire_sha256':rec['wire_sha256']}
error=None
try:
    assert raw.get('ok') is True, str(raw.get('error'))+':'+str(raw.get('detail'))
    wire=json.loads(paths['.wire.json'].read_text(encoding='utf8')); request=json.loads(paths['.request.json'].read_text(encoding='utf8'))
    rec['finish_reason']=wire['choices'][0].get('finish_reason')
    assert wire.get('model') in cfg['actual_models'] and rec['finish_reason']=='stop'
    assert request.get('prompt')==pt and request.get('prompt_sha256')==m.sha(pt.encode())
    response=parse_json_response(wire['choices'][0]['message']['content']); assert response==raw['response']
    vs=response.get('verdicts'); assert isinstance(vs,list) and len(vs)==len(batch) and {v.get('id') for v in vs}=={p['id'] for p in batch}
    ds=[]
    for p in batch:
        v=next(v for v in vs if v.get('id')==p['id']); d=m.validate(p,v)
        ds.append({'id':p['id'],'query_id':p['query_id'],'label':d['label'],'schema_valid':d['schema_valid'],'verified_negative':d['verified_negative'],'verdict':v,'packet_sha256':m.sha(json.dumps(p,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()),'fact_revision_sha256':p['fact_revision_sha256'],'positive_packet_sha256':p['positive_packet_sha256'],'candidate_chunk_id':p['candidate_chunk_id'],'candidate_family':p['candidate_family'],'source_group_id':p['source_group_id'],'candidate_body_sha256':p['candidate_source_text_sha256'],'candidate_visible_sha256':p['candidate_visible_sha256'],'source_gate_receipt':p['source_gate_receipt'],'receipt_hashes':refs})
    rec.update(schema_valid=True,decisions=ds)
except Exception as exc:
    error=type(exc).__name__+':'+str(exc); rec['error']=error
    rec['decisions']=[{'id':p['id'],'query_id':p['query_id'],'label':'unlabeled','schema_valid':False,'verified_negative':False,'error':error,'fact_revision_sha256':p['fact_revision_sha256'],'positive_packet_sha256':p['positive_packet_sha256'],'candidate_chunk_id':p['candidate_chunk_id'],'candidate_family':p['candidate_family'],'source_group_id':p['source_group_id'],'candidate_body_sha256':p['candidate_source_text_sha256'],'candidate_visible_sha256':p['candidate_visible_sha256'],'source_gate_receipt':p['source_gate_receipt'],'receipt_hashes':refs} for p in batch]
persist_batch_checkpoint(OUT/'items-v2',OUT/'results-v2.jsonl',rec)
summary=json.loads((OUT/'checkpoint-v2.json').read_text(encoding='utf8'))
for d in rec['decisions']:
    summary['candidate_results']+=1
    summary['verified_negative']+=int(d.get('verified_negative') is True)
    summary['partial']+=int(d.get('label')=='partial')
    summary['positive']+=int(d.get('label')=='positive')
    summary['unlabeled']+=int(d.get('label')=='unlabeled')
summary['attempted_batches']=6
summary['pending_ids']=[]
summary['stopped']=True; summary['stop_reason']='STOP_ROOT_AGGREGATE_AUDIT'; summary['batch6_request_id']=name
summary['unresolved_schema_ids']=['s500_0454::source-safe-remine::1','s500_0458::source-safe-remine::0']
summary['unresolved_timeout_ids']=['wave-b-10::source-safe-remine::0']
summary['train_admitted']=False
m.save(OUT/'checkpoint-v2.json',summary)
print(json.dumps({'request_id':name,'ok':raw.get('ok'),'actual_model':rec.get('actual_model'),'finish_reason':rec.get('finish_reason'),'schema_valid':rec.get('schema_valid'),'labels':[d['label'] for d in rec['decisions']],'error':error,'request_sha256':rec['request_sha256'],'raw_sha256':rec['raw_sha256'],'wire_sha256':rec['wire_sha256'],'checkpoint':summary},ensure_ascii=False))
