"""Current-fact negative review; partial/uncertain remains separate from negatives."""
from __future__ import annotations
import argparse,hashlib,json
from collections import Counter
from pathlib import Path
from tools.data.question_pool_campaign import digest,rows,sha
from tools.data.question_pool_source_rebind import verify_manifest
from tools.data.question_pool_semantic_review import BoundedClient,verify_packet_integrity
from tools.data.verify_reranker_negatives import PROMPT


def adjudicate_negative(packet,result):
    valid=isinstance(result,dict) and result.get('id')==packet['id']
    if not valid:return {'schema_valid':False,'verified_negative':False,'label':'unlabeled'}
    indices=result.get('supported_fact_indices')
    valid=(result.get('support') in {'none','partial','full','uncertain'} and type(result.get('uncertain')) is bool and type(result.get('needs_external_context')) is bool
      and isinstance(indices,list) and all(type(i) is int and 0<=i<len(packet['required_facts']) for i in indices)
      and isinstance(result.get('reason'),str) and bool(result['reason'].strip()))
    verified=valid and result['support']=='none' and indices==[] and result['uncertain'] is False and result['needs_external_context'] is False
    label='negative' if verified else 'partial' if valid and result['support']=='partial' else 'positive' if valid and result['support']=='full' else 'unlabeled'
    return {'schema_valid':bool(valid),'verified_negative':bool(verified),'label':label}


def verify_response(packet,entry,raw,request,batch):
    prompt=PROMPT+json.dumps(batch,ensure_ascii=False);phash=hashlib.sha256(prompt.encode()).hexdigest()
    if entry.get('packet_sha256')!=digest(packet) or entry.get('fact_revision_sha256')!=packet['fact_revision_sha256']:raise ValueError('negative_packet_fact_hash')
    if request.get('prompt')!=prompt or request.get('prompt_sha256')!=phash or entry.get('prompt_sha256')!=phash:raise ValueError('negative_prompt_hash')
    if raw.get('ok') is not True or raw.get('model')!=request.get('model') or entry.get('reviewer')!='9router/'+raw.get('model',''):raise ValueError('negative_provider_provenance')
    verdicts=(raw.get('response') or {}).get('verdicts',[])
    ids=[v.get('id') for v in verdicts if isinstance(v,dict)]
    if len(ids)!=len(batch) or len(set(ids))!=len(ids) or set(ids)!={p['id'] for p in batch}:raise ValueError('negative_raw_batch_ids')
    verdict=next(v for v in verdicts if v['id']==packet['id'])
    if verdict!=entry.get('verdict'):raise ValueError('negative_raw_verdict')
    return adjudicate_negative(packet,verdict)


