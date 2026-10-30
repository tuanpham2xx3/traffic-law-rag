"""Immutable whole-pool census and fail-closed work controller.

Receipts track verified worker outputs; they do not replace the source, label,
token, split or semantic validators that must produce those outputs.
"""
from __future__ import annotations
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

H=Path('reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1')
STAGES=('SOURCE_REBIND','SEMANTIC_REVIEW','LABEL_TOKEN_SPLIT','COVERAGE','GAP_FILL','EVALUATION')
DECISIONS={'train','validation','test','gold_reserved','duplicate','excluded_domain','quarantined_source','quarantined_scope'}


def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def rows(path):return [json.loads(x) for x in path.read_text(encoding='utf-8').splitlines() if x.strip()]


def inventory(collections):
    selected={};history={};counts={};raws={}
    for collection in collections:
        local=set();counts[collection['name']]=len(collection['rows'])
        for n,r in enumerate(collection['rows'],1):
            identifier=r.get('id');case=r.get('case') or {};source=r.get('source') or {};positive=r.get('positive') or {}
            query=r.get('query') or case.get('question') or case.get('query')
            if not isinstance(identifier,str) or not identifier.strip():raise ValueError('missing_id')
            if identifier in local:raise ValueError('duplicate_id_within_collection:'+identifier)
            if not isinstance(query,str) or not query.strip():raise ValueError('missing_query:'+identifier)
            if 'train_admitted' in r and type(r['train_admitted']) is not bool:raise ValueError('invalid_admission_boolean:'+identifier)
            local.add(identifier)
            revision={'collection':collection['name'],'path':collection['path'],'line':n,'raw_row_sha256':digest(r)}
            history.setdefault(identifier,[]).append(revision);raws[digest(r)]=r
            authority=collection.get('admission_authority_verified') is True and r.get('train_admitted') is True
            current={'id':identifier,'query':query,'required_facts':r.get('required_facts',case.get('required_facts')),
              'passage':positive.get('passage') or r.get('passage') or source.get('text'),
              'source_chunk_id':positive.get('positive_chunk_id') or positive.get('chunk_id') or r.get('positive_chunk_id') or source.get('chunk_id'),
              'source_family_claim':r.get('canonical_family') or r.get('source_group') or source.get('family') or source.get('group_id'),
              'source_hash_claim':positive.get('source_revision_sha256') or positive.get('source_sha256') or r.get('source_sha256') or source.get('source_sha256'),
              'topic_claim':r.get('topic') or source.get('topic'),'selected_revision':revision,
              'state':'retained_current_train_not_recertified' if authority else 'pending_source_rebind',
              'current_admitted_membership_verified':authority,'semantic_protocol_recertified':False}
            current['row_sha256']=digest(current)
            selected[identifier]=current
    registry=[{**selected[k],'revisions':history[k]} for k in sorted(selected)]
    retained=sum(r['current_admitted_membership_verified'] for r in registry)
    return {'registry':registry,'history':history,'raw_rows':raws,'summary':{
        'collection_rows':counts,'raw_records':sum(counts.values()),'unique_ids':len(registry),
        'revision_occurrences_removed':sum(counts.values())-len(registry),
        'retained_current_train':retained,'pending_reconciliation':len(registry)-retained,
        'exact_query_unique':len({' '.join(r['query'].casefold().split()) for r in registry}),
        'semantic_coverage_certified':False,'train_ready_recertified':False}}


def validate_receipts(registry,receipts,root):
    known={r['id']:r for r in registry};seen=set();issues=[];verified=[];authority_cache={}
    for receipt in receipts:
        identifier=receipt.get('id')
        if identifier in seen:issues.append('duplicate_decision:'+str(identifier));continue
        seen.add(identifier)
        if identifier not in known:issues.append('unknown_question:'+str(identifier));continue
        own=[]
        if receipt.get('row_sha256')!=known[identifier]['row_sha256']:own.append('stale_row_revision:'+identifier)
        if receipt.get('decision') not in DECISIONS:own.append('invalid_decision:'+identifier)
        if not receipt.get('reviewer') or not receipt.get('reason'):own.append('review_provenance_missing:'+identifier)
        proof=receipt.get('proof') or {};p=Path(proof.get('path') or '__missing__');p=p if p.is_absolute() else root/p
        if not p.is_file() or sha(p)!=proof.get('sha256'):own.append('proof_hash_mismatch:'+identifier)
        elif receipt.get('decision') in {'train','validation','test','gold_reserved'}:
            try:evidence=json.loads(p.read_text(encoding='utf-8'))
            except (ValueError,OSError):evidence={}
            checks=evidence.get('checks') or {}
            required=('source','protected_split') if receipt['decision']=='gold_reserved' else ('source','semantic','labels','pair384','protected_split')
            if (evidence.get('id')!=identifier or evidence.get('row_sha256')!=known[identifier]['row_sha256']
                or evidence.get('decision')!=receipt['decision'] or evidence.get('passed') is not True
                or any(checks.get(k) is not True for k in required)
                or not verify_evidence(evidence.get('evidence_manifest') or {},root)
                or not verify_authoritative_disposition(known[identifier],receipt['decision'],evidence,root,cache=authority_cache)):
                own.append('admission_evidence_contract_failed:'+identifier)
        issues.extend(own)
        if not own:verified.append(receipt)
    return {'verified_decisions':len(verified),'decisions':verified,'issues':sorted(set(issues)),
            'pending_ids':sorted(set(known)-{r['id'] for r in verified})}


