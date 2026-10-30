import pytest
from tools.data.question_pool_source_stage import account_sources


def fixture():
    registry=[{'id':'retained','row_sha256':'a','current_admitted_membership_verified':True},
              {'id':'protected','row_sha256':'b','current_admitted_membership_verified':False},
              {'id':'ambiguous','row_sha256':'c','current_admitted_membership_verified':False},
              {'id':'pending','row_sha256':'d','current_admitted_membership_verified':False}]
    bindings=[{'id':r['id'],'row_sha256':r['row_sha256'],'disposition':d,
       'source_binding_verified':d not in {'ambiguous'},'destinations':[{'canonical_family':'F','protected':d=='protected'}]}
       for r,d in zip(registry,['source_equal','protected','ambiguous','rebound'])]
    return registry,bindings


def test_source_accounting_does_not_turn_retained_membership_into_recertification():
    ledger=account_sources(*fixture(),protected_families={'F'})
    assert [r['accounting_disposition'] for r in ledger]==['retained_current_train_not_recertified','gold_reserved','quarantined_source','pending_semantic']
    assert all(r['semantic_protocol_recertified'] is False for r in ledger)
    assert ledger[0]['final_decision'] is None
    assert ledger[1]['final_decision']=='gold_reserved'
    assert ledger[2]['final_decision']=='quarantined_source'
    assert ledger[3]['final_decision'] is None


def test_stale_source_row_fails_closed():
    registry,bindings=fixture();bindings[0]['row_sha256']='old'
    with pytest.raises(ValueError,match='stale_source_row'):
        account_sources(registry,bindings,protected_families={'F'})


def test_protected_requires_actual_registry_family():
    with pytest.raises(ValueError,match='protected_registry_family_missing'):
        account_sources(*fixture(),protected_families=set())


def test_missing_and_duplicate_source_ids_fail():
    registry,bindings=fixture()
    with pytest.raises(ValueError,match='source_id_set_mismatch'):
        account_sources(registry,bindings[:-1],protected_families={'F'})
    with pytest.raises(ValueError,match='duplicate_source_id'):
        account_sources(registry,bindings+[bindings[0]],protected_families={'F'})


def test_source_stage_does_not_silently_retain_protected_current_train():
    registry,bindings=fixture();registry[1]['current_admitted_membership_verified']=True
    with pytest.raises(ValueError,match='retained_membership_source_conflict'):
        account_sources(registry,bindings,protected_families={'F'})


def test_string_membership_boolean_rejected():
    registry,bindings=fixture();registry[0]['current_admitted_membership_verified']='false'
    with pytest.raises(ValueError,match='invalid_membership_boolean'):
        account_sources(registry,bindings,protected_families={'F'})


def test_string_source_binding_boolean_rejected():
    registry,bindings=fixture();bindings[3]['source_binding_verified']='true'
    with pytest.raises(ValueError,match='unique_source_binding_invalid'):
        account_sources(registry,bindings,protected_families={'F'})
