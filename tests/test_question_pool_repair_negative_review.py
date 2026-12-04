import pytest
from tools.data.question_pool_repair_negative_review import project,strict_negative

def job():
    return {'id':'q::n','query_id':'q','query':'Q','required_facts':['F'],'fact_revision_sha256':'f','positive_repair_sha256':'p','candidate_source':{'chunk_id':'D::dieu_1','canonical_family':'D::dieu_1','split':'train','passage':'P'},'candidate_passage_visible':'P','candidate_visible_sha256':'x','pair_tokens':5,'query_complete':True,'tokenizer_sha256':'t'}

def test_partial_and_boolean_indices_never_negative():
    p={'id':'q','required_facts':['fact']}
    v={'id':'q','support':'partial','supported_fact_indices':[0],'uncertain':False,'needs_external_context':False,'reason':'partly supported'}
    assert not strict_negative(p,v)['verified_negative']
    v.update(support='none',supported_fact_indices=[False])
    assert not strict_negative(p,v)['schema_valid']

def test_projection_has_no_token_arrays_and_retains_fact_revision():
    p=project(job());assert p['fact_revision_sha256']=='f' and p['required_facts']==['F']
    assert 'pair_token_ids' not in p
