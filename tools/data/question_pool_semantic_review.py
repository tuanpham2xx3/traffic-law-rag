"""Revision-bound semantic review packets. Never grants TRAIN admission."""
from __future__ import annotations
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
from tools.data.question_pool_campaign import digest, rows, sha
from tools.data.full_semantic_audit import PROMPT as BASE_PROMPT, adjudicate
PROMPT=BASE_PROMPT+'For this offline contract: source_context_for_scope_only may identify omitted scope/enumerations, but facts must be supported by positive_visible. Missing prose answer is valid: judge query + facts + quotes; never reject solely for answer=null.\n'

PROTOCOL='question-pool-offline-pair384-v1'

def write(path,value):
    path.write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf-8')

def capture(tokenizer,query,passage):
    tokenizer.no_padding();tokenizer.enable_truncation(max_length=384)
    e=tokenizer.encode(query,passage)
    ends={s:max((b for seq,(a,b) in zip(e.sequence_ids,e.offsets) if seq==s and b>a),default=0) for s in (0,1)}
    return {'query_visible':query[:ends[0]],'positive_visible':passage[:ends[1]],'pair_tokens':len(e.ids),
            'query_complete':ends[0]==len(query),'passage_visible_end':ends[1],
            'pair_token_ids':list(e.ids),'sequence_ids':list(e.sequence_ids),'offsets':[list(v) for v in e.offsets]}

def prepare_packet(row,binding,tokenizer,tokenizer_sha256):
    if row['id']!=binding.get('id') or row['row_sha256']!=binding.get('row_sha256'):
        raise ValueError('stale_source_binding')
    destinations=binding.get('destinations') or []
    facts=row.get('required_facts')
    errors=[]
    if not isinstance(facts,list) or not facts or any(not isinstance(f,dict) or not isinstance(f.get('fact'),str) or not f['fact'].strip() or not isinstance(f.get('quote'),str) or not f['quote'] for f in facts):
        errors.append('invalid_facts');facts=[]
    if binding.get('disposition') not in ('source_equal','rebound','protected') or len(destinations)!=1:
        return None,['source_not_uniquely_bound']+errors
    source=destinations[0]
    passage=source.get('passage')
    # New offline contract explicitly uses raw canonical bytes; never claims live capture.
    if not isinstance(passage,str) or not passage:
        return None,['runtime_passage_not_bound']+errors
    required=('chunk_id','source_revision_sha256','canonical_family')
    if any(not source.get(k) for k in required):errors.append('incomplete_source_provenance')
    visible=capture(tokenizer,row['query'],passage)
    if not visible['query_complete']:errors.append('query_truncated')
    if any(f['quote'] not in visible['positive_visible'] for f in facts):errors.append('quote_not_runtime_visible')
    packet={'id':row['id'],'query':row['query'],'facts':facts,**visible,'negatives':[],
            'protocol':PROTOCOL,'query_stage':'offline_dataset_query_not_live_capture','source_context_for_scope_only':passage,'row_sha256':row['row_sha256'],'source_binding_sha256':digest(binding),
            'fact_revision_sha256':digest({'query':row['query'],'facts':facts}),'input_schema_collection':row.get('selected_revision',{}).get('collection'),
            'source':{k:source.get(k) for k in (*required,'source_group','split','source_edition','source_file_sha256','page_start','page_end','url','runtime_contract','source_revision_kind','source_revision_path','canonical_record_sha256')},
            'passage_sha256':hashlib.sha256(passage.encode()).hexdigest(),'tokenizer_sha256':tokenizer_sha256,
            'unresolved_split_metadata':not bool(source.get('source_group') and source.get('split')),'deterministic_errors':errors,'train_admitted':False}
    packet['packet_sha256']=digest(packet)
    return packet,errors

