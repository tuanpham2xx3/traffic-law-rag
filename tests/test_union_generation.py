import pytest
from tools.data.prepare_union_generation import merge_inventory,reserve_slots,plan_slots


def test_inventory_dedup_rejects_runtime_or_group_drift():
    a=dict(source_id='a',runtime_passage='text',source_group='g')
    assert merge_inventory([[a],[dict(a,source_uses=2)]])==[a]
    with pytest.raises(ValueError,match='inventory_changed'):
        merge_inventory([[a],[dict(a,runtime_passage='changed')]])


def test_reserve_veto_excludes_capacity_but_not_facts():
    old=[dict(slot_id='ok',source_id='s',source_group='g',facts=[],style='direct'),
         dict(slot_id='bad',source_id='s',source_group='g',facts=[],style='direct')]
    assert [p['id'] for p in reserve_slots(old,{'bad'})]==['ok']


def test_build_uses_reserved_caps_and_bounded_prior_neighbors():
    sid='D::dieu_1::a'
    inventory=[dict(source_id=sid,source_group='g',doc_id='D',source_family='D::dieu_1',
                    split='train',status='structural_pending_semantic',runtime_passage='new veto prior')]
    atom=lambda aid,f:dict(atom_id=aid,source_id=sid,source_group='g',doc_id='D',
        fact=f,quote=f,qualified=True,coverage='new',topic='fees',risk='normal')
    old=[dict(slot_id='reserved',source_id=sid,source_group='g',facts=[dict(fact='reserved',quote='reserved')],style='direct',atom_ids=['old']),
         dict(slot_id='veto',source_id=sid,source_group='g',facts=[dict(fact='veto',quote='veto')],style='direct',atom_ids=['vetoatom'])]
    base=[dict(id='base',positive_chunk_id=sid,required_facts=[],query='base')]
    attempted=[dict(id='prior',query='previous question',source_group='elsewhere',required_facts=[dict(fact='prior',quote='prior')]),
               dict(id='samegroup',query='same group question',source_group='g',required_facts=[dict(fact='other',quote='other')])]
    slots,_,_,reserved=plan_slots([atom('new','new'),atom('vetoatom','veto'),atom('prioratom','prior')],inventory,base,old,{'veto'},attempted,[])
    assert len(reserved)==1 and len(slots)==1
    assert slots[0]['facts']==[dict(fact='new',quote='new')]
    neighbors={n['id'] for n in slots[0]['existing_neighbors']}
    assert 'prior' not in neighbors
    assert 'samegroup' in neighbors
    # Baseline2 + reserved1 has exhausted source cap3.
    slots,_,_,_=plan_slots([atom('new','new')],inventory,base*2,old,{'veto'},attempted,[])
    assert slots==[]