def run(root,output):
    if output.exists():raise FileExistsError(output)
    jobs_root=root/'reports/question-pool-new-path-negative-jobs-v1';audit_path=root/'reports/question-pool-independent-positive-audit-v1/all223-positive-candidate-audit.json'
    if issues:=verify_manifest(root,jobs_root):raise ValueError('jobs_manifest:'+str(issues))
    jobs=rows(jobs_root/'negative-draft-jobs.jsonl');audit=json.loads(audit_path.read_text(encoding='utf8'));reviews={r['id']:r for r in audit['reviews']}
    originals={p['id']:p for p in rows(root/'reports/question-pool-semantic-review-v1/packets-v2/packets.jsonl')}
    packets=[];excluded=[]
    for job in jobs:
        identifier=job['query_id'];review=reviews.get(identifier);original=originals[identifier]
        if not review or review.get('positive_pass') is not True:
            excluded.append({'job_id':job['id'],'query_id':identifier,'reason':'current_original_not_independently_accepted','review':review});continue
        if not verify_packet_integrity(original) or review.get('packet_sha256')!=original['packet_sha256'] or review.get('fact_revision_sha256')!=original['fact_revision_sha256']:
            raise ValueError('independent_acceptance_packet_stale:'+identifier)
        if job['query']!=original['query'] or job['required_facts']!=original['facts'] or job['fact_revision_sha256']!=original['fact_revision_sha256']:
            raise ValueError('job_not_current_facts:'+identifier)
        if job['candidate'].get('split')!='train' or job.get('source_family_protected') is not False:raise ValueError('candidate_source_not_train_safe')
        packets.append({'id':job['id'],'query':job['query'],'required_facts':[f['fact'] for f in job['required_facts']],
          'candidate_doc_id':job['candidate']['chunk_id'].split('::')[0],'candidate_passage_visible':job['candidate_visible'],
          'fact_revision_sha256':job['fact_revision_sha256'],'parent_positive_packet_sha256':original['packet_sha256'],
          'candidate_source_sha256':digest(job['candidate'])})
    batches=[packets[i:i+4] for i in range(0,len(packets),4)]
    if len(batches)>15:raise ValueError('negative_batch_limit')
    budget_root=root/'reports/question-pool-semantic-review-v1';policy={'request_limit':180,'token_reservation_limit':6000000,
      'authorization':'User renewed end-to-end execution 2026-10-30 after explicit budget checkpoint; all prior98 calls retained.'}
    prior=[json.loads(p.read_text(encoding='utf8')) for p in budget_root.rglob('*.request.json')]
    reserve=sum(len((PROMPT+json.dumps(b,ensure_ascii=False)).encode())+8024 for b in batches)
    if len(prior)+len(batches)>180 or sum(p['reservation'] for p in prior)+reserve>6000000:raise ValueError('STOP_NEGATIVE_BUDGET_NOT_FEASIBLE')
    output.mkdir(parents=True);raw_folder=budget_root/'new-path-negatives-v1/raw'
    if raw_folder.exists():raise ValueError('negative_raw_output_already_exists')
    def save(name,value):(output/name).write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    save('packets.json',packets);save('excluded-jobs.json',excluded)
    inputs={str(jobs_root/'manifest.json'):sha(jobs_root/'manifest.json'),str(jobs_root/'negative-draft-jobs.jsonl'):sha(jobs_root/'negative-draft-jobs.jsonl'),str(audit_path):sha(audit_path),
      str(root/'tools/data/question_pool_negative_review.py'):sha(root/'tools/data/question_pool_negative_review.py')}
    save('preflight.json',{'jobs_total':len(jobs),'eligible_jobs':len(packets),'excluded_jobs':len(excluded),'prior_requests':len(prior),'planned_requests':len(batches),
      'total_requests':len(prior)+len(batches),'total_reservation':sum(p['reservation'] for p in prior)+reserve,'policy':policy,'inputs':inputs})
    client=BoundedClient(raw_folder,'ag/gemini-3-flash',budget_root=budget_root,policy=policy);entries=[]
    for batch in batches:
        prompt=PROMPT+json.dumps(batch,ensure_ascii=False);raw,name=client.request(prompt)
        raw_path=raw_folder/(name+'.json');request_path=raw_folder/(name+'.request.json')
        inputs[str(raw_path)]=sha(raw_path);inputs[str(request_path)]=sha(request_path)
        response=raw.get('response');verdicts=response.get('verdicts',[]) if isinstance(response,dict) else []
        for packet in batch:
            found=[v for v in verdicts if isinstance(v,dict) and v.get('id')==packet['id']] if isinstance(verdicts,list) else []
            entry={'id':packet['id'],'packet_sha256':digest(packet),'fact_revision_sha256':packet['fact_revision_sha256'],'reviewer':'9router/ag/gemini-3-flash',
              'raw':str(raw_path),'raw_sha256':sha(raw_path),'request':str(request_path),'request_sha256':sha(request_path),
              'prompt_sha256':hashlib.sha256(prompt.encode()).hexdigest(),'verdict':found[0] if len(found)==1 else None,'batch_ids':[p['id'] for p in batch]}
            try:entry['decision']=verify_response(packet,entry,raw,json.loads(request_path.read_text(encoding='utf8')),batch)
            except ValueError as error:entry['decision']={'schema_valid':False,'verified_negative':False,'label':'unlabeled','reason':str(error)}
            entries.append(entry)
        save('results.json',{'reviews':entries,'train_admitted':False,'independent_negative_review_pending':True})
        if raw.get('ok') is not True:save('stop.json',{'reason':'provider_response_failed','raw':str(raw_path),'error':raw.get('error')});break
    by_query={}
    for packet in packets:
        query_id=next(j['query_id'] for j in jobs if j['id']==packet['id']);by_query.setdefault(query_id,[])
        entry=next((e for e in entries if e['id']==packet['id']),None)
        if entry and entry['decision']['verified_negative']:by_query[query_id].append(hashlib.sha256(packet['candidate_passage_visible'].encode()).hexdigest())
    summary={'eligible_jobs':len(packets),'reviewed':len(entries),'excluded_jobs':len(excluded),'schema_valid':sum(e['decision']['schema_valid'] for e in entries),
      'labels':dict(Counter(e['decision']['label'] for e in entries)),'queries_with_two_content_distinct_negatives':sum(len(set(v))>=2 for v in by_query.values()),
      'queries_insufficient_negatives':[k for k,v in by_query.items() if len(set(v))<2],'independent_negative_review_pending':True,'train_admitted':False,'semantic_stage_complete':False,
      'requests_used':len(list(raw_folder.glob('*.request.json'))),'original_32_paths_not_all_usable':True}
    save('audit.json',summary)
    if any(sha(Path(p))!=h for p,h in inputs.items()):raise ValueError('negative_inputs_changed_during_run')
    save('manifest.json',{'inputs':inputs,'outputs':{p.name:sha(p) for p in output.iterdir() if p.is_file()},'create_only':True})
    return summary


def main():
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args();print(json.dumps(run(Path.cwd(),a.output.resolve()),indent=2))
if __name__=='__main__':main()