def verify_review(packet,entry,raw,batch=None):
    """Reconstruct validity from current packet/raw; ignore legacy accepted flags."""
    if entry.get('packet_sha256')!=packet['packet_sha256'] or entry.get('fact_revision_sha256')!=packet['fact_revision_sha256']:
        return {'schema_valid':False,'positive_pass':False,'reason':'stale_packet_or_facts'}
    if raw.get('ok') is not True or raw.get('model')!=entry.get('model') or not entry.get('reviewer'):
        return {'schema_valid':False,'positive_pass':False,'reason':'invalid_provenance'}
    expected=hashlib.sha256((PROMPT+json.dumps(batch if batch is not None else [packet],ensure_ascii=False)).encode()).hexdigest()
    if entry.get('prompt_sha256')!=expected:return {'schema_valid':False,'positive_pass':False,'reason':'prompt_changed'}
    response=raw.get('response',{})
    reviews=response.get('reviews',[]) if isinstance(response,dict) else []
    if not isinstance(reviews,list):reviews=[]
    matches=[r for r in reviews if isinstance(r,dict) and r.get('id')==packet['id']]
    if len(matches)!=1 or matches[0]!=entry.get('verdict'):return {'schema_valid':False,'positive_pass':False,'reason':'raw_verdict_mismatch'}
    result=adjudicate(packet,matches[0])
    result['positive_pass']=result['positive_pass'] and not packet['deterministic_errors']
    return result

def stratified_pilot(packets,limit=12):
    selected=[];seen=set()
    packets=[p for p in packets if not p['deterministic_errors']]
    collections=sorted({p.get('input_schema_collection') for p in packets},key=str)
    for collection in collections:
        group=[p for p in packets if p.get('input_schema_collection')==collection]
        families=set()
        for p in sorted(group,key=lambda p:p['id']):
            if p['source']['canonical_family'] in families:continue
            selected.append(p);seen.add(p['id']);families.add(p['source']['canonical_family'])
            if len(families)>=2:break
    for p in sorted(packets,key=lambda p:(-len(p['facts']),p['id'])):
        if len(selected)>=limit:break
        if p['id'] not in seen:selected.append(p);seen.add(p['id'])
    return selected[:limit]

class BoundedClient:
    """Persistent reservations include interrupted requests; no implicit retries."""
    def __init__(self,root,model,send=None,budget_root=None,policy=None):
        self.root=Path(root);self.root.mkdir(parents=True,exist_ok=True)
        self.budget_root=Path(budget_root) if budget_root else self.root
        if not self.root.resolve().is_relative_to(self.budget_root.resolve()):raise ValueError('budget_scope')
        self.config={'model':model,'request_limit':60,'token_reservation_limit':2000000,'probe_limit':3,'protocol':PROTOCOL}
        if policy is not None:
            if set(policy)!={'request_limit','token_reservation_limit','authorization'} or type(policy['request_limit']) is not int or type(policy['token_reservation_limit']) is not int or not policy['authorization']:raise ValueError('invalid_stage_policy')
            self.config.update(policy)
        p=self.root/'budget.json'
        if p.exists() and json.loads(p.read_text(encoding='utf-8'))!=self.config:raise ValueError('budget_changed_new_revision_required')
        if not p.exists():write(p,self.config)
        self.send=send or self._send
    def _send(self,prompt,name):
        from tools.data import pilot_synthetic_questions as api
        api.ROOT=self.root;api.MODEL=self.config['model']
        return api.call(prompt,name,timeout_seconds=60)
    def request(self,prompt,probe=False):
        receipts=list(self.budget_root.rglob('*.request.json'))
        prior=[json.loads(p.read_text(encoding='utf-8')) for p in receipts]
        reservation=len(prompt.encode())+8024
        if len(prior)>=self.config['request_limit'] or sum(r['reservation'] for r in prior)+reservation>self.config['token_reservation_limit']:raise RuntimeError('STOP_BUDGET')
        if probe and sum(r['probe'] for r in prior)>=3:raise RuntimeError('STOP_PROBE_LIMIT')
        completed=[json.loads(p.read_text(encoding='utf-8')) for p in sorted(self.budget_root.rglob('api-*.json'),key=lambda p:p.stat().st_mtime_ns) if not p.name.endswith(('.request.json','.wire.json'))]
        failures=0
        for r in reversed(completed):
            if r.get('ok') is True:break
            failures+=1
        if failures>=3:raise RuntimeError('STOP_PROVIDER_THREE_FAILURES')
        name='api-'+str(len(prior)).zfill(3)+'-'+digest(prompt)[:16]
        write(self.root/(name+'.request.json'),{'model':self.config['model'],'prompt':prompt,'prompt_sha256':hashlib.sha256(prompt.encode()).hexdigest(),'probe':probe,'reservation':reservation,'state':'reserved_before_send'})
        result=self.send(prompt,name)
        write(self.root/(name+'.json'),result)
        return result,name

