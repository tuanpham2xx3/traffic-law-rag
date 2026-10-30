"""Resumable Gemini source-unit extraction; Silver only, never TRAIN admission."""
from __future__ import annotations
import argparse
from collections import Counter
from contextlib import contextmanager
import hashlib,json,os,re,time
from pathlib import Path
from tools.data.question_pool_campaign import rows,sha,digest
from tools.data.question_pool_source_rebind import verify_manifest
from tools.data.question_pool_semantic_review import BoundedClient,write
from tools.data.question_pool_proposition_pilot_v2 import PROMPT,ATOM_POLICY,heading_only,validate,safe_sender

POLICY={'request_limit':500,'token_reservation_limit':15000000,
 'authorization':'Parent root authorized full92family extraction 2026-10-30 under renewed user end-to-end authority; carry all prior reservations.'}
EXTRA='''Extract TARGET bodies only. Parent/dependency context is scope evidence, not extra targets. For every target body return a body_dispositions entry {source_unit_id,status:"extracted|reference_dependency|heading_locator|out_of_domain|uncertain",reason}. A source reference without its substantive content is reference_dependency, not a standalone answer unit. Preserve OR alternatives, negations, subjects, certificate types, deadlines and conditions. Do not write Thai or foreign-script garbage. Empty units are permitted with explicit dispositions. Complete all target bodies. Return units with minimal exact contiguous quotes; do not reprint metadata or source packet. '''

def bounded_article(text,number):
    matches=list(re.finditer(r'(?m)^(?:#+\s*)?Điều\s+'+str(number)+r'\.\s',text))
    if len(matches)!=1:raise ValueError('article_heading_not_unique')
    start=matches[0].start();end=len(text)
    following=re.search(r'(?m)^(?:(?:#+\s*)?Điều\s+\d+\.|Nơi nhận:|Phụ lục(?:\s|$)|PHỤ LỤC(?:\s|$))',text[matches[0].end():])
    if following:end=matches[0].end()+following.start()
    return start,end

def build_packets(scopes,limit=4000):
    packets=[];dispositions=[]
    for scope in scopes:
        family=scope['canonical_family'];units=scope['source_units']
        locators=[u for u in units if heading_only(u['text'])]
        targets=[]
        for u in units:
            if heading_only(u['text']):dispositions.append({'canonical_family':family,'unit_id':u['unit_id'],'status':'heading_locator'});continue
            if len(u['text'])>limit:
                dispositions.append({'canonical_family':family,'unit_id':u['unit_id'],'status':'blocked_oversize_body','chars':len(u['text'])});continue
            targets.append(u)
        groups=[];group=[];size=0
        for u in targets:
            if group and size+len(u['text'])>limit:groups.append(group);group=[];size=0
            group.append(u);size+=len(u['text'])
        if group:groups.append(group)
        # All family context is retained below a declared cap; larger context is
        # explicitly partial and unresolved references must not be inferred.
        context=[];context_size=0
        for u in units:
            if context_size+len(u['text'])>18000:break
            context.append({'unit_id':u['unit_id'],'text':u['text']});context_size+=len(u['text'])
        for i,g in enumerate(groups,1):
            bs=[{k:u[k] for k in ('unit_id','text','body_sha256','source_records') if k in u} for u in g]
            p={'id':family+'::coverage_batch_'+str(i),'canonical_family':family,'bodies':bs,
               'parent_locators':[{'unit_id':u['unit_id'],'text':u['text']} for u in locators],
               'dependency_context':context,'dependency_context_complete':len(context)==len(units),
               'instrument_scope':scope.get('instrument_scope'),'source_relative':True,'train_admitted':False}
            p['source_hash']=digest(bs);packets.append(p)
            for u in g:dispositions.append({'canonical_family':family,'unit_id':u['unit_id'],'packet_id':p['id'],'status':'pending_extraction'})
    return packets,dispositions