def verify_authoritative_disposition(row,decision,evidence,root,*,cache=None):
    """Only configured real admission/registry adapters may certify a split.

    New529 cannot be admitted from handwritten checks; Task4 must register a
    verified new admission edition and a new census revision first.
    """
    from tools.data.amendment_train_promotion import _verify_manifest
    cache={} if cache is None else cache
    if decision=='train':
        folder=root/H/'source-relative-wave24-train-admission-v2'
        if not row.get('current_admitted_membership_verified'):return False
        if evidence.get('admission_manifest')!=str((folder/'manifest.json').resolve()):return False
        try:
            if 'train' not in cache:
                if _verify_manifest(root,folder):return False
                cache['train']={r['id']:r for r in rows(folder/'train.jsonl')}
            actual=cache['train'].get(row['id'])
            return actual is not None and digest(actual)==row['selected_revision']['raw_row_sha256']
        except (OSError,ValueError):return False
    if decision=='gold_reserved':
        folder=root/'reports/reranker-balanced-v1/P1-split-v3'
        if evidence.get('protected_registry')!=str((folder/'split-decisions.json').resolve()):return False
        try:
            if 'protected' not in cache:
                if _verify_manifest(root,folder):return False
                cache['protected']={r.get('canonical_family') for r in json.loads((folder/'split-decisions.json').read_text(encoding='utf-8'))
                                   if r.get('split') in {'gold_blocked','heldout','validation','test'}}
            protected=cache['protected'];family=row.get('source_family_claim')
            binding_folder=root/'reports/question-pool-source-rebind-v4'
            if evidence.get('source_binding_manifest'):
                if evidence['source_binding_manifest']!=str((binding_folder/'manifest.json').resolve()):return False
                if 'bindings' not in cache:
                    if _verify_manifest(root,binding_folder):return False
                    cache['bindings']={r['id']:r for r in rows(binding_folder/'source-rebind.jsonl')}
                binding=cache['bindings'].get(row['id'],{})
                dest=binding.get('destinations') or []
                if binding.get('row_sha256')!=row['row_sha256'] or binding.get('disposition')!='protected' or len(dest)!=1:return False
                family=dest[0].get('canonical_family')
                if dest[0].get('protected') is not True:return False
            return family in protected
        except (OSError,ValueError):return False
    # New validation/test assignments need their independent freeze adapter.
    return False


def stage_valid(stage,receipt,registry_hash,root,*,decision_hash=None,predecessor_hash=None):
    if not isinstance(receipt,dict) or receipt.get('passed') is not True or receipt.get('stage')!=stage:
        return False
    if receipt.get('registry_sha256')!=registry_hash:return False
    if decision_hash is None or predecessor_hash is None:return False
    if receipt.get('decisions_sha256')!=decision_hash or receipt.get('predecessor_sha256')!=predecessor_hash:return False
    proof=receipt.get('proof') or {};p=Path(proof.get('path') or '__missing__');p=p if p.is_absolute() else root/p
    if not p.is_file() or sha(p)!=proof.get('sha256'):return False
    # Require current verifier output with this exact inventory, not a stalePASS.
    try:output=json.loads(p.read_text(encoding='utf-8'))
    except (ValueError,OSError):return False
    return (output.get('passed') is True and output.get('stage')==stage
            and output.get('registry_sha256')==registry_hash
            and output.get('decisions_sha256')==decision_hash
            and output.get('predecessor_sha256')==predecessor_hash
            and type(output.get('unresolved_rows')) is int and output['unresolved_rows']==0
            and isinstance(output.get('evidence_manifest'),dict)
            and verify_evidence(output['evidence_manifest'],root))


def verify_evidence(manifest,root):
    if not manifest:return False
    for name,expected in manifest.items():
        p=Path(name);p=p if p.is_absolute() else root/p
        if not p.is_file() or sha(p)!=expected:return False
    return True


