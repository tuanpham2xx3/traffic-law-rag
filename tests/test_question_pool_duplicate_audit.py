from tools.data.question_pool_duplicate_audit import audit

def row(i,q,fact,quote):
    return {'id':i,'query':q,'row_sha256':i,'required_facts':[{'fact':fact,'quote':quote}]}

def binding(i,family):
    return {'id':i,'row_sha256':i,'disposition':'source_equal','destinations':[{'canonical_family':family}]}

def test_paraphrases_same_fact_are_variants_not_new_coverage():
    result=audit([row('a','mức phạt?','5 triệu','năm triệu'),row('b','phạt bao nhiêu?','5 triệu','năm triệu')],
                 [binding('a','D::1'),binding('b','D::1')])
    assert result['same_evidence_variant_groups'][0]['ids']==['a','b']
    assert result['automatic_exclusions']==[]

def test_numbers_polarity_and_family_are_not_erased():
    data=[row('a','Q','5 triệu','năm triệu'),row('b','Q2','6 triệu','sáu triệu'),row('c','Q3','5 triệu','năm triệu')]
    result=audit(data,[binding('a','D::1'),binding('b','D::1'),binding('c','D::2')])
    assert result['same_evidence_variant_groups']==[]

def test_stale_binding_fails_closed():
    import pytest
    b=binding('a','D::1');b['row_sha256']='stale'
    with pytest.raises(ValueError,match='stale'):
        audit([row('a','Q','F','quote')],[b])
