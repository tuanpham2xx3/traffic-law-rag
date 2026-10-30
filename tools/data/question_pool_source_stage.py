"""Bridge frozen source accounting into campaign stage and exclusion receipts.

Retained TRAIN memberships are not final TRAIN decisions under the new protocol.
Only protected-source reservations and explicit source quarantines are final here.
"""
from __future__ import annotations
import argparse
from collections import Counter
import json
from pathlib import Path
from tools.data.question_pool_campaign import H, campaign_status, digest, rows, sha
from tools.data.question_pool_source_rebind import verify_manifest


def account_sources(registry,bindings,*,protected_families):
    known={r['id']:r for r in registry};by_id={r['id']:r for r in bindings}
    if len(known)!=len(registry):raise ValueError('duplicate_census_id')
    if len(by_id)!=len(bindings):raise ValueError('duplicate_source_id')
    if set(known)!=set(by_id):raise ValueError('source_id_set_mismatch')
    ledger=[]
    for row in registry:
        binding=by_id[row['id']];identifier=row['id'];dest=binding.get('destinations') or []
        if binding.get('row_sha256')!=row['row_sha256']:raise ValueError('stale_source_row:'+identifier)
        if type(row.get('current_admitted_membership_verified')) is not bool:raise ValueError('invalid_membership_boolean:'+identifier)
        disposition=binding.get('disposition');retained=row['current_admitted_membership_verified'];decision=None
        if retained and (disposition not in {'source_equal','rebound'} or len(dest)!=1 or any(d.get('protected') is not False for d in dest)):
            raise ValueError('retained_membership_source_conflict:'+identifier)
        if disposition=='protected':
            if binding.get('source_binding_verified') is not True or len(dest)!=1 or dest[0].get('protected') is not True:
                raise ValueError('protected_binding_invalid:'+identifier)
            if dest[0].get('canonical_family') not in protected_families:raise ValueError('protected_registry_family_missing:'+identifier)
            state=decision='gold_reserved';reason='Unique corrected canonical source family is protected by the verified frozen registry; excluded from TRAIN.'
        elif disposition in {'ambiguous','unmatched'}:
            state=decision='quarantined_source';reason='Source mapping is '+disposition+'; preserve individual source quarantine and all candidate evidence.'
        elif disposition in {'source_equal','rebound'}:
            if len(dest)!=1 or binding.get('source_binding_verified') is not True:raise ValueError('unique_source_binding_invalid:'+identifier)
            if dest[0].get('protected') is not False:raise ValueError('unprotected_binding_invalid:'+identifier)
            state='retained_current_train_not_recertified' if retained else 'pending_semantic'
            reason='Existing authoritative admitted membership retained; new semantic/label protocol unrun.' if retained else 'Unique unprotected canonical source bound; semantic, labels and split gates remain pending.'
        else:raise ValueError('unknown_source_disposition:'+identifier)
        ledger.append({'id':identifier,'row_sha256':row['row_sha256'],'source_record_sha256':digest(binding),
          'source_disposition':disposition,'accounting_disposition':state,'final_decision':decision,
          'canonical_families':[d.get('canonical_family') for d in dest],
          'canonical_chunk_ids':[d.get('chunk_id') for d in dest],
          'source_groups':[d.get('source_group') for d in dest],
          'retained_current_train_membership':retained,'semantic_protocol_recertified':False,'labels_recertified':False,
          'reviewer':'Codex deterministic source-stage verifier','reason':reason})
    return ledger


