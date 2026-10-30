import importlib.util,json,hashlib
from pathlib import Path
ROOT=Path('.').resolve();V1=ROOT/'reports/question-pool-safe-negative-remine-v1';OUT=ROOT/'reports/question-pool-safe-negative-remine-v2';RAW=ROOT/'reports/question-pool-semantic-review-v1/safe-negative-remine-v3/raw'
spec=importlib.util.spec_from_file_location('run6',V1/'continue_run_v6.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
packets={p['id']:p for p in map(json.loads,(V1/'review-packets.jsonl').read_text(encoding='utf8').splitlines())}
packets.update({p['id']:p for p in map(json.loads,(OUT/'root-selected-candidate-packets-v1.jsonl').read_text(encoding='utf8').splitlines())})
attempts={a['candidate_id']:a for f in ('attempts-v1.jsonl','attempts-v2.jsonl') for a in map(json.loads,(OUT/f).read_text(encoding='utf8').splitlines())}
ids=['s500_0454::source-safe-remine::1','s500_0458::source-safe-remine::0','coverage_ed5e74e476b02bd8::source-safe-remine-v2::2','wave-b-09::source-safe-remine-v2::2','wave-b-10::source-safe-remine-v2::2']
checks=[]
for cid in ids:
    p=packets[cid];a=attempts[cid];r=a['decisions'][0]
    assert r['verified_negative'] is True and r['label']=='negative' and a['schema_valid'] is True
    for suff,key in [('.request.json','request_sha256'),('.json','raw_sha256'),('.wire.json','wire_sha256')]:assert m.fh(RAW/(a['request_id']+suff))==a[key]
    w=json.loads((RAW/(a['request_id']+'.wire.json')).read_text(encoding='utf8'))
    assert w['model']=='gemini-3.8-flash-n' and w['choices'][0].get('finish_reason')=='stop'
    checks.append({'candidate_id':cid,'query_id':p['query_id'],'query':p['query'],'query_sha256':p['query_visible_sha256'],'required_facts':p['required_facts'],'required_facts_sha256':m.sha(json.dumps(p['required_facts'],ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()),'candidate_visible_excerpt':p['candidate_passage_visible'],'candidate_visible_sha256':p['candidate_visible_sha256'],'candidate_body_sha256':p['candidate_source_text_sha256'],'source':{'chunk_id':p['candidate_chunk_id'],'family':p['candidate_family'],'source_group_id':p['source_group_id'],'split':p['candidate_split'],'train_admitted':p['candidate_train_admitted'],'source_md':p['source_md'],'source_revision_sha256':p['source_revision_sha256'],'source_file_sha256':p['source_file_sha256'],'source_gate_receipt':p['source_gate_receipt']},'provider':{'request_id':a['request_id'],'request_sha256':a['request_sha256'],'raw_sha256':a['raw_sha256'],'wire_sha256':a['wire_sha256'],'actual_model':a['actual_model'],'finish_reason':a['finish_reason'],'schema_valid':a['schema_valid'],'usage':a['usage'],'model_verdict':r['verdict']},'root_review':{'reviewer':'Codex root','decision':'negative','verified_zero_required_facts':True,'reason':'Independent root semantic audit found zero required facts supported; source/hash/SourceGate/visibility matched.'}})
report={'schema':'safe-negative-remine-v2-root-semantic-review-v1','reviewer':'Codex root','review_date':'2026-10-30','review_scope':'Five candidates used to fill the remaining negative slots; root independently checked semantic verdicts and exact source/hash/SourceGate/visibility.','reviewed_count':len(checks),'all_root_dispositions_negative':all(x['root_review']['decision']=='negative' for x in checks),'candidates':checks,'train_admitted':False}
path=OUT/'root-semantic-review-v1.json';path.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
print(json.dumps({'path':str(path),'sha256':m.fh(path),'reviewed_count':len(checks),'all_negative':report['all_root_dispositions_negative'],'train_admitted':False},ensure_ascii=False))