def run_pilot(root,model='ag/gemini-3-flash',limit=12):
    """At most six serial requests, two packets each. No full-pool batch entry point."""
    if type(limit) is not int or not 1<=limit<=12:raise ValueError('pilot_limit')
    root=Path(root)
    packets=[p for p in rows(root/'pilot.jsonl')[:limit] if not p['deterministic_errors']]
    client=BoundedClient(root/'flash',model,budget_root=root.parent if (root.parent/'probe-campaign.json').exists() else root)
    output=[]
    for start in range(0,len(packets),2):
        batch=packets[start:start+2]
        prompt=PROMPT+json.dumps(batch,ensure_ascii=False)
        raw,name=client.request(prompt)
        for packet in batch:
            response=raw.get('response',{})
            reviews=response.get('reviews',[]) if isinstance(response,dict) else []
            matches=[v for v in reviews if isinstance(v,dict) and v.get('id')==packet['id']] if isinstance(reviews,list) else []
            entry={'id':packet['id'],'packet_sha256':packet['packet_sha256'],'fact_revision_sha256':packet['fact_revision_sha256'],
                   'reviewer':'9router/'+model,'model':model,'prompt_sha256':hashlib.sha256(prompt.encode()).hexdigest(),
                   'batch_packet_sha256':[p['packet_sha256'] for p in batch],
                   'raw':'flash/'+name+'.json','raw_sha256':sha(root/'flash'/(name+'.json')),'verdict':matches[0] if len(matches)==1 else None}
            entry['decision']=verify_review(packet,entry,raw,batch)
            output.append(entry)
        write(root/'pilot-results.json',{'reviews':output,'independent_audit_pending':True,'wave_locked':True,'semantic_stage_complete':False})
        if raw.get('ok') is not True:break
    return output

def independent_pilot_gate(entries,audits):
    """Any missing independent audit or false accept keeps the whole pilot locked."""
    byid={a.get('id'):a for a in audits}
    missing=[];false_accept=[]
    for e in entries:
        a=byid.get(e['id'])
        if not a or a.get('packet_sha256')!=e['packet_sha256'] or not a.get('reviewer') or not a.get('reason') or type(a.get('positive_pass')) is not bool:
            missing.append(e['id']);continue
        if e['decision']['positive_pass'] and a['positive_pass'] is False:false_accept.append(e['id'])
    return {'wave_locked':bool(missing or false_accept),'missing_audits':missing,'false_accept_ids':false_accept,'expand_audit_entire_pilot':bool(false_accept)}

def verify_packet_integrity(packet):
    return packet.get('packet_sha256')==digest({k:v for k,v in packet.items() if k!='packet_sha256'})

