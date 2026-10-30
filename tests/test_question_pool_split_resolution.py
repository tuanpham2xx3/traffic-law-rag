from tools.data.question_pool_split_resolution import resolve


def test_absence_of_component_never_assigns_train():
    row={'id':'q','retained_current_train_not_recertified':False,'destinations':[{'canonical_family':'D::dieu_1','source_group':'g','split':'train'}]}
    assert resolve(row,[],set())['split_status']=='pending_relation_component'


def test_related_gold_family_blocks_train_even_if_direct_family_clear():
    row={'id':'q','destinations':[{'canonical_family':'D::dieu_1','source_group':'g','split':'train'}]}
    components=[{'component_id':'g','families':['D::dieu_1','E::dieu_1'],'split':'train'}]
    assert resolve(row,components,{'E::dieu_1'})['split_status']=='protected_component'


def test_verified_train_component_is_split_only_not_admission():
    row={'id':'q','destinations':[{'canonical_family':'D::dieu_1','source_group':'g','split':'train'}]}
    r=resolve(row,[{'component_id':'g','families':['D::dieu_1'],'split':'train'}],set())
    assert r['split_status']=='verified_inherited_train_component'
    assert r['train_admitted'] is False


def test_unique_existing_train_relation_component_corrects_family_as_group_claim():
    row={'id':'q','destinations':[{'canonical_family':'D::dieu_2','source_group':'D::dieu_2','split':'train'}]}
    r=resolve(row,[{'component_id':'D::dieu_1','families':['D::dieu_1','D::dieu_2'],'split':'train'}],set())
    assert r['split_status']=='reconciled_inherited_train_component'
    assert r['witnesses'][0]['proposed_source_group']=='D::dieu_1'


def test_latest_train_relation_proof_supersedes_old_quarantine_claim():
    row={'id':'q','destinations':[{'canonical_family':'D::dieu_2','source_group':'new::D::dieu_2','split':'quarantine'}]}
    r=resolve(row,[{'component_id':'doc-group','families':['D::dieu_2'],'split':'train'}],set())
    assert r['split_status']=='reconciled_inherited_train_component'
    assert r['train_admitted'] is False
