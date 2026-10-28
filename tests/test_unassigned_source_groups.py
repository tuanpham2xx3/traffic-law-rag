import pytest

from tools.data.plan_unassigned_source_groups import allocate_components, validate_assignable, propose


def component(cid, families, prior=()):
    return {'component_id':cid,'families':families,'split':'quarantine',
            'reasons':['unassigned_family'],'prior_splits':list(prior),
            'gold_members':[],'corrected_origin_members':[]}


def test_whole_components_respect_forced_train_and_meet_all_targets():
    groups=[component('forced',['f1','f2'],['train']),component('a',['f3']),
            component('b',['f4']),component('c',['f5']),component('d',['f6'])]
    result=allocate_components(groups, {'train':1,'validation':0,'test':0},
                               {'train':3,'validation':2,'test':2})
    assert result['gate']=='PASS_SOURCE_ASSIGNMENT_PROPOSAL'
    assert result['final_family_counts']=={'train':3,'validation':2,'test':2}
    assert next(r for r in result['proposals'] if r['component_id']=='forced')['proposed_split']=='train'
    assert {r['component_id'] for r in result['proposals']}=={'forced','a','b','c','d'}


def test_indivisible_components_fail_even_when_total_family_count_matches():
    groups=[component('a',['f1','f2','f3'])]
    result=allocate_components(groups, {'train':0,'validation':0,'test':0},
                               {'train':1,'validation':1,'test':1})
    assert result['gate']=='STOP_NOT_MET_SOURCE_ASSIGNMENT'
    assert result['proposals']==[]


@pytest.mark.parametrize('mutation', ['gold','corrected','reference','prior_conflict','extra_reason'])
def test_unassigned_label_alone_cannot_waive_blocking_evidence(mutation):
    row=component('a',['f1'])
    gold=set();corrected=set();reference=set()
    if mutation=='gold':gold={'f1'}
    elif mutation=='corrected':corrected={'f1'}
    elif mutation=='reference':reference={'f1'}
    elif mutation=='prior_conflict':row['prior_splits']=['train','test']
    else:row['reasons'].append('unresolved_reference')
    with pytest.raises(ValueError):
        validate_assignable(row,{'f1'},gold,corrected,reference)


def test_component_order_does_not_change_allocation():
    groups=[component(str(i),[f'f{i}']) for i in range(6)]
    initial={'train':0,'validation':0,'test':0};target={'train':2,'validation':2,'test':2}
    assert allocate_components(groups,initial,target)==allocate_components(list(reversed(groups)),initial,target)


def test_real_source_proposal_retains_all_prior_assignments_and_never_admits():
    result=propose()
    assert result['gate']=='PASS_SOURCE_ASSIGNMENT_PROPOSAL'
    assert result['assignable_components']==54
    assert result['assignable_canonical_families']==65
    assert result['final_family_counts']=={'train':59,'validation':12,'test':17}
    assert result['default_query_slot_ceilings']=={'train':354,'validation':72,'test':102}
    assert result['source_or_split_modified'] is False
    assert result['train_admitted']==0
    assert all(r['proposed_split']=='train' for r in result['proposals'] if r['prior_splits'])
    assert all(r['admitted'] is False for r in result['proposals'])