def remaining_preflight(packet_root,bindings_path,budget_root,batch_size=6):
    if type(batch_size) is not int or not 1<=batch_size<=6:raise ValueError('batch_size')
    packet_root=Path(packet_root);bindings_path=Path(bindings_path);budget_root=Path(budget_root)
    manifest=json.loads((packet_root/'manifest.json').read_text(encoding='utf-8'))
    for name,expected in manifest['inputs'].items():
        if sha(Path(name))!=expected:raise ValueError('packet_input_drift')
    for name,expected in manifest['outputs'].items():
        if sha(packet_root/name)!=expected:raise ValueError('packet_output_drift')
    packets=rows(packet_root/'packets.jsonl');byid={p['id']:p for p in packets}
    if len(byid)!=len(packets) or any(not verify_packet_integrity(p) for p in packets):raise ValueError('packet_digest_invalid')
    bindings={b['id']:b for b in rows(bindings_path)}
    eligible=[p for p in packets if bindings[p['id']]['disposition'] in ('source_equal','rebound') and not p['deterministic_errors']]
    if any(p['source_binding_sha256']!=digest(bindings[p['id']]) for p in eligible):raise ValueError('eligible_binding_drift')
    pilot=json.loads((packet_root/'pilot-results.json').read_text(encoding='utf-8'))['reviews']
    for entry in pilot:
        packet=byid[entry['id']];rawpath=packet_root/entry['raw']
        if sha(rawpath)!=entry['raw_sha256']:raise ValueError('pilot_raw_drift')
        hashes=entry.get('batch_packet_sha256') or []
        batch=[next(p for p in packets if p['packet_sha256']==h) for h in hashes]
        decision=verify_review(packet,entry,json.loads(rawpath.read_text(encoding='utf-8')),batch)
        if not decision['schema_valid']:raise ValueError('pilot_review_invalid')
    reviewed={p['id'] for p in pilot}
    pending=[p for p in eligible if p['id'] not in reviewed]
    batches=[pending[i:i+batch_size] for i in range(0,len(pending),batch_size)]
    prior=[json.loads(p.read_text(encoding='utf-8')) for p in budget_root.rglob('*.request.json')]
    reservation=sum(len((PROMPT+json.dumps(b,ensure_ascii=False)).encode())+8024 for b in batches)
    total_reservation=sum(p['reservation'] for p in prior)+reservation
    report={'eligible':len(eligible),'remaining':len(pending),'pilot_eligible':len(eligible)-len(pending),'batch_size':batch_size,
            'planned_requests':len(batches),'prior_requests':len(prior),'total_requests':len(prior)+len(batches),
            'planned_reservation':reservation,'total_reservation':total_reservation,'request_limit':60,'reservation_limit':2000000,
            'feasible':len(prior)+len(batches)<=60 and total_reservation<=2000000,
            'packet_manifest_sha256':sha(packet_root/'manifest.json'),'bindings_sha256':sha(bindings_path)}
    return report,batches,pilot

def run_remaining(packet_root,bindings_path,budget_root,gate_path,batch_size=6):
    """Explicit bounded content-only review; admission/negative labels are separate."""
    packet_root=Path(packet_root);budget_root=Path(budget_root);gate_path=Path(gate_path)
    gate=json.loads(gate_path.read_text(encoding='utf-8'))
    report,batches,pilot=remaining_preflight(packet_root,bindings_path,budget_root,batch_size)
    proofs={}
    for key in ('independent_reviews','pilot_results','source_v4_equivalence'):
        proof=gate.get(key) or {};path=Path(proof.get('path') or '__missing__')
        if not path.is_file() or sha(path)!=proof.get('sha256'):raise ValueError('independent_gate_proof:'+key)
        proofs[key]=json.loads(path.read_text(encoding='utf-8'))
    audits=proofs['independent_reviews'];audits=audits.get('reviews') if isinstance(audits,dict) else audits
    if not isinstance(audits,list) or len({a.get('id') for a in audits})!=len(audits):raise ValueError('invalid_independent_reviews')
    reconstructed=independent_pilot_gate(pilot,audits)
    if reconstructed['wave_locked'] or gate.get('wave_locked') is not False:raise ValueError('STOP_INDEPENDENT_PILOT_GATE')
    if proofs['pilot_results'].get('reviews')!=pilot:raise ValueError('pilot_gate_drift')
    equivalence=proofs['source_v4_equivalence']
    if equivalence.get('pilot_binding_unchanged') is not True or equivalence.get('v4_sha256')!=report['bindings_sha256']:raise ValueError('source_equivalence_drift')
    report.update({'gate_path':str(gate_path),'gate_sha256':sha(gate_path),'independent_gate_reconstructed':reconstructed})
    write(packet_root/'remaining-preflight.json',report)
    if not report['feasible']:
        write(packet_root/'remaining-stop.json',{'status':'STOP_BUDGET','evidence':report});return report
    folder=packet_root/'remaining-flash'
    if folder.exists() and list(folder.glob('*.request.json')):raise ValueError('resume_requires_existing_receipt_reconstruction')
    client=BoundedClient(folder,'ag/gemini-3-flash',budget_root=budget_root)
    output=[]
    for batch in batches:
        prompt=PROMPT+json.dumps(batch,ensure_ascii=False)
        raw,name=client.request(prompt)
        response=raw.get('response',{});reviews=response.get('reviews',[]) if isinstance(response,dict) else []
        for packet in batch:
            matches=[v for v in reviews if isinstance(v,dict) and v.get('id')==packet['id']] if isinstance(reviews,list) else []
            rawpath=folder/(name+'.json')
            entry={'id':packet['id'],'packet_sha256':packet['packet_sha256'],'fact_revision_sha256':packet['fact_revision_sha256'],
                   'reviewer':'9router/ag/gemini-3-flash','model':'ag/gemini-3-flash','prompt_sha256':hashlib.sha256(prompt.encode()).hexdigest(),
                   'batch_packet_sha256':[p['packet_sha256'] for p in batch],'raw':str(rawpath.relative_to(packet_root)),
                   'raw_sha256':sha(rawpath),'verdict':matches[0] if len(matches)==1 else None}
            entry['decision']=verify_review(packet,entry,raw,batch);output.append(entry)
        write(packet_root/'remaining-results.json',{'reviews':output,'independent_audit_pending':True,'train_admitted':False,'semantic_stage_complete':False,'preflight_sha256':sha(packet_root/'remaining-preflight.json')})
        if raw.get('ok') is not True:break
    return {'reviewed':len(output),'schema_valid':sum(e['decision']['schema_valid'] for e in output),'positive_pass':sum(e['decision']['positive_pass'] for e in output),'planned':report['remaining']}

