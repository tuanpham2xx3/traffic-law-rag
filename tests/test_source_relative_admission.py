from tools.data.source_relative_admission import audit_rows


def example():
    from tools.data.amendment_train_labels import fact_revision
    facts=[{'fact':'amount 150','quote':'150'}];revision=fact_revision(facts)
    p={'label':'positive','canonical_family':'D::dieu_1','passage':'amount 150','supported_fact_indexes':[0],
       'verified':True,'uncertain':False,'fact_revision_sha256':revision,'fact_strings':['amount 150'],'facts_supported':[True]}
    ns=[{'label':'negative','canonical_family':'D::dieu_2','passage':s,'supported_fact_indexes':[],
         'verified':True,'uncertain':False,'facts_supported':[False],'fact_revision_sha256':revision,
         'fact_strings':['amount 150'],'reason':'different requirement'} for s in ('term three years','notice one day')]
    row={'id':'q','query':'amount?','required_facts':facts,'fact_revision_sha256':revision,'candidates':[p,*ns],
         'canonical_family':'D::dieu_1','train_admitted':False}
    original={'case':{'id':'q','query':'amount?','required_facts':facts}}
    return row,original


def test_same_fact_revision_and_original_question_required():
    r,o=example()
    assert audit_rows([r],[o],{'D::dieu_1','D::dieu_2'})==[]
    r['query']='changed query'
    assert 'original_query_or_facts_changed:q' in audit_rows([r],[o],{'D::dieu_1','D::dieu_2'})


def test_partial_or_unknown_source_cannot_be_admitted_as_negative():
    r,o=example();r['candidates'][1]['label']='partial'
    assert 'negative_label_count:q' in audit_rows([r],[o],{'D::dieu_1'})
    assert any('candidate_family_not_eligible' in x for x in audit_rows([r],[o],{'D::dieu_1'}))


def test_existing_answer_quote_disqualifies_negative():
    r,o=example();r['candidates'][1]['passage']='amount 150'
    assert 'negative_contains_required_quote:q' in audit_rows([r],[o],{'D::dieu_1','D::dieu_2'})


def test_boolean_cannot_be_used_as_fact_index():
    r,o=example();r['candidates'][0]['supported_fact_indexes']=[False]
    assert 'candidate_fact_indexes_invalid:q' in audit_rows([r],[o],{'D::dieu_1','D::dieu_2'})


def test_integer_zero_cannot_replace_negative_support_boolean():
    r,o=example();r['candidates'][1]['facts_supported']=[0]
    assert 'candidate_support_booleans_invalid:q' in audit_rows([r],[o],{'D::dieu_1','D::dieu_2'})