def corrected_scopes(scopes,root):
    """Two verified last-article spans replace inherited appendix spill locally."""
    corrections=[];result=[];inputs={}
    for scope in scopes:
        family=scope['canonical_family']
        if family not in {'ND-156-2024::dieu_29','ND-184-2025::dieu_28'}:result.append(scope);continue
        mdpaths={r['source_md'] for u in scope['source_units'] for r in u['source_records']}
        if len(mdpaths)!=1:raise ValueError('source_md_not_unique:'+family)
        md=root/next(iter(mdpaths));text=md.read_text(encoding='utf-8');number=int(family.rsplit('_',1)[1]);start,end=bounded_article(text,number)
        original=text[start:end];runtime=re.sub(r'<!--.*?-->','',original,flags=re.S).strip()
        h=hashlib.sha256(runtime.encode()).hexdigest();unit={'unit_id':'verified-article-span:'+h[:24],'text':runtime,'body_sha256':h,
          'source_records':[{'source_md':str(md),'source_file_sha256':sha(md),'span_start':start,'span_end':end,'exact_source_span_sha256':hashlib.sha256(original.encode()).hexdigest()}]}
        inputs[str(md)]=sha(md)
        corrections.append({'canonical_family':family,'old_unit_ids':[u['unit_id'] for u in scope['source_units']],
          'replacement_unit_id':unit['unit_id'],'source_md':str(md),'source_file_sha256':sha(md),'span_start':start,'span_end':end,
          'reason':'Inherited last-article heading extended into distribution list and appendices; structure correction only, no legal text mutation.',
          'old_units_disposition':'excluded_from_this_article_inventory_kept_for_separate_appendix_scope_review',
          'domain_note':'ND184 mixed security/order instrument; generic validity/admin units require road-domain scope review, not automatic road classification.' if number==28 else 'Road auction instrument; appendix contents remain separate.'})
        scope={**scope,'source_units':[unit],'instrument_scope':text[:text.find('Điều 1.')] if 'Điều 1.' in text else None};result.append(scope)
    return result,corrections,inputs

@contextmanager
def provider_lock(root,timeout=180):
    path=root/'.api-reservation.lock';start=time.monotonic();fd=None
    while fd is None:
        try:fd=os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY)
        except FileExistsError:
            if time.monotonic()-start>timeout:raise RuntimeError('provider_lock_timeout_no_stale_deletion')
            time.sleep(.5)
    try:
        os.write(fd,json.dumps({'pid':os.getpid(),'owner':'coverage_execution'}).encode());os.close(fd);fd=None
        yield
    finally:path.unlink(missing_ok=True)

def projection(packet):
    bodies=[{'unit_id':'b'+str(i),'text':b['text']} for i,b in enumerate(packet['bodies'],1)]
    return {'id':'job_'+digest(packet)[:16],'source_hash':digest(bodies),'canonical_family':packet['canonical_family'],
      'bodies':bodies,'parent_locators':[u['text'] for u in packet['parent_locators']],
      'dependency_context':[u['text'] for u in packet['dependency_context']],'dependency_context_complete':packet['dependency_context_complete'],
      'instrument_scope':packet.get('instrument_scope'),'source_relative':True}

def project_prompt(packet):
    projected=projection(packet)
    return PROMPT+ATOM_POLICY+EXTRA+'REVISION body-evidence-v3: Omit quote strings from output units. Instead select the exact target source_unit_id bN. The local verifier will attach the full unchanged target body as quote with explicit quote_provenance; this is not a model-authored quote. Fact meaning still requires semantic review. Copy job id and source_hash exactly. body_dispositions must contain TARGET bN only, never parent/dependency-context entries. source_unit_id must be one of '+','.join(b['unit_id'] for b in projected['bodies'])+'. '+json.dumps(projected,ensure_ascii=False)

def derive_body_quotes(packet,response):
    if not isinstance(response,dict):return response
    result=json.loads(json.dumps(response,ensure_ascii=False));bodies={b['unit_id']:b['text'] for b in packet['bodies']}
    for unit in result.get('units',[]) if isinstance(result.get('units'),list) else []:
        if isinstance(unit,dict) and unit.get('source_unit_id') in bodies:
            unit['model_quote_original']=unit.get('quote')
            unit['quote']=bodies[unit['source_unit_id']]
            unit['quote_provenance']='local_exact_full_target_body_selected_by_model_alias'
    return result