STRICT_PROTOCOL='question-pool-semantic-subject-atomic-v2'
STRICT_PROMPT=PROMPT+"""MANDATORY FAILURE CONTROLS: The visible passage must establish the named authority/actor in the query, not merely describe its action. Never infer a subject from document/article names, prior knowledge, full-source metadata or a parent heading absent from positive_visible. A reference to a clause does not provide its unseen content. A fact saying only 'requirements/rules/specifications concerning X' is a topic label, not an atomic answer, even when its quote contains the true answer. Reject generic facts; list actual obligations/conditions/amounts/units/exceptions. Broad 'what requirements' questions need all requested answer components, not one selected point. Return the original review fields PLUS subject_scope_supported:boolean, subject_evidence:[{subject:string,quote:exact positive_visible substring}], facts_concrete:[boolean per supplied fact], complete_enumeration:boolean. If a subject cannot be proved from positive_visible, subject_scope_supported=false and scope_correct=false. Never fix data silently. Missing answer prose alone is not an error.\n"""

def strict_adjudicate(packet,result):
    if not isinstance(result,dict):return {'schema_valid':False,'positive_pass':False,'protocol':STRICT_PROTOCOL,'independent_semantic_certification':False}
    base=adjudicate(packet,result)
    concrete=result.get('facts_concrete') if isinstance(result,dict) else None
    valid=base['schema_valid'] and type(result.get('subject_scope_supported')) is bool and type(result.get('complete_enumeration')) is bool
    valid=valid and isinstance(concrete,list) and len(concrete)==len(packet['facts']) and all(type(v) is bool for v in concrete)
    evidence=result.get('subject_evidence') if isinstance(result,dict) else None
    valid=valid and isinstance(evidence,list)
    if not isinstance(evidence,list):evidence=[]
    for item in evidence:
        valid=valid and isinstance(item,dict) and isinstance(item.get('subject'),str) and bool(item.get('subject')) and isinstance(item.get('quote'),str) and bool(item.get('quote'))
        if isinstance(item,dict):valid=valid and item.get('quote','') in packet['positive_visible']
    if result.get('subject_scope_supported') is True and not evidence:valid=False
    required=packet.get('required_subjects',[])
    if result.get('subject_scope_supported') is True and any(not any(subject in e.get('quote','') for e in evidence if isinstance(e,dict)) for subject in required):valid=False
    return {'schema_valid':bool(valid),'positive_pass':bool(valid and base['positive_pass'] and result['subject_scope_supported'] and result['complete_enumeration'] and all(concrete)),
            'protocol':STRICT_PROTOCOL,'independent_semantic_certification':False}

