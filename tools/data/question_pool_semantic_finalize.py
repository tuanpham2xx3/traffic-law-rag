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
    p=argparse.ArgumentParser();p.add_argument('--output',required=True,type=Path);a=p.parse_args()
    print(json.dumps(export(Path.cwd(),a.output.resolve()),ensure_ascii=False,indent=2))
if __name__=='__main__':main()
