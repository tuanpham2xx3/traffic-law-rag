import importlib


def _case():
    pool={'query_id':'q','required_facts':[{'fact':'a'},{'fact':'b'}],
          'candidates':[{'chunk_id':'c1','passage_sha256':'h1'}, {'chunk_id':'c2','passage_sha256':'h2'}]}
    receipts=[
        {'query_id':'q','candidate_chunk_id':'c1','passage_sha256':'h1','verdict':'SUPPORTS_ALL','supported_fact_indices':[0,1],'reason':'supports both','reviewer':'r'},
        {'query_id':'q','candidate_chunk_id':'c2','passage_sha256':'h2','verdict':'ZERO_FACT','supported_fact_indices':[],'reason':'supports none','reviewer':'r'},
    ]
    return pool,receipts


def test_review_verifier_accepts_exact_complete_labels():
    m=importlib.import_module('tools.data.verify_train432_eval_pool_reviews')
    pool,receipts=_case()
    result=m.verify([pool],[receipts])
    assert result['passed'] and result['reviewed_pairs']==2


def test_review_verifier_fails_closed_on_missing_uncertain_or_false_zero():
    m=importlib.import_module('tools.data.verify_train432_eval_pool_reviews')
    pool,receipts=_case()
    result=m.verify([pool],[receipts[:1]])
    assert not result['passed'] and any('missing_pairs' in e for e in result['errors'])
    receipts[1]['verdict']='UNCERTAIN'
    result=m.verify([pool],[receipts])
    assert not result['passed'] and result['unresolved']==1
    receipts[1]['verdict']='ZERO_FACT'; receipts[1]['supported_fact_indices']=[0]
    result=m.verify([pool],[receipts])
    assert not result['passed'] and any('zero_fact_with_support' in e for e in result['errors'])


def test_review_verifier_rejects_incomplete_all_but_allows_partial_compound_fact():
    m=importlib.import_module('tools.data.verify_train432_eval_pool_reviews')
    pool,receipts=_case()
    receipts[0]['supported_fact_indices']=[0]
    result=m.verify([pool],[receipts])
    assert not result['passed'] and any('all_support_missing_fact' in e for e in result['errors'])
    receipts[0]['verdict']='SUPPORTS_PARTIAL'
    receipts[0]['supported_fact_indices']=[0,1]
    result=m.verify([pool],[receipts])
    assert result['passed']