def validation(packet,raw):
    if raw.get('ok') is not True:return ['provider_failure:'+str(raw.get('error'))]
    response=derive_body_quotes(packet,raw.get('response'));errors=validate(packet,response)
    ds=response.get('body_dispositions') if isinstance(response,dict) else None
    if not isinstance(ds,list):return errors+['body_dispositions_missing']
    ids=[d.get('source_unit_id') for d in ds if isinstance(d,dict)]
    expected={b['unit_id'] for b in packet['bodies']}
    if len(ids)!=len(ds) or len(set(ids))!=len(ids) or set(ids)!=expected:errors.append('body_disposition_set_mismatch')
    for d in ds:
        if not isinstance(d,dict) or d.get('status') not in {'extracted','reference_dependency','heading_locator','out_of_domain','uncertain'} or not isinstance(d.get('reason'),str):errors.append('invalid_body_disposition')
    for u in (response.get('units') or []):
        if not isinstance(u,dict):continue
        for key in ('conditions','thresholds','exceptions'):
            if not isinstance(u.get(key),list) or any(not isinstance(x,str) for x in u[key]):errors.append('invalid_'+key+':'+str(u.get('id')))
    return sorted(set(errors))

def verify_attempt(packet,attempt):
    path=Path(attempt['raw'])
    if sha(path)!=attempt['raw_sha256']:raise ValueError('raw_hash_changed')
    request_path=path.with_name(path.stem+'.request.json')
    request=json.loads(request_path.read_text(encoding='utf-8'));raw=json.loads(path.read_text(encoding='utf-8'))
    if hashlib.sha256(request.get('prompt','').encode()).hexdigest()!=attempt['prompt_sha256'] or request.get('prompt_sha256')!=attempt['prompt_sha256']:
        raise ValueError('request_prompt_hash_changed')
    if request.get('model') not in {'ag/gemini-3-flash','ag/claude-sonnet-4-6'} or raw.get('model')!=request['model']:raise ValueError('review_model_changed')
    base=project_prompt(packet)
    if not request['prompt'].startswith(base):raise ValueError('projected_packet_not_in_prompt')
    if attempt['packet_sha256']!=digest(packet):raise ValueError('attempt_packet_changed')
    if validation(projection(packet),raw)!=attempt['validation_errors']:raise ValueError('validation_reconstruction_changed')
    return raw

def prepare(root,output,budget_root):
    families=root/'reports/question-pool-coverage-eligible-family-v1';source=root/'reports/question-pool-coverage-source-inventory-v2';split=root/'reports/question-pool-split-resolution-v6'
    for f in (families,source,split):
        if issues:=verify_manifest(root,f):raise ValueError((str(f),issues))
    eligible={r['canonical_family'] for r in rows(families/'family-review-jobs.jsonl')}
    scopes=[r for r in rows(source/'semantic-review-jobs.jsonl') if r['canonical_family'] in eligible]
    if len(scopes)!=92 or len(eligible)!=92:raise ValueError('eligible_family_drift')
    scopes,corrections,inputs=corrected_scopes(scopes,root)
    packets,dispositions=build_packets(scopes)
    output.mkdir(parents=True,exist_ok=False)
    write(output/'packets.json',packets);write(output/'structural-dispositions.json',dispositions);write(output/'source-structure-corrections.json',corrections)
    ledger=[json.loads(p.read_text(encoding='utf-8')) for p in budget_root.rglob('*.request.json')]
    planned=sum(len(project_prompt(p).encode())+8024 for p in packets)
    preflight={'families':len(scopes),'packets':len(packets),'target_bodies':sum(len(p['bodies']) for p in packets),'structural_dispositions':len(dispositions),
      'prior_calls':len(ledger),'planned_calls':len(packets),'total_calls':len(ledger)+len(packets),
      'prior_reservation':sum(r['reservation'] for r in ledger),'planned_reservation':planned,'total_reservation':sum(r['reservation'] for r in ledger)+planned,
      'policy':POLICY,'feasible':len(ledger)+len(packets)<=500 and sum(r['reservation'] for r in ledger)+planned<=15000000,
      'semantic_denominator_verified':False,'train_admitted':False}
    write(output/'preflight.json',preflight)
    for f in (families,source,split):inputs[str(f/'manifest.json')]=sha(f/'manifest.json')
    controls=budget_root/'coverage-contract-controls-v3'
    for name in ('root-independent-gate.json','packets.json','results.json','manifest.json'):
        if not (controls/name).exists():raise ValueError('control_proof_missing:'+name)
        inputs[str(controls/name)]=sha(controls/name)
    inputs[str(root/'tools/data/question_pool_coverage_execution_v2.py')]=sha(root/'tools/data/question_pool_coverage_execution_v2.py')
    inputs[str(root/'tools/data/question_pool_proposition_pilot_v2.py')]=sha(root/'tools/data/question_pool_proposition_pilot_v2.py')
    write(output/'inputs.json',inputs);return preflight

