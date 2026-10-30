import importlib.util,json
from pathlib import Path
from tools.data.question_pool_worker_route_v2 import make_client
from tools.data.question_pool_coverage_execution_v3_2 import provider_lock,parse_json_response
from tools.data.question_pool_negative_checkpoint import persist_batch_checkpoint
ROOT=Path('.').resolve();V1=ROOT/'reports/question-pool-safe-negative-remine-v1';OUT=ROOT/'reports/question-pool-safe-negative-remine-v2';B=ROOT/'reports/question-pool-semantic-review-v1';RAW=B/'safe-negative-remine-v3'/'raw'
spec=importlib.util.spec_from_file_location('run6',V1/'continue_run_v6.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
PRE=OUT/'preflight-root-selected-v1.json';pre=json.loads(PRE.read_text(encoding='utf8'))
assert pre['fits'] and pre['current_request_count']==595 and pre['current_reserved_tokens']==10883872
assert pre['candidate_packets_sha256']==m.fh(OUT/'root-selected-candidate-packets-v1.jsonl')
packets=[json.loads(x) for x in (OUT/'root-selected-candidate-packets-v1.jsonl').read_text(encoding='utf8').splitlines()]
assert [p['id'] for p in packets]==pre['candidate_ids']
from tokenizers import Tokenizer
tok=Tokenizer.from_file(str(m.TOK));tok.enable_truncation(max_length=384,strategy='longest_first')
policy={'request_limit':600,'token_reservation_limit':15000000,'authorization':'User authorized source-safe negative remine continuation after root pilot PASS; cumulative request/reservation retained.'}
client=make_client(RAW,B,policy);cfg=m.load_config();assert cfg['timeout_seconds']<=90
ITEMS=OUT/'items-v2';RESULTS=OUT/'results-v2.jsonl';ATTEMPTS=OUT/'attempts-v2.jsonl';ITEMS.mkdir(parents=True,exist_ok=True)
for i,p in enumerate(packets):
    g=m.load_source_gate(ROOT);m.source_recheck(g,tok,p);prompt=m.prompt([p]);ph=m.sha(prompt.encode())
    with provider_lock(B):
        live=[json.loads(x.read_text(encoding='utf8')) for x in B.rglob('*.request.json')]
        rem_res=sum(pre['prompt_reservations'][i:]);rem_calls=len(packets)-i
        assert len(live)+rem_calls<=600 and sum(x.get('reservation',0) for x in live)+rem_res<=15000000,'STOP_LIVE_BUDGET'
        raw,name=client.request(prompt)
    paths={s:RAW/(name+s) for s in ('.request.json','.json','.wire.json')}
    r={'request_id':name,'query_id':p['query_id'],'candidate_id':p['id'],'candidate_chunk_id':p['candidate_chunk_id'],'slot':'root-selected-new-candidate','request_sha256':m.fh(paths['.request.json']),'raw_sha256':m.fh(paths['.json']),'wire_sha256':m.fh(paths['.wire.json']) if paths['.wire.json'].exists() else None,'prompt_sha256':ph,'packet_sha256':m.sha(json.dumps(p,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()),'actual_model':raw.get('actual_model'),'usage':raw.get('usage',{}),'ok':raw.get('ok'),'finish_reason':None,'schema_valid':False,'decisions':[],'train_admitted':False,'preflight_sha256':m.fh(PRE)}
    refs={'request_id':name,'request_sha256':r['request_sha256'],'raw_sha256':r['raw_sha256'],'wire_sha256':r['wire_sha256']};err=None
    try:
        assert raw.get('ok') is True,str(raw.get('error'))+':'+str(raw.get('detail'))
        wire=json.loads(paths['.wire.json'].read_text(encoding='utf8'));req=json.loads(paths['.request.json'].read_text(encoding='utf8'));r['finish_reason']=wire['choices'][0].get('finish_reason')
        assert wire.get('model') in cfg['actual_models'] and r['finish_reason']=='stop'
        assert req.get('prompt')==prompt and req.get('prompt_sha256')==ph
        response=parse_json_response(wire['choices'][0]['message']['content']);assert response==raw['response']
        vs=response.get('verdicts');assert isinstance(vs,list) and len(vs)==1 and vs[0].get('id')==p['id'];v=vs[0];d=m.validate(p,v)
        r.update(schema_valid=True,decisions=[{'id':p['id'],'query_id':p['query_id'],'label':d['label'],'schema_valid':d['schema_valid'],'verified_negative':d['verified_negative'],'verdict':v,'packet_sha256':r['packet_sha256'],'fact_revision_sha256':p['fact_revision_sha256'],'positive_packet_sha256':p['positive_packet_sha256'],'candidate_chunk_id':p['candidate_chunk_id'],'candidate_family':p['candidate_family'],'source_group_id':p['source_group_id'],'candidate_body_sha256':p['candidate_source_text_sha256'],'candidate_visible_sha256':p['candidate_visible_sha256'],'source_gate_receipt':p['source_gate_receipt'],'receipt_hashes':refs}])
    except Exception as exc:
        err=type(exc).__name__+':'+str(exc);r['error']=err;r['decisions']=[{'id':p['id'],'query_id':p['query_id'],'label':'unlabeled','schema_valid':False,'verified_negative':False,'error':err,'fact_revision_sha256':p['fact_revision_sha256'],'positive_packet_sha256':p['positive_packet_sha256'],'candidate_chunk_id':p['candidate_chunk_id'],'candidate_family':p['candidate_family'],'source_group_id':p['source_group_id'],'candidate_body_sha256':p['candidate_source_text_sha256'],'candidate_visible_sha256':p['candidate_visible_sha256'],'source_gate_receipt':p['source_gate_receipt'],'receipt_hashes':refs}]
    persist_batch_checkpoint(ITEMS,RESULTS,r)
    with ATTEMPTS.open('a',encoding='utf8') as f:f.write(json.dumps(r,ensure_ascii=False)+'\n')
    print(json.dumps({'query_id':p['query_id'],'candidate_id':p['id'],'chunk_id':p['candidate_chunk_id'],'request_id':name,'ok':raw.get('ok'),'model':r.get('actual_model'),'finish_reason':r.get('finish_reason'),'schema_valid':r.get('schema_valid'),'label':r['decisions'][0]['label'],'verified_negative':r['decisions'][0]['verified_negative'],'usage':r.get('usage'),'error':err},ensure_ascii=False),flush=True)
print('DONE',flush=True)
