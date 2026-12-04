"""Candidate quantity must not masquerade as certified evaluation capacity."""
import importlib


def test_used_training_family_blocks_whole_component():
    m=importlib.import_module('tools.data.build_train432_component_split')
    components=[{'component_id':'c','families':['A::dieu_1','B::dieu_2'],'instruments':['A','B']}]
    result=m.classify_components(components,{'B::dieu_2'},[],[])
    assert result[0]['evaluation_disposition']=='EXCLUDED_TRAIN_EXPOSURE'
    assert result[0]['exposed_training_families']==['B::dieu_2']


def test_unreviewed_excluded_components_do_not_become_validation():
    m=importlib.import_module('tools.data.build_train432_component_split')
    rows=m.classify_components([{'component_id':'c','families':['A::dieu_1'],'instruments':['A']}],set(),[],[])
    assert rows[0]['evaluation_disposition']=='HOLD_SCOPE_REVIEW_REQUIRED'
    assert rows[0]['authorized_evaluation_units']==0


def test_exposed_old_evaluation_is_regression_even_without_current_train_family():
    m=importlib.import_module('tools.data.build_train432_component_split')
    rows=m.classify_components([{'component_id':'c','families':['A::dieu_1'],'instruments':['A']}],set(),['A::dieu_1'],[])
    assert rows[0]['evaluation_disposition']=='EXCLUDED_EXPOSED_REGRESSION'


def test_baseline_training_unlocated_scope_blocks_instrument():
    m=importlib.import_module('tools.data.build_train432_component_split')
    rows=m.classify_components([{'component_id':'c','families':['A::dieu_1'],'instruments':['A']}],set(),[],['A'])
    assert rows[0]['evaluation_disposition']=='EXCLUDED_BASELINE_UNLOCATED_TRAIN'