def slim_strict_packet(packet,required_subjects=None):
    """Prompt projection only; full token/offset packet stays immutable on disk."""
    return {'id':packet['id'],'packet_sha256':packet['packet_sha256'],'query':packet['query'],'facts':packet['facts'],
            'positive_visible':packet['positive_visible'],'source_context_for_scope_only':packet['source_context_for_scope_only'],
            'required_subjects':required_subjects or []}

def run_strict_control_pilot(packet_root,output,budget_root,controls,policy):
    packet_root=Path(packet_root);output=Path(output);budget_root=Path(budget_root)
    if output.exists():raise ValueError('new_strict_revision_required')
    allpackets={p['id']:p for p in rows(packet_root/'packets.jsonl')}
    if len(controls)!=6 or len({c['id'] for c in controls})!=6:raise ValueError('control_count')
    packets=[]
    for control in controls:
        p=allpackets[control['id']]
        if not verify_packet_integrity(p):raise ValueError('packet_digest_invalid')
        packets.append(slim_strict_packet(p,control.get('required_subjects')))
    output.mkdir(parents=True)
    write(output/'controls.json',controls);write(output/'packets.json',packets)
    write(output/'manifest.json',{'protocol':STRICT_PROTOCOL,'original_packet_manifest_sha256':sha(packet_root/'manifest.json'),'controls_sha256':sha(output/'controls.json'),'packets_sha256':sha(output/'packets.json'),'prompt_sha256':hashlib.sha256(STRICT_PROMPT.encode()).hexdigest(),'budget_policy':policy,'model':'ag/gemini-3-flash','training_admitted':False})
    (output/'prompt.txt').write_text(STRICT_PROMPT,encoding='utf-8')
    client=BoundedClient(output/'raw','ag/gemini-3-flash',budget_root=budget_root,policy=policy)
    entries=[]
    for start in range(0,len(packets),2):
        batch=packets[start:start+2];prompt=STRICT_PROMPT+json.dumps(batch,ensure_ascii=False)
        raw,name=client.request(prompt)
        response=raw.get('response',{});reviews=response.get('reviews',[]) if isinstance(response,dict) else []
        for packet in batch:
            found=[r for r in reviews if isinstance(r,dict) and r.get('id')==packet['id']] if isinstance(reviews,list) else []
            verdict=found[0] if len(found)==1 else {}
            job={**packet,'negatives':[]}
            decision=strict_adjudicate(job,verdict)
            expected=next(c['expected_positive'] for c in controls if c['id']==packet['id'])
            entries.append({'id':packet['id'],'packet_sha256':packet['packet_sha256'],'verdict':verdict,'decision':decision,'expected_positive':expected,'control_matches':decision['schema_valid'] and decision['positive_pass']==expected,'raw':'raw/'+name+'.json','raw_sha256':sha(output/'raw'/(name+'.json')),'prompt_sha256':hashlib.sha256(prompt.encode()).hexdigest(),'reviewer':'9router/ag/gemini-3-flash'})
        write(output/'results.json',{'reviews':entries,'wave_locked':True,'root_independent_gate_pending':True,'controls_match':all(e['control_matches'] for e in entries),'semantic_stage_complete':False})
        if raw.get('ok') is not True:break
    return {'reviewed':len(entries),'matched':sum(e['control_matches'] for e in entries),'root_gate_pending':True}

