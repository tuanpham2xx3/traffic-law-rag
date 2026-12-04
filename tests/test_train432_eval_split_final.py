import importlib


def test_alias_to_one_training_fact_excludes_entire_connected_component():
    m=importlib.import_module('tools.data.train432_eval_split_final')
    scopes=[{'scope_id':'a','family':'D::dieu_1','component_id':'c'},
            {'scope_id':'b','family':'D::dieu_1','component_id':'c'},
            {'scope_id':'z','family':'E::dieu_2','component_id':'e'}]
    reviews=[{'scope_id':'a','decision':'HOLD_TRAIN_OVERLAP'},
             {'scope_id':'b','decision':'CLEAR_FINITE_REVIEW'},
             {'scope_id':'z','decision':'CLEAR_FINITE_REVIEW'}]
    allowed,held=m.close_train_exposure(scopes,reviews,[])
    assert [s['scope_id'] for s in allowed]==['z']
    assert held['b']=='CONNECTED_TRAIN_FACT_EXPOSURE'


def test_added_semantic_cosplit_propagates_training_exposure():
    m=importlib.import_module('tools.data.train432_eval_split_final')
    scopes=[{'scope_id':'a','family':'D::dieu_1','component_id':'c'},
            {'scope_id':'b','family':'E::dieu_2','component_id':'e'}]
    reviews=[{'scope_id':'a','decision':'HOLD_TRAIN_OVERLAP'},
             {'scope_id':'b','decision':'CLEAR_FINITE_REVIEW'}]
    allowed,held=m.close_train_exposure(scopes,reviews,[['D::dieu_1','E::dieu_2']])
    assert not allowed and held['b']=='CONNECTED_TRAIN_FACT_EXPOSURE'


def test_allocation_requires_exact_component_preserving_capacity():
    m=importlib.import_module('tools.data.train432_eval_split_final')
    groups={'one':list(range(6)),'two':list(range(5)),'three':list(range(4))}
    assignment=m.pack_groups(groups,validation_count=5,test_count=7)
    assert sum(len(groups[g]) for g,s in assignment.items() if s=='validation')>=5
    assert sum(len(groups[g]) for g,s in assignment.items() if s=='test')>=7
    assert m.pack_groups({'one':list(range(12))},5,7) is None
