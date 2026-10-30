import importlib.util,json,time
from pathlib import Path
from tools.data.question_pool_worker_route_v2 import make_client
from tools.data.question_pool_coverage_execution_v3_2 import provider_lock,parse_json_response
from tools.data.question_pool_negative_checkpoint import persist_batch_checkpoint
ROOT=Path('.').resolve(); V1=ROOT/'reports/question-pool-safe-negative-remine-v1'; OUT=ROOT/'reports/question-pool-safe-negative-remine-v2'; B=ROOT/'reports/question-pool-semantic-review-v1'; RAW=B/'safe-negative-remine-v3'/'raw'
spec=importlib.util.spec_from_file_location('run6',V1/'continue_run_v6.py'); m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
pre=json.loads((OUT/'preflight-v1.json').read_text(encoding='utf8'))
assert pre['fits'] and pre['current_request_count']==589 and pre['current_reserved_tokens']==10817257
assert m.fh(OUT/'candidate-packets-v1.jsonl')==pre['candidate_packets_sha256']
old={p['id']:p for p in map(json.loads,(V1/'review-packets.jsonl').read_text(encoding='utf8').splitlines())}
fresh={p['id']:p for p in map(json.loads,(OUT/'candidate-packets-v1.jsonl').read_text(encoding='utf8').splitlines())}
targets=[('s500_0454','s500_0454::source-safe-remine::1','s500_0454::source-safe-remine-v2::0','s500_0454::source-safe-remine-v2::1'),('s500_0458','s500_0458::source-safe-remine::0','s500_0458::source-safe-remine-v2::0','s500_0458::source-safe-remine-v2::1'),('coverage_ed5e74e476b02bd8',None,'coverage_ed5e74e476b02bd8::source-safe-remine-v2::0','coverage_ed5e74e476b02bd8::source-safe-remine-v2::1'),('wave-b-09',None,'wave-b-09::source-safe-remine-v2::0','wave-b-09::source-safe-remine-v2::1'),('wave-b-10',None,'wave-b-10::source-safe-remine-v2::0','wave-b-10::source-safe-remine-v2::1')]
policy={'request_limit':600,'token_reservation_limit':15000000,'authorization':'User authorized source-safe negative remine continuation after root pilot PASS; cumulative request/reservation retained.'}
client=make_client(RAW,B,policy); cfg=m.load_config(); assert cfg['timeout_seconds']<=90
ITEMS=OUT/'items-v1'; RESULTS=OUT/'results-v1.jsonl'; ATTEMPTS=OUT/'attempts-v1.jsonl'
ITEMS.mkdir(parents=True,exist_ok=True)
tokenizer=None
from tokenizers import Tokenizer
tokenizer=Tokenizer.from_file(str(m.TOK));tokenizer.enable_truncation(max_length=384,strategy='longest_first')
def send(qid,p,slot,previous_request=None):
    g=m.load_source_gate(ROOT);m.source_recheck(g,tokenizer,p)
    prompt=m.prompt([p]); ph=m.sha(prompt.encode())
    # Budget is checked under the shared lock immediately before each transmission.
    # Future budget uses all still-authorized primary/fallback slots, which only shrinks after a strict negative.
    with provider_lock(B):
        live=[json.loads(x.read_text(encoding='utf8')) for x in B.rglob('*.request.json')]
        prior=len(ATTEMPTS.read_text(encoding='utf8').splitlines()) if ATTEMPTS.exists() else 0
        # Recompute the worst-case tail by validating the immutable preflight attempt ledger against current packets.
        remaining=[]
        for e in targets:
            for s in ('primary','fallback'):
                pp=(old[e[1]] if e[1] and s=='primary' else fresh[e[2]] if s=='primary' else fresh[e[3]])
                hh=m.sha(m.prompt([pp]).encode())
                if not any(json.loads(x).get('prompt_sha256')==hh for x in ATTEMPTS.read_text(encoding='utf8').splitlines()) if ATTEMPTS.exists() else True:
                    remaining.append(len(m.prompt([pp]).encode())+8024)
        assert len(live)+len(remaining)<=600 and sum(x.get('reservation',0) for x in live)+sum(remaining)<=15000000, 'STOP_LIVE_BUDGET'
        raw,name=client.request(prompt)
    paths={s:RAW/(name+s) for s in ('.request.json','.json','.wire.json')}
    r={'request_id':name,'query_id':qid,'candidate_id':p['id'],'candidate_chunk_id':p['candidate_chunk_id'],'slot':slot,'retry_of':previous_request,'request_sha256':m.fh(paths['.request.json']),'raw_sha256':m.fh(paths['.json']),'wire_sha256':m.fh(paths['.wire.json']) if paths['.wire.json'].exists() else None,'prompt_sha256':ph,'packet_sha256':m.sha(json.dumps(p,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()),'actual_model':raw.get('actual_model'),'usage':raw.get('usage',{}),'ok':raw.get('ok'),'finish_reason':None,'schema_valid':False,'decisions':[],'train_admitted':False}
    refs={'request_id':name,'request_sha256':r['request_sha256'],'raw_sha256':r['raw_sha256'],'wire_sha256':r['wire_sha256']}
    error=None
    try:
        assert raw.get('ok') is True, str(raw.get('error'))+':'+str(raw.get('detail'))
        wire=json.loads(paths['.wire.json'].read_text(encoding='utf8'));request=json.loads(paths['.request.json'].read_text(encoding='utf8'))
        r['finish_reason']=wire['choices'][0].get('finish_reason')
        assert wire.get('model') in cfg['actual_models'] and r['finish_reason']=='stop'
        assert request.get('prompt')==prompt and request.get('prompt_sha256')==ph
        response=parse_json_response(wire['choices'][0]['message']['content']);assert response==raw['response']
        vs=response.get('verdicts');assert isinstance(vs,list) and len(vs)==1 and vs[0].get('id')==p['id']
        v=vs[0];d=m.validate(p,v)
        decisions=[{'id':p['id'],'query_id':qid,'label':d['label'],'schema_valid':d['schema_valid'],'verified_negative':d['verified_negative'],'verdict':v,'packet_sha256':r['packet_sha256'],'fact_revision_sha256':p['fact_revision_sha256'],'positive_packet_sha256':p['positive_packet_sha256'],'candidate_chunk_id':p['candidate_chunk_id'],'candidate_family':p['candidate_family'],'source_group_id':p['source_group_id'],'candidate_body_sha256':p['candidate_source_text_sha256'],'candidate_visible_sha256':p['candidate_visible_sha256'],'source_gate_receipt':p['source_gate_receipt'],'receipt_hashes':refs}]
        r.update(schema_valid=True,decisions=decisions)
    except Exception as exc:
        error=type(exc).__name__+':'+str(exc);r['error']=error
        r['decisions']=[{'id':p['id'],'query_id':qid,'label':'unlabeled','schema_valid':False,'verified_negative':False,'error':error,'fact_revision_sha256':p['fact_revision_sha256'],'positive_packet_sha256':p['positive_packet_sha256'],'candidate_chunk_id':p['candidate_chunk_id'],'candidate_family':p['candidate_family'],'source_group_id':p['source_group_id'],'candidate_body_sha256':p['candidate_source_text_sha256'],'candidate_visible_sha256':p['candidate_visible_sha256'],'source_gate_receipt':p['source_gate_receipt'],'receipt_hashes':refs}]
    persist_batch_checkpoint(ITEMS,RESULTS,r)
    with ATTEMPTS.open('a',encoding='utf8') as f:f.write(json.dumps({**r,'decisions':r['decisions']},ensure_ascii=False)+'\n')
    print(json.dumps({'query_id':qid,'slot':slot,'request_id':name,'ok':raw.get('ok'),'actual_model':r.get('actual_model'),'finish_reason':r.get('finish_reason'),'schema_valid':r.get('schema_valid'),'label':r['decisions'][0]['label'],'verified_negative':r['decisions'][0]['verified_negative'],'error':error},ensure_ascii=False),flush=True)
    return r
summ=[]
for qid,retry_id,primary_id,fallback_id in targets:
    p=old[retry_id] if retry_id else fresh[primary_id]
    a=send(qid,p,'api581-single-retry' if retry_id else 'new-primary',previous_request=('api-581-0e8a2e454ca1ca87' if retry_id=='s500_0454::source-safe-remine::1' else 'api-581-0e8a2e454ca1ca87') if retry_id else None)
    chosen=[a]
    if a['decisions'][0]['verified_negative'] is not True:
        b=send(qid,fresh[fallback_id],'distinct-chunk-fallback',previous_request=a['request_id']);chosen.append(b)
    summ.append({'query_id':qid,'attempts':[x['request_id'] for x in chosen],'labels':[x['decisions'][0]['label'] for x in chosen],'negative_count':sum(x['decisions'][0]['verified_negative'] is True for x in chosen),'slot_filled':any(x['decisions'][0]['verified_negative'] is True for x in chosen)})
    (OUT/'checkpoint-v1.json').write_text(json.dumps({'schema':'safe-negative-remine-v2-checkpoint-v1','completed_queries':summ,'pending_queries':[x[0] for x in targets[len(summ):]],'train_admitted':False},ensure_ascii=False,indent=2)+'\n',encoding='utf8')
print(json.dumps({'schema':'safe-negative-remine-v2-run-summary-v1','queries':summ,'train_admitted':False},ensure_ascii=False))