def strict_regression_gate(entries,known_bad):
    """Expected labels remain local, never included in model prompt."""
    byid={e['id']:e for e in entries};missing=[];false_accept=[];stale=[]
    for control in known_bad:
        entry=byid.get(control['id'])
        if entry is None:missing.append(control['id']);continue
        if entry.get('packet_sha256')!=control.get('packet_sha256'):stale.append(control['id']);continue
        if entry.get('decision',{}).get('positive_pass') is not False:false_accept.append(control['id'])
    return {'wave_locked':bool(missing or false_accept or stale),'missing_regression_ids':missing,'false_accept_ids':false_accept,'stale_control_ids':stale,'known_bad_count':len(known_bad)}

def strict_full_preflight(packet_root,bindings_path,budget_root,batch_size=6,scope_screen_path=None):
    if type(batch_size) is not int or not 1<=batch_size<=6:raise ValueError('batch_size')
    packet_root=Path(packet_root);bindings_path=Path(bindings_path);budget_root=Path(budget_root)
    # Reuse immutable packet/raw/source reconstruction; do not reuse model acceptance.
    remaining_preflight(packet_root,bindings_path,budget_root,6)
    bindings={b['id']:b for b in rows(bindings_path)}
    originals=[p for p in rows(packet_root/'packets.jsonl') if bindings[p['id']]['disposition'] in ('source_equal','rebound') and not p['deterministic_errors']]
    screen={}
    if scope_screen_path is not None:
        flagged=json.loads(Path(scope_screen_path).read_text(encoding='utf-8'))['flagged']
        for flag in flagged:
            if flag['id'] in {p['id'] for p in originals}:screen[flag['id']]=flag.get('missing_named_authorities') or []
    projections=[slim_strict_packet(p,screen.get(p['id'])) for p in originals]
    batches=[projections[i:i+batch_size] for i in range(0,len(projections),batch_size)]
    prior=[json.loads(p.read_text(encoding='utf-8')) for p in budget_root.rglob('*.request.json')]
    reserve=sum(len((STRICT_PROMPT+json.dumps(b,ensure_ascii=False)).encode())+8024 for b in batches)
    report={'original_eligible':len(originals),'batch_size':batch_size,'planned_requests':len(batches),'prior_requests':len(prior),'total_requests':len(prior)+len(batches),
            'prior_reservation':sum(p['reservation'] for p in prior),'planned_reservation':reserve,'total_reservation':sum(p['reservation'] for p in prior)+reserve,
            'request_limit':100,'reservation_limit':4000000,'feasible':len(prior)+len(batches)<=100 and sum(p['reservation'] for p in prior)+reserve<=4000000,
            'original_packet_manifest_sha256':sha(packet_root/'manifest.json'),'bindings_sha256':sha(bindings_path)}
    if scope_screen_path is not None:report['scope_screen_sha256']=sha(Path(scope_screen_path))
    return report,batches,{p['id']:p for p in originals}

