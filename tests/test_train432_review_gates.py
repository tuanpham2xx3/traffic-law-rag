"""A review cannot be admitted by changing verdict flags or copying stale evidence."""
import copy
import importlib


def fixture():
    packet={'query_id':'q','record_sha256':'record','positive_passage':'P','required_facts':['F'],
        'preparation_holds':[],'candidates':[{'candidate_index':0,'proposed_label':'positive'},
            {'candidate_index':1,'proposed_label':'negative','original_sha256':'n','visible_sha256':'visible'}]}
    review={'query_id':'q','record_sha256':'record','reviewer':'agent/test','positive_verdict':'PASS',
        'positive_reason':'Passage supports the stated fact.','topic':'traffic_rules','issues':[],
        'negative_reviews':[{'candidate_index':1,'original_sha256':'n','visible_sha256':'visible',
            'verdict':'PASS_ZERO_FACT','supported_fact_indices':[],'reason':'Different legal conduct; no required fact.'}]}
    return packet,review


def test_stale_digest_cannot_count_as_review():
    m=importlib.import_module('tools.data.verify_train432_positives');p,r=fixture();r['record_sha256']='old'
    assert 'stale_record:q' in m.validate_reviews([p],[r])['errors']


def test_partial_negative_is_not_zero_fact_even_with_pass_flag():
    m=importlib.import_module('tools.data.verify_train432_positives');p,r=fixture()
    r['negative_reviews'][0]['supported_fact_indices']=[0]
    assert any('negative_partial_marked_pass' in e for e in m.validate_reviews([p],[r])['errors'])


def test_missing_duplicate_or_unknown_query_review_is_rejected():
    m=importlib.import_module('tools.data.verify_train432_positives');p,r=fixture()
    assert 'missing_review:q' in m.validate_reviews([p],[])['errors']
    assert 'duplicate_review:q' in m.validate_reviews([p],[r,r])['errors']
    bad=copy.deepcopy(r);bad['query_id']='other'
    assert 'unknown_review:other' in m.validate_reviews([p],[r,bad])['errors']


def test_valid_review_passes_but_hold_is_not_pass_and_reason_is_required():
    m=importlib.import_module('tools.data.verify_train432_positives');p,r=fixture()
    result=m.validate_reviews([p],[r]);assert result['errors']==[] and result['positive_pass']==1
    r['positive_verdict']='HOLD';result=m.validate_reviews([p],[r])
    assert result['positive_holds']==['q'] and result['positive_pass']==0
    r['positive_reason']=''
    assert 'positive_reason_missing:q' in m.validate_reviews([p],[r])['errors']


def test_negative_receipt_binds_visible_passage_and_requires_complete_index_set():
    m=importlib.import_module('tools.data.verify_train432_positives');p,r=fixture()
    r['negative_reviews'][0]['visible_sha256']='wrong'
    assert any('stale_negative' in e for e in m.validate_reviews([p],[r])['errors'])
    r['negative_reviews']=[]
    assert any('negative_review_index_set' in e for e in m.validate_reviews([p],[r])['errors'])
