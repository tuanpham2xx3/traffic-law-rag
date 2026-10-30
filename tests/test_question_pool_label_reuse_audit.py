from tools.data.question_pool_label_reuse_audit import negative_contract


def test_exact_negative_payload_needs_unchanged_query_facts_and_visibility():
    row={'query':'q','required_facts':[{'fact':'fact','quote':'evidence'}],'fact_revision_sha256':'same'}
    negative={'query':'q','required_facts':row['required_facts'],'fact_revision_sha256':'same','label':'negative','verified_negative':True,'uncertain':False,'supported_fact_indices':[],'candidate_passage_visible':'visible'}
    capture={'query_complete':True,'positive_visible':'visible','pair_tokens':3}
    result=negative_contract(row,negative,capture)
    assert result['query_equal'] and result['facts_content_equal'] and result['visible_bytes_equal']
    assert result['legacy_negative_contract_valid']
    negative['query']='different'
    assert not negative_contract(row,negative,capture)['query_equal']


def test_changed_fact_strings_invalidate_payload_even_with_equal_hash():
    row={'query':'q','required_facts':[{'fact':'100 đồng','quote':'100 đồng'}],'fact_revision_sha256':'same'}
    negative={'query':'q','fact_strings':['1000 đồng'],'fact_revision_sha256':'same','label':'negative','verified':True,'uncertain':False,'supported_fact_indexes':[],'passage':'visible'}
    result=negative_contract(row,negative,{'query_complete':True,'positive_visible':'visible','pair_tokens':3})
    assert not result['facts_content_equal']
    assert result['legacy_fact_hash_equal']


def test_string_booleans_do_not_reuse_legacy_negative_verdict():
    row={'query':'q','required_facts':[]}
    negative={'label':'negative','verified_negative':'true','uncertain':False,'supported_fact_indexes':[]}
    assert not negative_contract(row,negative,{'query_complete':True,'positive_visible':'x','pair_tokens':3})['legacy_negative_contract_valid']


def test_legacy_required_facts_string_array_compares_actual_fact_strings():
    row={'query':'q','required_facts':[{'fact':'100 đồng','quote':'100 đồng'}]}
    negative={'query':'q','required_facts':['100 đồng'],'label':'negative','verified':True,'uncertain':False,'supported_fact_indexes':[],'passage':'visible'}
    assert negative_contract(row,negative,{'query_complete':True,'positive_visible':'visible','pair_tokens':3})['facts_content_equal']