def export(root,output):
    if output.exists():raise FileExistsError(output)
    census=root/'reports/question-pool-reconciliation-v2';source=root/'reports/question-pool-source-rebind-v4'
    protected=root/'reports/reranker-balanced-v1/P1-split-v3';admission=root/H/'source-relative-wave24-train-admission-v2'
    folders=[census,source,protected,admission]
    verified=[{'folder':str(f),'manifest_sha256':sha(f/'manifest.json'),'issues':verify_manifest(root,f)} for f in folders]
    if any(r['issues'] for r in verified):raise ValueError('input_manifest_failed:'+str(verified))
    registry=rows(census/'registry.jsonl');bindings=rows(source/'source-rebind.jsonl')
    split_rows=json.loads((protected/'split-decisions.json').read_text(encoding='utf-8'))
    protected_families={r.get('canonical_family') for r in split_rows if r.get('split') in {'gold_blocked','heldout','validation','test'}}
    ledger=account_sources(registry,bindings,protected_families=protected_families)
    counts=dict(Counter(r['accounting_disposition'] for r in ledger))
    expected={'retained_current_train_not_recertified':132,'gold_reserved':404,'quarantined_source':22,'pending_semantic':103}
    if counts!=expected:raise ValueError('frozen_source_accounting_drift:'+str(counts))
    admitted={r['id']:r for r in rows(admission/'train.jsonl')}
    for r in registry:
        if r['current_admitted_membership_verified'] and (r['id'] not in admitted or digest(admitted[r['id']])!=r['selected_revision']['raw_row_sha256']):
            raise ValueError('retained_admission_row_mismatch:'+r['id'])
    inputs={str(f/'manifest.json'):sha(f/'manifest.json') for f in folders}
    for p in [census/'registry.jsonl',source/'source-rebind.jsonl',protected/'split-decisions.json',admission/'train.jsonl']:
        inputs[str(p)]=sha(p)
    output.mkdir(parents=True);proof_dir=output/'proofs';proof_dir.mkdir()
    def save(path,value):path.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    def save_rows(path,values):path.write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in values),encoding='utf-8')
    receipts=[];common={str(source/'manifest.json'):sha(source/'manifest.json'),str(protected/'manifest.json'):sha(protected/'manifest.json')}
    for record in ledger:
        if not record['final_decision']:continue
        evidence={'id':record['id'],'row_sha256':record['row_sha256'],'decision':record['final_decision'],
          'passed':True,'source_record_sha256':record['source_record_sha256'],'reason':record['reason'],
          'checks':{'source':record['final_decision']=='gold_reserved','protected_split':record['final_decision']=='gold_reserved','source_accounting':True},
          'source_binding_manifest':str((source/'manifest.json').resolve()),
          'protected_registry':str((protected/'split-decisions.json').resolve()),
          'evidence_manifest':common,'semantic_protocol_recertified':False,'labels_recertified':False,
          'reviewer':record['reviewer']}
        path=proof_dir/(digest(record['id'])[:24]+'.json');save(path,evidence)
        receipts.append({'id':record['id'],'row_sha256':record['row_sha256'],'decision':record['final_decision'],
          'reviewer':record['reviewer'],'reason':record['reason'],'proof':{'path':str(path),'sha256':sha(path)}})
    save_rows(output/'source-accounting.jsonl',ledger);save_rows(output/'decisions.jsonl',receipts)
    registry_hash=digest(registry);decision_hash=digest(sorted(receipts,key=lambda r:str(r.get('id'))))
    evidence_manifest=inputs|{str(output/'source-accounting.jsonl'):sha(output/'source-accounting.jsonl'),str(output/'decisions.jsonl'):sha(output/'decisions.jsonl')}
    stage_proof={'stage':'SOURCE_REBIND','passed':True,'registry_sha256':registry_hash,
      'decisions_sha256':decision_hash,'predecessor_sha256':registry_hash,'unresolved_rows':0,
      'accounted_rows':len(ledger),'accounting_counts':counts,'verified_input_manifests':verified,
      'evidence_manifest':evidence_manifest,'reviewer':'Codex deterministic source-stage verifier',
      'semantic_protocol_recertified':False,'train_admitted':0,
      'note':'All 661 source mappings have dispositions. Quarantine and pending semantic work are explicit; unresolved_rows refers only to unaccounted source IDs.'}
    save(output/'source-stage-proof.json',stage_proof)
    stages={'SOURCE_REBIND':{'stage':'SOURCE_REBIND','passed':True,'registry_sha256':registry_hash,
      'decisions_sha256':decision_hash,'predecessor_sha256':registry_hash,
      'proof':{'path':str(output/'source-stage-proof.json'),'sha256':sha(output/'source-stage-proof.json')}}}
    save(output/'stage-receipts.json',stages)
    status=campaign_status({'registry':registry,'summary':{'retained_current_train':132}},receipts,stages,root)
    save(output/'status.json',status)
    save(output/'manifest.json',{'inputs':inputs,'outputs':{str(p.relative_to(output)):sha(p) for p in sorted(output.rglob('*')) if p.is_file()},'create_only':True})
    return status


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--output',required=True,type=Path)
    args=parser.parse_args();print(json.dumps(export(Path.cwd(),args.output.resolve()),ensure_ascii=False,indent=2))

if __name__=='__main__':main()
