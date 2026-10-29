from tools.data.source_relative_split_audit import audit_scope, graph_components


def kwargs():
    return {'questions':[{'packet':{'canonical_family':'A::dieu_1','source':{'passage':'source'}},'case':{'id':'q'}}],
            'old_split':[], 'old_components':[],
            'expansion_split':[{'chunk_id':'a','canonical_family':'A::dieu_1','split':'quarantine'}],
            'eligible':[{'canonical_family':'A::dieu_1'}], 'blocked':[],
            'edges':[{'source_doc':'A','target_doc':'B'}], 'evaluation':[], 'core':[]}


def test_clear_protected_scope_is_not_train_admission():
    result=audit_scope(**kwargs())
    assert result['passed'] and result['protected_scope_clear_rows']==1
    assert result['train_admitted'] is False and result['authoritative_train_rows_now']==0
    assert result['proposed_components'][0]['external_documents']==['B']


def test_transitive_protected_component_blocks_even_without_direct_family_match():
    args=kwargs();args['edges'].append({'source_doc':'B','target_doc':'C'})
    args['old_split']=[{'chunk_id':'c','canonical_family':'C::dieu_9','split':'gold_blocked'}]
    result=audit_scope(**args)
    assert not result['passed'] and result['relation_protected_overlap']==1
    assert result['per_question'][0]['protected_document_witnesses']==['C']


def test_explicit_gold_registry_blocks_when_old_split_omits_family():
    args=kwargs();args['old_components']=[{'gold_members':['A::dieu_1'],'families':[],'split':'quarantine'}]
    result=audit_scope(**args)
    assert not result['passed'] and result['direct_protected_overlap']==1


def test_exact_body_match_to_protected_source_blocks():
    args=kwargs();args['core']=[{'chunk_id':'core','text':' SOURCE '}]
    args['old_split']=[{'chunk_id':'core','canonical_family':'C::dieu_9','split':'test'}]
    result=audit_scope(**args)
    assert not result['passed'] and result['protected_body_matches']==1


def test_document_parts_join_one_component_with_external_members():
    owners,groups=graph_components([{'source_doc':'A-PART1','target_doc':'B'},
                                   {'source_doc':'A-PART2','target_doc':'C'}])
    assert owners['A']==owners['B']==owners['C']
    assert groups[owners['A']]=={'A','B','C'}
