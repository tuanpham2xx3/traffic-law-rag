"""Account independently reviewed ORIGINAL revisions; repairs remain separate.

Semantic stage completion means every source-eligible original has a supported
or quarantine disposition, never that all originals are correct or TRAIN ready.
"""
from __future__ import annotations
import argparse,json
from collections import Counter
from pathlib import Path
from tools.data.question_pool_campaign import rows,sha,digest,campaign_status,verify_evidence
from tools.data.question_pool_source_rebind import verify_manifest

def unique(values,label):
    out={r['id']:r for r in values}
    if len(out)!=len(values):raise ValueError('duplicate_'+label)
    return out

def account_semantics(registry,bindings,packets,reviews):
    byrow=unique(registry,'registry');bybind=unique(bindings,'binding');bypacket=unique(packets,'packet');byaudit=unique(reviews,'review')
    eligible={i for i,b in bybind.items() if b['disposition'] in {'source_equal','rebound'}}
    if set(byaudit)!=eligible:raise ValueError('independent_review_id_set')
    result=[]
    for identifier in sorted(eligible):
        row=byrow[identifier];binding=bybind[identifier];packet=bypacket[identifier];audit=byaudit[identifier]
        dest=binding.get('destinations') or []
        if binding.get('source_binding_verified') is not True or len(dest)!=1 or dest[0].get('protected') is not False:
            raise ValueError('source_eligibility:'+identifier)
        if binding.get('row_sha256')!=row['row_sha256'] or packet.get('row_sha256')!=row['row_sha256'] or packet.get('source_binding_sha256')!=digest(binding):
            raise ValueError('source_packet_revision:'+identifier)
        if (type(audit.get('positive_pass')) is not bool or audit.get('packet_sha256')!=packet.get('packet_sha256')
            or audit.get('fact_revision_sha256')!=packet.get('fact_revision_sha256')
            or not isinstance(audit.get('reviewer'),str) or not audit['reviewer'].startswith('Codex /root')
            or not isinstance(audit.get('reason'),str) or not audit['reason'].strip()):
            raise ValueError('independent_review_contract:'+identifier)
        result.append({'id':identifier,'row_sha256':row['row_sha256'],'packet_sha256':packet['packet_sha256'],
          'fact_revision_sha256':packet['fact_revision_sha256'],'source_binding_sha256':digest(binding),
          'canonical_family':dest[0]['canonical_family'],'semantic_disposition':'supported_pending_labels_split' if audit['positive_pass'] else 'quarantined_scope',
          'positive_pass':audit['positive_pass'],'reviewer':audit['reviewer'],'reason':audit['reason'],
          'original_revision_only':True,'repair_revision_promoted':False,'train_admitted':False})
    return result