def run(root,output,budget_root):
    inputs=json.loads((output/'inputs.json').read_text(encoding='utf-8'))
    if any(sha(Path(p))!=h for p,h in inputs.items()):raise ValueError('input_hash_drift')
    preflight=json.loads((output/'preflight.json').read_text(encoding='utf-8'))
    if not preflight['feasible']:raise RuntimeError('STOP_PREFLIGHT_BUDGET')
    gate_path=budget_root/'coverage-contract-controls-v3/root-independent-gate.json'
    if not gate_path.exists():raise RuntimeError('STOP_ROOT_CONTROL_GATE_MISSING')
    gate=json.loads(gate_path.read_text(encoding='utf-8'))
    if gate.get('bulk_execution_permitted') is not True or gate.get('reviewer')!='Codex /root':raise RuntimeError('STOP_ROOT_CONTROL_GATE')
    packets=json.loads((output/'packets.json').read_text(encoding='utf-8'))
    statepath=output/'state.json';state=json.loads(statepath.read_text(encoding='utf-8')) if statepath.exists() else {'packets':{},'complete':False}
    if not statepath.exists():
        controls=json.loads((gate_path.parent/'results.json').read_text(encoding='utf-8'))
        byid={p['id']:p for p in packets}
        for control in controls:
            packet=byid.get(control['id'])
            if packet is None or control['packet_sha256']!=digest(packet) or control['validation_errors']:raise ValueError('control_reuse_not_exact')
            rawpath=Path(control['raw']);request=json.loads(rawpath.with_name(rawpath.stem+'.request.json').read_text(encoding='utf-8'))
            attempt={'raw':str(rawpath),'raw_sha256':control['raw_sha256'],'packet_sha256':digest(packet),
              'prompt_sha256':request['prompt_sha256'],'validation_errors':[],'reviewer':'9router/ag/gemini-3-flash',
              'independent_review_pending':False,'control_reused':True,'root_gate_sha256':sha(gate_path)}
            verify_attempt(packet,attempt)
            state['packets'][packet['id']]={'packet_sha256':digest(packet),'attempts':[attempt]}
        write(statepath,state)
    client=BoundedClient(output/'raw','ag/claude-sonnet-4-6',budget_root=budget_root,policy=POLICY,send=safe_sender(output/'raw','ag/claude-sonnet-4-6'))
    consecutive_invalid=0
    for packet in packets:
        entry=state['packets'].setdefault(packet['id'],{'packet_sha256':digest(packet),'attempts':[]})
        if entry['packet_sha256']!=digest(packet):raise ValueError('packet_changed')
        for attempt in entry['attempts']:verify_attempt(packet,attempt)
        if any(not a['validation_errors'] for a in entry['attempts']):continue
        for attempt in range(len(entry['attempts']),2):
            prompt=project_prompt(packet)
            if attempt:prompt+='\nPrevious validation errors: '+json.dumps(entry['attempts'][-1]['validation_errors'])+'. Copy the requested job id and body bN identifiers exactly; every quote must be contiguous verbatim text, not joined fragments. Return complete valid JSON.'
            with provider_lock(budget_root):raw,name=client.request(prompt)
            errors=validation(projection(packet),raw)
            entry['attempts'].append({'raw':str(output/'raw'/(name+'.json')),'raw_sha256':sha(output/'raw'/(name+'.json')),
              'packet_sha256':digest(packet),'prompt_sha256':hashlib.sha256(prompt.encode()).hexdigest(),'validation_errors':errors,
              'reviewer':'9router/ag/claude-sonnet-4-6','independent_review_pending':True})
            write(statepath,state)
            if not errors:break
        consecutive_invalid=0 if any(not a['validation_errors'] for a in entry['attempts']) else consecutive_invalid+1
        completed=sum(any(not a['validation_errors'] for a in e['attempts']) for e in state['packets'].values())
        print(json.dumps({'visited':len(state['packets']),'total':len(packets),'valid_extractions':completed}),flush=True)
        if consecutive_invalid>=3:
            write(output/'stop.json',{'status':'STOP_REPEATED_SCHEMA_FAILURE','failed_consecutive_packets':3});break
    state['complete']=len(state['packets'])==len(packets);write(statepath,state)
    export(output,budget_root,packets,state)

