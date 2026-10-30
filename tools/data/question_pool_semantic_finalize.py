"""Offline raw-bound semantic revalidation; never emits semantic stage PASS."""
from __future__ import annotations
import argparse,hashlib,json
from pathlib import Path
from tools.data.question_pool_campaign import digest,rows,sha
from tools.data.question_pool_source_rebind import verify_manifest
from tools.data.question_pool_semantic_review import STRICT_PROMPT,STRICT_PROTOCOL,slim_strict_packet,strict_adjudicate,strict_regression_gate,verify_packet_integrity


def revalidate_entry(original,projection,batch,entry,raw,request,prompt_text):
    identifier=original['id']
    if (not verify_packet_integrity(original) or entry.get('id')!=identifier or projection.get('id')!=identifier
        or entry.get('packet_sha256')!=original['packet_sha256'] or projection.get('packet_sha256')!=original['packet_sha256']
        or entry.get('fact_revision_sha256')!=original.get('fact_revision_sha256')
        or projection!=slim_strict_packet(original,projection.get('required_subjects'))):
        raise ValueError('packet_fact_revision:'+identifier)
    ids=[p['id'] for p in batch]
    if entry.get('batch_ids')!=ids or len(ids)!=len(set(ids)) or ids.count(identifier)!=1:raise ValueError('batch_ids:'+identifier)
    prompt=prompt_text+json.dumps(batch,ensure_ascii=False);prompt_hash=hashlib.sha256(prompt.encode()).hexdigest()
    if request.get('prompt')!=prompt or request.get('prompt_sha256')!=prompt_hash or entry.get('prompt_sha256')!=prompt_hash:
        raise ValueError('prompt_reconstruction:'+identifier)
    model=request.get('model')
    if raw.get('ok') is not True or not model or raw.get('model')!=model or entry.get('reviewer')!='9router/'+model:
        raise ValueError('provider_provenance:'+identifier)
    response=raw.get('response');reviews=response.get('reviews') if isinstance(response,dict) else None
    if not isinstance(reviews,list) or any(not isinstance(r,dict) for r in reviews):raise ValueError('raw_verdict_schema:'+identifier)
    review_ids=[r.get('id') for r in reviews]
    if len(review_ids)!=len(ids) or len(set(review_ids))!=len(review_ids) or set(review_ids)!=set(ids):raise ValueError('raw_batch_verdict_ids:'+identifier)
    matches=[r for r in reviews if r.get('id')==identifier]
    if len(matches)!=1 or matches[0]!=entry.get('verdict'):raise ValueError('raw_verdict:'+identifier)
    decision=strict_adjudicate({**projection,'negatives':[]},matches[0])
    return {**entry,'prior_decision':entry.get('decision'),'decision':decision,
      'revalidation_method':'current_strict_validator_against_unchanged_raw_prompt_packet',
      'revalidator':'Codex deterministic offline verification','request_model':model,
      'batch_projection_sha256':digest(batch),'independent_review_pending':True,'semantic_stage_complete':False,'train_admitted':False}


def require_complete(projections,entries,expected=235):
    if len(projections)!=expected or len({p['id'] for p in projections})!=expected:raise ValueError('projection_set_not_complete')
    if len(entries)!=expected or len({e['id'] for e in entries})!=expected:raise ValueError('STOP_RESULTS_INCOMPLETE:'+str(len(entries)))
    if {p['id'] for p in projections}!={e['id'] for e in entries}:raise ValueError('results_projection_ids_mismatch')


def select_current_attempt(attempts):
    """Later schema-valid review supersedes older review; invalid never approves."""
    valid=[a for a in attempts if a['decision']['schema_valid'] is True]
    return (valid or attempts)[-1]