def export(root,output):
    if output.exists():raise FileExistsError(output)
    census=root/'reports/question-pool-reconciliation-v2';source=root/'reports/question-pool-source-rebind-v4'
    prior=root/'reports/question-pool-source-stage-v1';packetfolder=root/'reports/question-pool-semantic-review-v1/packets-v2'
    auditpath=root/'reports/question-pool-independent-positive-audit-v1/all235-independent-audit.json'
    duppath=root/'reports/question-pool-duplicate-audit-v1/root-semantic-decision.json'
    load=lambda p:json.loads(p.read_text(encoding='utf-8'))
    for folder in (census,source,prior,packetfolder):
        if issues:=verify_manifest(root,folder):raise ValueError('input_manifest_failed:'+str(issues))
    registry=rows(census/'registry.jsonl');bindings=rows(source/'source-rebind.jsonl');packets=rows(packetfolder/'packets.jsonl')
    from tools.data.question_pool_semantic_review import verify_packet_integrity
    if any(not verify_packet_integrity(p) for p in packets):raise ValueError('packet_integrity')
    audit=load(auditpath);ledger=account_semantics(registry,bindings,packets,audit['reviews'])
    counts=dict(Counter(r['semantic_disposition'] for r in ledger))
    if len(ledger)!=235 or counts!={'supported_pending_labels_split':178,'quarantined_scope':57}:raise ValueError('frozen_independent_count_drift')
    duplicate=load(duppath);byid={r['id']:r for r in registry};bypacket={r['id']:r for r in packets}
    if duplicate.get('reviewer')!='Codex /root' or duplicate.get('decision')!='duplicate' or not duplicate.get('reason'):raise ValueError('duplicate_review_contract')
    keep=duplicate['keep'];remove=duplicate['remove']
    if {keep,remove}!={duplicate['a'],duplicate['b']} or keep==remove:raise ValueError('duplicate_ids')
    # Duplicate relation can involve Gold-reserved originals. Keep Gold authority;
    # never replace its disposition with a duplicate merely to count exclusions.
    eligible_supported={r['id'] for r in ledger if r['positive_pass']}
    duplicate_eligible=all(i in eligible_supported for i in (keep,remove))
    if not duplicate_eligible:
        protected_ids={b['id'] for b in bindings if b['disposition']=='protected'}
        if not all(i in protected_ids for i in (keep,remove)):raise ValueError('duplicate_scope_not_verified')
    if bypacket[keep]['facts']!=bypacket[remove]['facts'] or bypacket[keep]['positive_visible']!=bypacket[remove]['positive_visible']:
        raise ValueError('duplicate_evidence_changed')
    paths=[census/'registry.jsonl',source/'source-rebind.jsonl',prior/'source-stage-proof.json',prior/'decisions.jsonl',packetfolder/'packets.jsonl',auditpath,duppath]
    paths += [f/'manifest.json' for f in (census,source,prior,packetfolder)]
    inputs={str(p):sha(p) for p in paths}
    originalproof=load(prior/'source-stage-proof.json')
    if not verify_evidence(originalproof['evidence_manifest'],root):raise ValueError('prior_source_evidence_drift')
    output.mkdir(parents=True);proofs=output/'proofs';proofs.mkdir()
    save=lambda p,v:p.write_text(json.dumps(v,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    save_rows=lambda p,v:p.write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in v),encoding='utf-8')
    receipts=rows(prior/'decisions.jsonl')
    for row in ledger:
        if row['positive_pass'] and row['id']!=remove:continue
        decision='duplicate' if row['id']==remove else 'quarantined_scope'
        proof={'id':row['id'],'row_sha256':row['row_sha256'],'decision':decision,'reviewer':duplicate['reviewer'] if decision=='duplicate' else row['reviewer'],
          'reason':duplicate['reason'] if decision=='duplicate' else row['reason'],'evidence_manifest':inputs,
          'packet_sha256':row['packet_sha256'],'fact_revision_sha256':row['fact_revision_sha256'],'train_admitted':False}
        path=proofs/(digest(row['id'])[:24]+'.json');save(path,proof)
        receipts.append({'id':row['id'],'row_sha256':row['row_sha256'],'decision':decision,'reviewer':proof['reviewer'],
                         'reason':proof['reason'],'proof':{'path':str(path),'sha256':sha(path)}})
    save(output/'duplicate-relation.json',{**duplicate,'gold_reservation_preserved':not duplicate_eligible,
        'fact_packet_hashes':{i:bypacket[i]['packet_sha256'] for i in (keep,remove)}})
    save_rows(output/'semantic-accounting.jsonl',ledger);save_rows(output/'decisions.jsonl',receipts)
    registryhash=digest(registry);decisionhash=digest(sorted(receipts,key=lambda r:str(r.get('id'))))
    evidence=inputs|{str(output/'semantic-accounting.jsonl'):sha(output/'semantic-accounting.jsonl'),str(output/'decisions.jsonl'):sha(output/'decisions.jsonl')}
    # New chain edition binds the updated decision ledger; old source receipt is immutable.
    sourceproof={**originalproof,'decisions_sha256':decisionhash,'predecessor_sha256':registryhash,
      'evidence_manifest':originalproof['evidence_manifest']|inputs,'prior_source_proof_sha256':sha(prior/'source-stage-proof.json'),
      'rebind_reason':'Same verified source accounting; additional independent semantic dispositions change decision ledger.'}
    save(output/'source-stage-proof.json',sourceproof)
    semanticproof={'stage':'SEMANTIC_REVIEW','passed':True,'registry_sha256':registryhash,'decisions_sha256':decisionhash,
      'predecessor_sha256':sha(output/'source-stage-proof.json'),'unresolved_rows':0,'independently_reviewed_originals':235,
      'accounting_counts':counts,'evidence_manifest':evidence,'repair_revisions_promoted':0,'train_admitted':0,
      'scope':'Original revisions all supported or explicitly quarantined; no assertion all questions passed. Repairs require separate review and census edition.'}
    save(output/'semantic-stage-proof.json',semanticproof)
    stages={}
    for name,filename,predecessor in [('SOURCE_REBIND','source-stage-proof.json',registryhash),('SEMANTIC_REVIEW','semantic-stage-proof.json',sha(output/'source-stage-proof.json'))]:
        stages[name]={'stage':name,'passed':True,'registry_sha256':registryhash,'decisions_sha256':decisionhash,'predecessor_sha256':predecessor,
                      'proof':{'path':str(output/filename),'sha256':sha(output/filename)}}
    save(output/'stage-receipts.json',stages)
    status=campaign_status({'registry':registry,'summary':{'retained_current_train':132}},receipts,stages,root)
    if status['issues'] or status['next_stage']!='LABEL_TOKEN_SPLIT':raise ValueError('controller_rejected:'+str(status))
    save(output/'status.json',status)
    save(output/'manifest.json',{'inputs':inputs,'outputs':{str(p.relative_to(output)):sha(p) for p in sorted(output.rglob('*')) if p.is_file()},'create_only':True})
    return status

def main():
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    print(json.dumps(export(Path.cwd(),a.output.resolve()),ensure_ascii=False,indent=2))
if __name__=='__main__':main()
