from tools.data.audit_final_expansion_capacity import allocate_union, prepare_atoms


def atom(aid,sid,fact,quote=None):
    return {'atom_id':aid,'source_id':sid,'fact':fact,'quote':quote or fact,'qualified':True,'coverage':'new'}


def test_prior_fact_and_quote_never_recycled():
    rows=[atom('a','D::dieu_1::1','old'),atom('b','D::dieu_1::1','different','oldquote'),atom('c','D::dieu_1::1','new')]
    prior=[{'required_facts':[{'fact':'old','quote':'oldquote'}]}]
    kept,why=prepare_atoms(rows,prior,[])
    assert [x['atom_id'] for x in kept]==['c']
    assert len(why)==2


def test_priority_slots_preserved_and_global_caps():
    base=[{'positive_chunk_id':'D::dieu_1::a'}]*2
    old=[{'slot_id':'old','source_id':'D::dieu_1::a','atom_ids':['x'],'facts':[{'fact':'x','quote':'x'}]}]
    rows=[atom('x','D::dieu_1::a','x'),atom('y','D::dieu_1::a','y'),atom('z','D::dieu_1::b','z')]
    result=allocate_union(rows,base,old,set())
    assert result['priority_slot_ids']==['old']
    assert [x['atom_id'] for x in result['additional_backlog']]==['z']
    assert result['candidate_query_upper_bound']==4


def test_veto_facts_not_recycled_but_do_not_consume_caps():
    old=[{'slot_id':'bad','source_id':'D::dieu_1::a','atom_ids':['x'],'facts':[{'fact':'x','quote':'x'}]}]
    result=allocate_union([atom('x','D::dieu_1::a','x'),atom('y','D::dieu_1::a','y')],[],old,{'bad'})
    assert result['priority_slot_ids']==[]
    assert [a['atom_id'] for a in result['additional_backlog']]==['y']


def test_exact_duplicate_content_across_atom_ids_removed():
    kept,_=prepare_atoms([atom('a','A::dieu_1::1','same'),atom('b','B::dieu_1::1','same')],[],[])
    assert len(kept)==1


def test_family_cap8_not_chunkid_only():
    base=[{'positive_chunk_id':f'D::dieu_1::{i}'} for i in range(8)]
    result=allocate_union([atom('a','D::dieu_1::new','new')],base,[],set())
    assert not result['additional_backlog']


def test_partial_or_uncertain_never_eligible():
    rows=[atom('a','D::dieu_1::1','x'),{**atom('b','D::dieu_1::1','y'),'qualified':False},
          {**atom('c','D::dieu_1::1','z'),'coverage':'uncertain'}]
    kept,_=prepare_atoms(rows,[],[])
    assert [a['atom_id'] for a in kept]==['a']


def test_readonly_verifier_does_not_write_parent(tmp_path,monkeypatch):
    import json
    import tools.data.audit_final_expansion_capacity as module
    (tmp_path/'qualification-jobs.json').write_text('[]',encoding='utf-8')
    (tmp_path/'qualification-state.json').write_text('{"records":{}}',encoding='utf-8')
    (tmp_path/'atoms.jsonl').write_text('',encoding='utf-8')
    (tmp_path/'atom-source-dispositions.json').write_text('[]',encoding='utf-8')
    (tmp_path/'qualification-manifest.json').write_text('{"preserve":"exact bytes"}',encoding='utf-8')
    before={p.name:p.read_bytes() for p in tmp_path.iterdir()}
    calls=[]
    monkeypatch.setattr(module,'verify_activation',lambda root:calls.append('activation'))
    monkeypatch.setattr(module,'verify_state',lambda root,jobs,state,complete:calls.append(complete))
    monkeypatch.setattr(module,'assemble',lambda jobs,state:([],[]))
    assert module.read_fresh_verified(tmp_path)==([],[],[])
    assert calls==['activation',True]
    assert {p.name:p.read_bytes() for p in tmp_path.iterdir()}==before
