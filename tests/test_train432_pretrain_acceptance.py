"""Readiness stays closed on missing evaluation, unresolved data or stale review."""
import importlib


def test_missing_evaluation_never_counts_as_ready():
    m=importlib.import_module('tools.data.train432_pretrain_acceptance')
    result=m.decide(data_errors=[],evaluation={'new_split_frozen':False,
        'current_certified_validation_questions':0,'current_certified_test_questions':0})
    assert result['gate']=='STOP_EVALUATION_CAPACITY'
    assert not result['model_training_authorized']
    assert result['validation_shortfall']==70 and result['test_shortfall']==100


def test_data_error_has_priority_over_capacity_and_is_reported():
    m=importlib.import_module('tools.data.train432_pretrain_acceptance')
    result=m.decide(data_errors=['stale_source'],evaluation={})
    assert result['gate']=='HOLD_DATA' and result['errors']==['stale_source']


def test_counts_alone_cannot_unlock_missing_bundle():
    m=importlib.import_module('tools.data.train432_pretrain_acceptance')
    result=m.decide(data_errors=[],evaluation={'new_split_frozen':True,
        'current_certified_validation_questions':70,'current_certified_test_questions':100})
    assert result['gate']=='HOLD_DATA'
    assert 'reproducible_bundle_missing' in result['errors']


def test_original_negative_hold_blocks_export_unless_query_dispositioned():
    m=importlib.import_module('tools.data.train432_pretrain_acceptance')
    result={'negative_holds':[{'query_id':'q1','candidate_index':2}], 'positive_holds':[]}
    assert m.unresolved_negative_holds(result,set())==['unresolved_negative_hold:q1:2']
    assert m.unresolved_negative_holds(result,{'q1'})==[]