def export(output,budget_root,packets,state):
    units=[];dispositions=[];failed=[]
    for p in packets:
        entry=state['packets'].get(p['id']);valid=next((a for a in (entry or {}).get('attempts',[]) if not a['validation_errors']),None)
        if not valid:failed.append(p['id']);continue
        raw=verify_attempt(p,valid);response=derive_body_quotes(projection(p),raw['response'])
        aliases={'b'+str(i):b['unit_id'] for i,b in enumerate(p['bodies'],1)}
        for u in response['units']:units.append({**u,'id':p['id']+'::'+u['id'],'source_unit_id':aliases[u['source_unit_id']],'model_source_unit_alias':u['source_unit_id'],'canonical_family':p['canonical_family'],'packet_sha256':digest(p),'source_hash':p['source_hash'],'reviewer':valid['reviewer'],'raw_sha256':valid['raw_sha256'],'independent_review_pending':True,'semantic_denominator_verified':False})
        for d in response['body_dispositions']:dispositions.append({**d,'source_unit_id':aliases[d['source_unit_id']],'model_source_unit_alias':d['source_unit_id'],'canonical_family':p['canonical_family'],'packet_id':p['id'],'independent_review_pending':True})
    (output/'extracted-units.jsonl').write_text(''.join(json.dumps(u,ensure_ascii=False)+'\n' for u in units),encoding='utf-8')
    write(output/'model-body-dispositions.json',dispositions)
    requests=[json.loads(p.read_text(encoding='utf-8')) for p in budget_root.rglob('*.request.json')]
    summary={'families':len({p['canonical_family'] for p in packets}),'packets':len(packets),'valid_packets':len(packets)-len(failed),'failed_packet_ids':failed,
      'silver_units':len(units),'classifications':dict(Counter(u['classification'] for u in units)),
      'shared_calls':len(requests),'shared_reservation':sum(r['reservation'] for r in requests),'semantic_denominator_verified':False,'coverage_percent':None,'train_admitted':False,
      'gate':'WAIT_INDEPENDENT_COVERAGE_REVIEW' if not failed else 'CONTINUE_FAILED_PACKET_RECOVERY'}
    write(output/'summary.json',summary)
    write(output/'manifest.json',{'inputs':json.loads((output/'inputs.json').read_text(encoding='utf-8')),'outputs':{str(p.relative_to(output)):sha(p) for p in output.rglob('*') if p.is_file() and p.name!='manifest.json'},'model_silver_only':True})
    print(json.dumps(summary),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',required=True,type=Path);p.add_argument('--prepare',action='store_true');a=p.parse_args()
    root=Path.cwd();budget=root/'reports/question-pool-semantic-review-v1'
    print(json.dumps(prepare(root,a.output.resolve(),budget))) if a.prepare else run(root,a.output.resolve(),budget)
