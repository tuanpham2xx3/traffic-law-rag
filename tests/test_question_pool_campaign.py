import hashlib
import json
import pytest
from tools.data.question_pool_campaign import inventory, validate_receipts, campaign_status


def collection(name, records, authority=False):
    return {'name':name,'path':name+'.jsonl','rows':records,'admission_authority_verified':authority}


def test_union_preserves_revisions_and_current_package_membership():
    old={'id':'q','case':{'question':'old query','required_facts':[]},'source':{'text':'old'},'train_admitted':False}
    current={'id':'q','query':'corrected query','positive':{'passage':'current'},'train_admitted':True}
    another={'id':'r','query':'other query','train_admitted':False}
    r=inventory([collection('old',[old,another]),collection('current',[current],True)])
    assert r['summary']['unique_ids']==2
    assert r['summary']['retained_current_train']==1
    assert r['summary']['pending_reconciliation']==1
    q=next(x for x in r['registry'] if x['id']=='q')
    assert q['query']=='corrected query' and len(q['revisions'])==2
    assert q['state']=='retained_current_train_not_recertified'


def test_accepted_flag_does_not_admit_and_duplicate_source_ids_fail():
    row={'id':'q','query':'query','accepted':True,'train_admitted':False}
    assert inventory([collection('old',[row])])['summary']['retained_current_train']==0
    with pytest.raises(ValueError,match='duplicate_id_within_collection'):
        inventory([collection('old',[row,row])])


@pytest.mark.parametrize('row',[{'id':'q','query':'','train_admitted':False},
 {'id':'q','query':'question','train_admitted':'false'}, {'query':'question'}])
def test_bad_schema_fails_closed(row):
    with pytest.raises(ValueError):inventory([collection('old',[row])])


def test_review_requires_current_row_hash_and_real_proof(tmp_path):
    row=inventory([collection('old',[{'id':'q','query':'query'}])])['registry'][0]
    proof=tmp_path/'proof.json';proof.write_text('{}')
    receipt={'id':'q','row_sha256':row['row_sha256'],'decision':'quarantined_source',
             'reviewer':'Codex','reason':'source absent','proof':{'path':str(proof),'sha256':hashlib.sha256(proof.read_bytes()).hexdigest()}}
    assert validate_receipts([row],[receipt],tmp_path)['verified_decisions']==1
    receipt['row_sha256']='0'*64
    assert 'stale_row_revision:q' in validate_receipts([row],[receipt],tmp_path)['issues']
    receipt['row_sha256']=row['row_sha256'];proof.write_text('changed')
    assert 'proof_hash_mismatch:q' in validate_receipts([row],[receipt],tmp_path)['issues']


def test_stage_skip_cannot_report_done(tmp_path):
    census=inventory([collection('old',[{'id':'q','query':'query'}])])
    result=campaign_status(census,[],{'EVALUATION':{'passed':True}},tmp_path)
    assert not result['complete']
    assert result['next_stage']=='SOURCE_REBIND'


def test_unknown_and_duplicate_receipts_are_rejected(tmp_path):
    row=inventory([collection('old',[{'id':'q','query':'query'}])])['registry'][0]
    r={'id':'unknown'}
    assert 'unknown_question:unknown' in validate_receipts([row],[r],tmp_path)['issues']
    assert 'duplicate_decision:unknown' in validate_receipts([row],[r,r],tmp_path)['issues']


def test_train_disposition_cannot_use_an_arbitrary_proof_file(tmp_path):
    row=inventory([collection('old',[{'id':'q','query':'query'}])])['registry'][0]
    proof=tmp_path/'proof.json';proof.write_text('{}')
    r={'id':'q','row_sha256':row['row_sha256'],'decision':'train','reviewer':'Codex','reason':'checked',
       'proof':{'path':str(proof),'sha256':hashlib.sha256(proof.read_bytes()).hexdigest()}}
    result=validate_receipts([row],[r],tmp_path)
    assert result['verified_decisions']==0
    assert 'admission_evidence_contract_failed:q' in result['issues']


def test_stage_pass_string_is_not_boolean(tmp_path):
    from tools.data.question_pool_campaign import stage_valid
    assert not stage_valid('COVERAGE',{'stage':'COVERAGE','passed':'true'},'h',tmp_path)


def test_gold_reservation_needs_source_split_proof_without_training_labels(tmp_path):
    row=inventory([collection('old',[{'id':'q','query':'query'}])])['registry'][0]
    registry=tmp_path/'registry.json';registry.write_text('{}')
    evidence={'id':'q','row_sha256':row['row_sha256'],'decision':'gold_reserved','passed':True,
      'checks':{'source':True,'protected_split':True},
      'evidence_manifest':{str(registry):hashlib.sha256(registry.read_bytes()).hexdigest()}}
    proof=tmp_path/'proof.json';proof.write_text(json.dumps(evidence))
    r={'id':'q','row_sha256':row['row_sha256'],'decision':'gold_reserved','reviewer':'Codex','reason':'protected family',
       'proof':{'path':str(proof),'sha256':hashlib.sha256(proof.read_bytes()).hexdigest()}}
    # A claimed protected-family decision still needs the actual registry.
    assert validate_receipts([row],[r],tmp_path)['verified_decisions']==0