def run_strict_full(packet_root,bindings_path,budget_root,output,root_gate_path,known_bad_path,policy,scope_screen_path=None):
    packet_root=Path(packet_root);budget_root=Path(budget_root);output=Path(output);root_gate_path=Path(root_gate_path);known_bad_path=Path(known_bad_path)
    if output.exists():raise ValueError('new_strict_revision_required')
    gate=json.loads(root_gate_path.read_text(encoding='utf-8'))
    if gate.get('wave_locked') is not False:raise ValueError('STOP_ROOT_CONTROL_GATE')
    for proof in gate.get('proofs',[]):
        if sha(Path(proof['path']))!=proof['sha256']:raise ValueError('control_gate_proof_drift')
    if not gate.get('proofs'):raise ValueError('control_gate_proofs_missing')
    known=json.loads(known_bad_path.read_text(encoding='utf-8'));known=known.get('reviews') if isinstance(known,dict) else known
    if not isinstance(known,list) or len(known)!=10:raise ValueError('known_bad_registry')
    report,batches,originals=strict_full_preflight(packet_root,bindings_path,budget_root,scope_screen_path=scope_screen_path)
    if any(c['id'] not in originals or c['packet_sha256']!=originals[c['id']]['packet_sha256'] for c in known):raise ValueError('known_bad_packet_drift')
    output.mkdir(parents=True);report.update({'root_gate_sha256':sha(root_gate_path),'known_bad_registry_sha256':sha(known_bad_path),'prompt_sha256':hashlib.sha256(STRICT_PROMPT.encode()).hexdigest()})
    write(output/'preflight.json',report);write(output/'packets.json',[p for batch in batches for p in batch]);(output/'prompt.txt').write_text(STRICT_PROMPT,encoding='utf-8')
    if not report['feasible']:write(output/'stop.json',{'status':'STOP_BUDGET','preflight':report});return report
    client=BoundedClient(output/'raw','ag/gemini-3-flash',budget_root=budget_root,policy=policy)
    entries=[]
    for batch in batches:
        prompt=STRICT_PROMPT+json.dumps(batch,ensure_ascii=False);raw,name=client.request(prompt)
        response=raw.get('response',{});reviews=response.get('reviews',[]) if isinstance(response,dict) else []
        for packet in batch:
            found=[r for r in reviews if isinstance(r,dict) and r.get('id')==packet['id']] if isinstance(reviews,list) else []
            verdict=found[0] if len(found)==1 else {};decision=strict_adjudicate({**packet,'negatives':[]},verdict)
            entries.append({'id':packet['id'],'packet_sha256':packet['packet_sha256'],'fact_revision_sha256':originals[packet['id']]['fact_revision_sha256'],
                            'verdict':verdict,'decision':decision,'raw':'raw/'+name+'.json','raw_sha256':sha(output/'raw'/(name+'.json')),
                            'prompt_sha256':hashlib.sha256(prompt.encode()).hexdigest(),'batch_ids':[p['id'] for p in batch],'reviewer':'9router/ag/gemini-3-flash'})
        regression=strict_regression_gate(entries,known)
        write(output/'results.json',{'reviews':entries,'regression_gate':regression,'wave_locked':True,'independent_audit_pending':True,'semantic_stage_complete':False,'train_admitted':False})
        # Known false acceptance is an immediate safety failure; incomplete controls alone are normal mid-wave.
        if regression['false_accept_ids'] or regression['stale_control_ids']:
            write(output/'stop.json',{'status':'STOP_KNOWN_BAD_FALSE_ACCEPT','regression_gate':regression});break
        if raw.get('ok') is not True:write(output/'stop.json',{'status':'STOP_PROVIDER','raw':'raw/'+name+'.json'});break
    return {'reviewed':len(entries),'planned':report['original_eligible'],'positive':sum(e['decision']['positive_pass'] for e in entries),'schema_valid':sum(e['decision']['schema_valid'] for e in entries),'regression_gate':strict_regression_gate(entries,known),'root_gate_pending':True}

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--registry',type=Path,required=True);parser.add_argument('--bindings',type=Path,required=True);parser.add_argument('--tokenizer',type=Path,required=True);parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    if args.output.exists():raise ValueError('new_output_revision_required')
    from tokenizers import Tokenizer
    tokenizer=Tokenizer.from_file(str(args.tokenizer));bindings={r['id']:r for r in rows(args.bindings)}
    packets=[];pending=[]
    for row in rows(args.registry):
        if row['id'] not in bindings:pending.append({'id':row['id'],'errors':['missing_source_binding']});continue
        packet,errors=prepare_packet(row,bindings[row['id']],tokenizer,sha(args.tokenizer))
        if packet:packets.append(packet)
        if errors:pending.append({'id':row['id'],'errors':errors})
    args.output.mkdir(parents=True)
    for name,data in [('packets.jsonl',packets),('pending.jsonl',pending),('pilot.jsonl',stratified_pilot(packets))]:
        (args.output/name).write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in data),encoding='utf-8')
    write(args.output/'manifest.json',{'protocol':PROTOCOL,'inputs':{str(p):sha(p) for p in (args.registry,args.bindings,args.tokenizer)},'packets':len(packets),'pending':len(pending),'semantic_review_complete':False,'train_admitted':False,'outputs':{p.name:sha(p) for p in args.output.glob('*.jsonl')}})
    print(json.dumps({'packets':len(packets),'pending':len(pending)}))

if __name__=='__main__':main()
