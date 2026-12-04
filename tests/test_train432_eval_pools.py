import importlib


def test_retrieval_miss_is_preserved_without_positive_injection():
    m=importlib.import_module('tools.data.build_train432_eval_pools')
    case={'id':'q','evidence_scope_ids':['wanted']}
    pool=[{'chunk_id':str(i),'scope_id':'other'} for i in range(50)]
    result=m.pool_case(case,pool)
    assert result['candidate_retrieval_hit'] is False
    assert result['candidate_count']==50
    assert result['retrieved_evidence_scope_ids']==[]
    assert all(c['label_status']=='PENDING_RELEVANCE_REVIEW' for c in result['candidates'])


def test_more_than_one_required_scope_needs_all_hit():
    m=importlib.import_module('tools.data.build_train432_eval_pools')
    result=m.pool_case({'id':'q','evidence_scope_ids':['a','b']},[
        {'chunk_id':'a1','scope_id':'a'},{'chunk_id':'x','scope_id':'x'}])
    assert result['candidate_any_evidence_hit'] and not result['candidate_retrieval_hit']


def test_scoring_never_defaults_unreviewed_candidate_to_negative():
    m=importlib.import_module('tools.data.build_train432_eval_pools')
    r=m.pool_case({'id':'q','evidence_scope_ids':['a']},[{'chunk_id':'x','scope_id':'a'}])
    assert 'relevance_label' not in r['candidates'][0]


def test_authored_evidence_adapts_validation_and_test_schemas():
    m=importlib.import_module('tools.data.build_train432_eval_pools')
    row={'scope_id':'s','visible_passage':'source text'}
    assert m.authored_evidence({'id':'v','split':'validation','positive_evidence':[row]}) == [row]
    assert m.authored_evidence({'id':'t','split':'test','evidence':[row]}) == [row]


def test_authored_evidence_rejects_missing_or_incomplete_rows():
    import pytest
    m=importlib.import_module('tools.data.build_train432_eval_pools')
    with pytest.raises(ValueError,match='missing authored evidence'):
        m.authored_evidence({'id':'v','split':'validation'})
    with pytest.raises(ValueError,match='incomplete authored evidence'):
        m.authored_evidence({'id':'t','split':'test','evidence':[{'scope_id':'s'}]})