def test_structurally_plausible_fake_admission_is_not_authority(tmp_path):
    row=inventory([collection('old',[{'id':'q','query':'query'}])])['registry'][0]
    arbitrary=tmp_path/'arbitrary.json';arbitrary.write_text('{}')
    e={'id':'q','row_sha256':row['row_sha256'],'decision':'train','passed':True,
       'checks':{k:True for k in ['source','semantic','labels','pair384','protected_split']},
       'evidence_manifest':{str(arbitrary):hashlib.sha256(arbitrary.read_bytes()).hexdigest()}}
    proof=tmp_path/'proof.json';proof.write_text(json.dumps(e))
    r={'id':'q','row_sha256':row['row_sha256'],'decision':'train','reviewer':'Codex','reason':'claim',
       'proof':{'path':str(proof),'sha256':hashlib.sha256(proof.read_bytes()).hexdigest()}}
    assert validate_receipts([row],[r],tmp_path)['verified_decisions']==0


def test_stage_must_bind_decision_ledger_and_preceding_proof(tmp_path):
    from tools.data.question_pool_campaign import stage_valid
    witness=tmp_path/'witness.json';witness.write_text('{}')
    output={'passed':True,'stage':'SOURCE_REBIND','registry_sha256':'r','unresolved_rows':0,
      'evidence_manifest':{str(witness):hashlib.sha256(witness.read_bytes()).hexdigest()}}
    proof=tmp_path/'stage.json';proof.write_text(json.dumps(output))
    r={'passed':True,'stage':'SOURCE_REBIND','registry_sha256':'r',
       'proof':{'path':str(proof),'sha256':hashlib.sha256(proof.read_bytes()).hexdigest()}}
    assert not stage_valid('SOURCE_REBIND',r,'r',tmp_path)


def test_stage_pass_is_invalidated_by_changed_ledger(tmp_path):
    from tools.data.question_pool_campaign import stage_valid
    witness=tmp_path/'witness.json';witness.write_text('{}')
    output={'passed':True,'stage':'SOURCE_REBIND','registry_sha256':'r','unresolved_rows':0,
      'decisions_sha256':'d','predecessor_sha256':'r',
      'evidence_manifest':{str(witness):hashlib.sha256(witness.read_bytes()).hexdigest()}}
    proof=tmp_path/'stage.json';proof.write_text(json.dumps(output))
    receipt={**output,'proof':{'path':str(proof),'sha256':hashlib.sha256(proof.read_bytes()).hexdigest()}}
    assert stage_valid('SOURCE_REBIND',receipt,'r',tmp_path,decision_hash='d',predecessor_hash='r')
    assert not stage_valid('SOURCE_REBIND',receipt,'r',tmp_path,decision_hash='changed',predecessor_hash='r')
    assert not stage_valid('SOURCE_REBIND',receipt,'r',tmp_path,decision_hash='d',predecessor_hash='changed')


def test_gold_family_uses_verified_current_source_binding_not_stale_claim(tmp_path):
    from tools.data.question_pool_campaign import verify_authoritative_disposition
    p1=tmp_path/'reports/reranker-balanced-v1/P1-split-v3';p1.mkdir(parents=True)
    split=p1/'split-decisions.json';split.write_text(json.dumps([{'canonical_family':'D::dieu_2','split':'gold_blocked'}]))
    (p1/'manifest.json').write_text(json.dumps({'outputs':{'split-decisions.json':hashlib.sha256(split.read_bytes()).hexdigest()}}))
    folder=tmp_path/'reports/question-pool-source-rebind-v4';folder.mkdir(parents=True)
    row={'id':'q','row_sha256':'row','source_family_claim':'D::dieu_1'}
    bindings=folder/'source-rebind.jsonl'
    bindings.write_text(json.dumps({'id':'q','row_sha256':'row','disposition':'protected','destinations':[{'canonical_family':'D::dieu_2','protected':True}]})+'\n')
    (folder/'manifest.json').write_text(json.dumps({'outputs':{'source-rebind.jsonl':hashlib.sha256(bindings.read_bytes()).hexdigest()}}))
    proof={'protected_registry':str(split.resolve()),'source_binding_manifest':str((folder/'manifest.json').resolve())}
    assert verify_authoritative_disposition(row,'gold_reserved',proof,tmp_path)