def independent_receipt(original,review,*,reviewer,proof_path,proof_sha256):
    if not verify_packet_integrity(original) or review.get('id')!=original['id']:raise ValueError('independent_packet_id')
    for key in ('packet_sha256','fact_revision_sha256'):
        if review.get(key) is not None and review[key]!=original[key]:raise ValueError('independent_stale_'+key)
    if type(review.get('positive_pass')) is not bool or not reviewer or not isinstance(review.get('reason'),str) or not review['reason'].strip():
        raise ValueError('independent_review_provenance')
    return {**review,'packet_sha256':original['packet_sha256'],'fact_revision_sha256':original['fact_revision_sha256'],
      'reviewer':reviewer,'hash_binding_method':'exact_current_packet_id_and_content_hash_verified_locally',
      'proof':{'path':str(proof_path),'sha256':proof_sha256},'train_admitted':False}


def merge_recovery_editions(root,output):
    """Verify all attempts, retain historical failures, and emit a new ledger."""
    if output.exists():raise FileExistsError(output)
    base=root/'reports/question-pool-semantic-review-v1'
    full=base/'strict-v2-full-review';recovered=base/'strict-v2-full-review-recovery-v1'
    recoveries=[base/'exact-quote-recovery-v1',base/'exact-quote-recovery-v2']
    packet_root=base/'packets-v2';source=root/'reports/question-pool-source-rebind-v4'
    known_path=base/'strict-v2-control-pilot/known-bad-regressions.json'
    screen_path=root/'reports/question-pool-scope-screen-v1/screen.json'
    load=lambda p:json.loads(p.read_text(encoding='utf-8'))
    for folder in [packet_root,source]:
        if issues:=verify_manifest(root,folder):raise ValueError('input_manifest_failed:'+str(issues))
    originals={p['id']:p for p in rows(packet_root/'packets.jsonl')}
    projections=load(full/'packets.json');original_entries=load(recovered/'results.json')['reviews']
    require_complete(projections,original_entries)
    byid={p['id']:p for p in projections};bindings={b['id']:b for b in rows(source/'source-rebind.jsonl')}
    eligible={p['id'] for p in originals.values() if bindings[p['id']]['disposition'] in ('source_equal','rebound') and not p['deterministic_errors']}
    if eligible!=set(byid):raise ValueError('eligible_packet_set_changed')
    screen={r['id']:r for r in load(screen_path)['flagged']}
    for p in projections:
        original=originals[p['id']]
        if p!=slim_strict_packet(original,screen.get(p['id'],{}).get('missing_named_authorities') or []):raise ValueError('projection_changed:'+p['id'])
        if original['source_binding_sha256']!=digest(bindings[p['id']]):raise ValueError('source_binding_changed:'+p['id'])
    known=load(known_path)
    if sha(root/known['source'])!=known['source_sha256']:raise ValueError('root_control_source_changed')
    known=known['reviews']
    if len(known)!=10:raise ValueError('known_bad_count')
    inputs={}
    def pin(path):
        inputs[str(path)]=sha(path)
    for path in [full/'packets.json',full/'results.json',full/'preflight.json',recovered/'results.json',recovered/'recovery-inputs.json',
                 packet_root/'manifest.json',packet_root/'packets.jsonl',source/'manifest.json',source/'source-rebind.jsonl',
                 screen_path,known_path,root/'tools/data/question_pool_semantic_review.py',root/'tools/data/question_pool_semantic_finalize.py']:
        pin(path)
    attempts={identifier:[] for identifier in byid};failures=[];attempt_counts=[]
    editions=[('strict-v2-full-review-recovery-v1',recovered,original_entries)]+[(f.name,f,load(f/'results.json')['reviews']) for f in recoveries]
    for edition,folder,entries in editions:
        pin(folder/'results.json')
        if (folder/'inputs.json').exists():pin(folder/'inputs.json')
        prompt_path=folder/'prompt.txt'
        if not prompt_path.exists():prompt_path=full/'prompt.txt'
        prompt_text=prompt_path.read_text(encoding='utf-8');pin(prompt_path)
        if not prompt_text.startswith(STRICT_PROMPT):raise ValueError('unrecognized_prompt_edition:'+edition)
        seen=set();count_valid=0
        for entry in entries:
            identifier=entry['id']
            if identifier in seen or identifier not in byid:raise ValueError('duplicate_or_unknown_recovery_id:'+identifier)
            seen.add(identifier);raw_path=Path(entry['raw'])
            if not raw_path.is_absolute():raw_path=folder/raw_path
            raw_path=raw_path.resolve()
            if not raw_path.is_relative_to(base.resolve()) or sha(raw_path)!=entry['raw_sha256']:raise ValueError('raw_hash_or_path_changed:'+identifier)
            request_path=raw_path.with_name(raw_path.name.replace('.json','.request.json'));pin(raw_path);pin(request_path)
            raw=load(raw_path);request=load(request_path)
            if not request.get('prompt','').startswith(prompt_text):raise ValueError('request_prompt_prefix:'+identifier)
            try:batch=json.loads(request['prompt'][len(prompt_text):])
            except (ValueError,TypeError):raise ValueError('request_batch_parse:'+identifier)
            if not isinstance(batch,list) or any(not isinstance(p,dict) or p.get('id') not in byid or p!=byid[p['id']] for p in batch):
                raise ValueError('recovery_batch_projection_changed:'+identifier)
            # Original recovery entries retain fact hash; quote-only recovery
            # omits it. The latter is explicitly derived from the exact full
            # packet whose hash and projected facts were just verified.
            supplied_fact_hash=entry.get('fact_revision_sha256')
            normalized={**entry,'fact_revision_sha256':supplied_fact_hash or originals[identifier]['fact_revision_sha256']}
            if raw.get('ok') is not True:
                prompt=prompt_text+json.dumps(batch,ensure_ascii=False)
                if request.get('prompt')!=prompt or request.get('prompt_sha256')!=hashlib.sha256(prompt.encode()).hexdigest() or entry.get('prompt_sha256')!=request.get('prompt_sha256'):
                    raise ValueError('failed_request_prompt_changed:'+identifier)
                failures.append({'id':identifier,'edition':edition,'raw_path':str(raw_path),'raw_sha256':sha(raw_path),'request_path':str(request_path),
                  'error':raw.get('error'),'kind':'failed_provider_response_not_semantic_verdict'})
                continue
            item=revalidate_entry(originals[identifier],byid[identifier],batch,normalized,raw,request,prompt_text)
            item['fact_hash_provenance']='stored_review_entry' if supplied_fact_hash else 'derived_from_exact_hash_verified_full_packet'
            item['edition']=edition;item['request_path']=str(request_path);item['request_sha256']=sha(request_path)
            item['raw']=str(raw_path);item['attempt_sha256']=digest(item);attempts[identifier].append(item)
            count_valid+=item['decision']['schema_valid'] is True
        attempt_counts.append({'edition':edition,'entries':len(entries),'schema_valid':count_valid})
    # Failed provider entries in the superseded original file are not semantic
    # attempts and were omitted by recovery; preserve their true provenance.
    for entry in load(full/'results.json')['reviews']:
        path=Path(entry['raw']);path=path if path.is_absolute() else full/path
        raw=load(path)
        if raw.get('ok') is not True:
            if sha(path)!=entry['raw_sha256']:raise ValueError('historical_failed_raw_changed')
            request_path=path.with_name(path.name.replace('.json','.request.json'));pin(path);pin(request_path)
            failures.append({'id':entry['id'],'edition':'superseded_original_failed_response','raw_path':str(path),
              'raw_sha256':sha(path),'request_path':str(request_path),'error':raw.get('error'),
              'kind':'failed_provider_response_not_semantic_verdict'})
    missing=[identifier for identifier,values in attempts.items() if not values]
    if missing:raise ValueError('STOP_MISSING_RAW_BOUND_VERDICT:'+','.join(missing))
    current=[]
    for p in projections:
        identifier=p['id'];selected=select_current_attempt(attempts[identifier])
        current.append({**selected,'attempt_history':[{'edition':a['edition'],'attempt_sha256':a['attempt_sha256'],'decision':a['decision'],'raw':a['raw'],'raw_sha256':a['raw_sha256']} for a in attempts[identifier]]})
    regression=strict_regression_gate(current,known)
    if regression['wave_locked']:raise ValueError('STOP_KNOWN_BAD_CONTROL_GATE:'+str(regression))
    for item in current:
        if item['decision']['schema_valid'] is not True:item['disposition']='quarantined_invalid_review_schema'
        elif item['decision']['positive_pass'] is True:item['disposition']='silver_positive_pending_independent_review'
        else:item['disposition']='rejected_current_original_revision'
    repairs_path=root/'reports/question-pool-semantic-repair-drafts-v1/repair-drafts.jsonl'
    repair_review_path=repairs_path.parent/'root-independent-review.json'
    repair_ledger=[]
    if repair_review_path.exists():
        pin(repairs_path);pin(repair_review_path);drafts={d['id']:d for d in rows(repairs_path)}
        review_payload=load(repair_review_path);reviews=review_payload.get('reviews',[]) if isinstance(review_payload,dict) else review_payload
        for review in reviews:
            identifier=review['id'];draft=drafts.get(identifier)
            if not draft or any(review.get(k)!=draft.get(k) for k in ('draft_sha256','fact_revision_sha256','source_assembly_revision_sha256')):
                raise ValueError('repair_review_stale:'+identifier)
            repair_ledger.append({'id':identifier,'draft_sha256':draft.get('draft_sha256') if draft else None,
              'parent_packet_sha256':draft.get('parent_packet_sha256') if draft else None,'review':review,
              'review_artifact_sha256':sha(repair_review_path),'lineage':'separate_repair_revision_not_original_census_verdict','train_admitted':False})
    independent=[]
    review_paths=[root/'reports/question-pool-scope-screen-v1/root-independent-rejections.json',
                  root/'reports/question-pool-independent-positive-audit-v1/reviews.json',
                  root/'reports/question-pool-scope-screen-v1/root-two-schema-reviews.json']
    for path in review_paths:
        if not path.exists():continue
        pin(path);payload=load(path);seen=set()
        for review in payload['reviews']:
            identifier=review['id']
            if identifier in seen or identifier not in originals:raise ValueError('independent_duplicate_or_unknown_id')
            seen.add(identifier)
            independent.append(independent_receipt(originals[identifier],review,reviewer=review.get('reviewer') or payload.get('reviewer'),proof_path=path,proof_sha256=sha(path)))
    independent_by_id={}
    for review in independent:
        prior=independent_by_id.get(review['id'])
        if prior and prior['positive_pass']!=review['positive_pass']:raise ValueError('independent_conflicting_current_reviews:'+review['id'])
        independent_by_id[review['id']]=review
    for item in current:
        review=independent_by_id.get(item['id'])
        if review:
            item['independent_review']=review
            item['current_semantic_positive']=review['positive_pass']
            item['current_semantic_reviewer']=review['reviewer']
            item['disposition']='independently_reviewed_silver_positive' if review['positive_pass'] else 'independently_rejected_original_revision'
        else:
            item['current_semantic_positive']=None
            item['current_semantic_reviewer']=None
    if any(sha(Path(path))!=value for path,value in inputs.items()):raise ValueError('input_changed_during_merge')
    from collections import Counter
    summary={'protocol':STRICT_PROTOCOL,'reviewed_original_ids':len(current),'attempt_counts':attempt_counts,
      'schema_valid':sum(e['decision']['schema_valid'] for e in current),'positive_pass':sum(e['decision']['positive_pass'] for e in current),
      'disposition_counts':dict(Counter(e['disposition'] for e in current)),'regression_gate':regression,
      'historical_failed_responses':len(failures),'separate_repair_revisions':len(repair_ledger),
      'independent_reviewed_original_ids':len([e for e in current if 'independent_review' in e]),
      'independently_positive':sum(e.get('current_semantic_positive') is True for e in current),
      'independently_negative':sum(e.get('current_semantic_positive') is False for e in current),
      'independent_review_pending_ids':[e['id'] for e in current if 'independent_review' not in e],
      'pending_schema_review_ids':[e['id'] for e in current if not e['decision']['schema_valid'] and 'independent_review' not in e],
      'current_negative_ids':[e['id'] for e in current if e['decision']['schema_valid'] and not e['decision']['positive_pass']],
      'known_bad_controls_schema_invalid_ids':[e['id'] for e in current if e['id'] in {k['id'] for k in known} and not e['decision']['schema_valid']],
      'root_control_reviews':[{'id':k['id'],'packet_sha256':k['packet_sha256'],'positive_pass':k['positive_pass'],'reviewer':k['reviewer'],'reason':k['reason']} for k in known],
      'independent_accepted_review_pending':True,'wave_locked':True,'semantic_stage_complete':False,'train_admitted':False,'api_calls':0,
      'selection_rule':'Latest schema-valid raw-bound attempt; invalid/failed attempts remain in history and cannot approve. If no valid attempt exists, retain last invalid review as quarantine.'}
    output.mkdir(parents=True)
    for name,value in [('current-verdicts.json',{'reviews':current,**summary}),('audit.json',summary),('failed-attempts.json',failures),('separate-repair-revisions.json',repair_ledger),('independent-receipts.json',independent)]:
        (output/name).write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    (output/'manifest.json').write_text(json.dumps({'inputs':inputs,'outputs':{p.name:sha(p) for p in output.iterdir() if p.is_file()},'create_only':True},ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    return summary


def export(root,output):
    if output.exists():raise FileExistsError(output)
    full=root/'reports/question-pool-semantic-review-v1/strict-v2-full-review'
    packet_root=root/'reports/question-pool-semantic-review-v1/packets-v2'
    source=root/'reports/question-pool-source-rebind-v4'
    control=root/'reports/question-pool-semantic-review-v1/strict-v2-control-pilot'
    known_path=control/'known-bad-regressions.json';gate_path=control/'full-execution-gate.json'
    screen_path=root/'reports/question-pool-scope-screen-v1/screen.json'
    load=lambda p:json.loads(p.read_text(encoding='utf-8'))
    originals={p['id']:p for p in rows(packet_root/'packets.jsonl')}
    recovery=root/'reports/question-pool-semantic-review-v1/strict-v2-full-review-recovery-v1'
    result_path=recovery/'results.json' if (recovery/'results.json').exists() else full/'results.json'
    projections=load(full/'packets.json');entries=load(result_path)['reviews'];require_complete(projections,entries)
    for folder in [packet_root,source]:
        if issues:=verify_manifest(root,folder):raise ValueError('input_manifest_failed:'+str(issues))
    preflight=load(full/'preflight.json');prompt_text=(full/'prompt.txt').read_text(encoding='utf-8')
    expected_hashes={'original_packet_manifest_sha256':sha(packet_root/'manifest.json'),'bindings_sha256':sha(source/'source-rebind.jsonl'),
      'scope_screen_sha256':sha(screen_path),'root_gate_sha256':sha(gate_path),'known_bad_registry_sha256':sha(known_path),
      'prompt_sha256':hashlib.sha256(prompt_text.encode()).hexdigest()}
    if any(preflight.get(k)!=v for k,v in expected_hashes.items()) or prompt_text!=STRICT_PROMPT:raise ValueError('preflight_input_changed')
    gate=load(gate_path)
    if gate.get('wave_locked') is not False or not gate.get('proofs'):raise ValueError('root_execution_gate_missing')
    for proof in gate['proofs']:
        if sha(root/proof['path'])!=proof['sha256']:raise ValueError('root_gate_proof_changed')
    screen={r['id']:r for r in load(screen_path)['flagged']};bindings={b['id']:b for b in rows(source/'source-rebind.jsonl')}
    expected=[p for p in originals.values() if bindings[p['id']]['disposition'] in ('source_equal','rebound') and not p['deterministic_errors']]
    if {p['id'] for p in expected}!={p['id'] for p in projections}:raise ValueError('eligible_projection_set_changed')
    byid={p['id']:p for p in projections}
    for p in projections:
        original=originals[p['id']];required=screen.get(p['id'],{}).get('missing_named_authorities') or []
        if p!=slim_strict_packet(original,required):raise ValueError('scope_projection_changed:'+p['id'])
        if original['source_binding_sha256']!=digest(bindings[p['id']]):raise ValueError('source_binding_changed:'+p['id'])
    known=load(known_path)
    if sha(root/known['source'])!=known['source_sha256']:raise ValueError('known_bad_root_source_changed')
    known=known['reviews']
    if len(known)!=10:raise ValueError('known_bad_count')
    paths=[full/'packets.json',full/'results.json',result_path,full/'preflight.json',full/'prompt.txt',packet_root/'manifest.json',packet_root/'packets.jsonl',source/'manifest.json',source/'source-rebind.jsonl',known_path,gate_path,screen_path,root/'tools/data/question_pool_semantic_review.py',root/'tools/data/question_pool_semantic_finalize.py']
    if result_path.parent==recovery:paths.append(recovery/'recovery-inputs.json')
    paths.extend(root/p['path'] for p in gate['proofs'])
    inputs={str(p):sha(p) for p in paths};verified=[];raw_cache={}
    for entry in entries:
        raw_path=(full/entry['raw']).resolve()
        if not any(raw_path.is_relative_to(folder.resolve()) for folder in (full,recovery)) or sha(raw_path)!=entry['raw_sha256']:raise ValueError('raw_hash_or_path_changed:'+entry['id'])
        request_path=raw_path.with_name(raw_path.name.replace('.json','.request.json'))
        inputs[str(raw_path)]=sha(raw_path);inputs[str(request_path)]=sha(request_path)
        if raw_path not in raw_cache:raw_cache[raw_path]=(load(raw_path),load(request_path))
        raw,request=raw_cache[raw_path]
        if any(identifier not in byid for identifier in entry.get('batch_ids',[])):raise ValueError('unknown_batch_id')
        batch=[byid[i] for i in entry['batch_ids']]
        item=revalidate_entry(originals[entry['id']],byid[entry['id']],batch,entry,raw,request,prompt_text)
        item['request_path']=str(request_path);item['request_sha256']=sha(request_path);verified.append(item)
    regression=strict_regression_gate(verified,known)
    if regression['wave_locked']:raise ValueError('STOP_KNOWN_BAD_CONTROL_GATE:'+str(regression))
    if any(sha(Path(p))!=h for p,h in inputs.items()):raise ValueError('inputs_changed_during_revalidation')
    result={'protocol':STRICT_PROTOCOL,'reviews':verified,'reviewed':len(verified),'schema_valid':sum(e['decision']['schema_valid'] for e in verified),
      'positive_pass':sum(e['decision']['positive_pass'] for e in verified),
      'negative_or_invalid':sum(not e['decision']['positive_pass'] for e in verified),
      'decision_changed':sum(e['decision']!=e['prior_decision'] for e in verified),
      'regression_gate':regression,'independent_accepted_review_pending':True,'wave_locked':True,'semantic_stage_complete':False,
      'train_admitted':False,'api_calls':0,'raw_responses_modified':False,
      'validator_note':'Subject labels may paraphrase. Every evidence quote must be an exact visible substring; each required named authority must occur inside a supplied quote. No semantic acceptance is inferred from schema validity.'}
    output.mkdir(parents=True)
    (output/'revalidated-results.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    audit={k:v for k,v in result.items() if k!='reviews'}
    (output/'audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    (output/'manifest.json').write_text(json.dumps({'inputs':inputs,'outputs':{p.name:sha(p) for p in output.iterdir() if p.is_file()},'create_only':True},ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    return audit


def main():
    p=argparse.ArgumentParser();p.add_argument('--output',required=True,type=Path);p.add_argument('--merge-recoveries',action='store_true');a=p.parse_args()
    operation=merge_recovery_editions if a.merge_recoveries else export
    print(json.dumps(operation(Path.cwd(),a.output.resolve()),ensure_ascii=False,indent=2))
if __name__=='__main__':main()