def campaign_status(census,receipts,stage_receipts,root):
    result=validate_receipts(census['registry'],receipts,root);passed=[]
    registry_hash=digest(census['registry'])
    next_stage=None
    decision_hash=digest(sorted(receipts,key=lambda r:str(r.get('id'))));predecessor_hash=registry_hash
    for stage in STAGES:
        receipt=stage_receipts.get(stage)
        if not stage_valid(stage,receipt,registry_hash,root,decision_hash=decision_hash,predecessor_hash=predecessor_hash):next_stage=stage;break
        passed.append(stage)
        predecessor_hash=receipt['proof']['sha256']
    complete=not result['issues'] and not result['pending_ids'] and next_stage is None
    if next_stage is None and not complete:next_stage='FINAL_DISPOSITIONS'
    return {'gate':'PASS_POOL_RECONCILIATION' if complete else 'CONTINUE_'+str(next_stage),
      'complete':complete,'next_stage':next_stage,'passed_stages':passed,
      'unique_questions':len(census['registry']),'retained_current_train':census['summary']['retained_current_train'],
      'verified_final_dispositions':result['verified_decisions'],'pending_dispositions':len(result['pending_ids']),
      'issues':result['issues'],'registry_sha256':registry_hash,'train_ready':False,
      'decisions_sha256':decision_hash,
      'note':'Controller receipts require worker verifier evidence; semantic correctness is not inferred from counts.'}


def initialize(root,output):
    if output.exists():raise FileExistsError(output)
    from tools.data.amendment_train_promotion import _verify_manifest
    admission=root/H/'source-relative-wave24-train-admission-v2'
    if errors:=_verify_manifest(root,admission):raise ValueError(errors)
    inputs=[('synthetic500',root/'reports/synthetic-500-20261025/accepted.jsonl',False),
      ('coverage87',root/'reports/reranker-coverage-20261026/positives-new.jsonl',False),
      ('current_train132',admission/'train.jsonl',True)]
    census=inventory([{'name':name,'path':str(p.relative_to(root)),'rows':rows(p),
                       'admission_authority_verified':authority} for name,p,authority in inputs])
    if census['summary']['unique_ids']!=661 or census['summary']['retained_current_train']!=132:
        raise ValueError('input_count_drift_create_new_campaign_revision')
    output.mkdir(parents=True)
    save=lambda name,data:(output/name).write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    save_rows=lambda name,data:(output/name).write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in data),encoding='utf-8')
    save_rows('registry.jsonl',census['registry']);save_rows('revision-history.jsonl',
      [{'id':k,'revisions':v} for k,v in census['history'].items()])
    save_rows('raw-rows.jsonl',[{'raw_row_sha256':k,'row':v} for k,v in census['raw_rows'].items()])
    jobs=[{'id':r['id'],'row_sha256':r['row_sha256'],'stage':'SOURCE_REBIND',
           'action':'reverify_retained_admission_protocol' if r['current_admitted_membership_verified'] else 'bind_canonical_source_and_protected_registry',
           'priority':2 if r['current_admitted_membership_verified'] else 1,'selected_revision':r['selected_revision']}
          for r in census['registry']]
    save_rows('work-queue.jsonl',jobs);save('inventory-summary.json',census['summary'])
    status=campaign_status(census,[],{},root);save('status.json',status)
    save('stage-receipts.template.json',{stage:{'stage':stage,'passed':False,'registry_sha256':status['registry_sha256'],
      'decisions_sha256':status['decisions_sha256'],'predecessor_sha256':None,
      'proof':{'path':None,'sha256':None}} for stage in STAGES})
    save('decision-receipt.template.json',{'id':None,'row_sha256':None,'decision':None,'reviewer':None,'reason':None,
                                          'proof':{'path':None,'sha256':None}})
    save('manifest.json',{'inputs':{str(p.resolve()):sha(p) for _,p,_ in inputs}|{str((admission/'manifest.json').resolve()):sha(admission/'manifest.json')},
      'outputs':{p.name:sha(p) for p in output.iterdir() if p.is_file()},'create_only':True})
    return status


def main():
    p=argparse.ArgumentParser();sub=p.add_subparsers(dest='command',required=True)
    init=sub.add_parser('init');init.add_argument('--output',type=Path,required=True)
    status=sub.add_parser('status');status.add_argument('--campaign',type=Path,required=True)
    status.add_argument('--decisions',type=Path);status.add_argument('--stages',type=Path)
    a=p.parse_args();root=Path(__file__).resolve().parents[2]
    if a.command=='init':result=initialize(root,a.output.resolve())
    else:
        campaign=a.campaign.resolve();manifest=json.loads((campaign/'manifest.json').read_text(encoding='utf-8'))
        if not verify_evidence(manifest['inputs'],root) or not verify_evidence({str(campaign/k):v for k,v in manifest['outputs'].items()},root):
            raise ValueError('campaign_manifest_drift')
        census={'registry':rows(campaign/'registry.jsonl'),'summary':json.loads((campaign/'inventory-summary.json').read_text(encoding='utf-8'))}
        result=campaign_status(census,rows(a.decisions) if a.decisions else [],json.loads(a.stages.read_text(encoding='utf-8')) if a.stages else {},root)
    print(json.dumps(result,ensure_ascii=False,indent=2))


if __name__=='__main__':main()
