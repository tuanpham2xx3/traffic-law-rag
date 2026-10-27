from pathlib import Path
import pytest

from tools.data.review_source_revision_semantics import build_neighbor_jobs, initial_hard_jobs


def positive(qid, query, group='g'):
    return {'id':qid,'query':query,'required_facts':[{'fact':'fact','quote':'fact'}],
            'source_group':group,'passage':'fact'}


class DummyTokenizer:
    def no_padding(self):pass
    def enable_truncation(self,**kwargs):pass
    def encode(self,q,p):
        class Encoding:
            ids=[1];sequence_ids=[1];offsets=[(0,len(p))]
        return Encoding()


def test_neighbors_do_not_compare_a_query_to_old_self_baseline():
    ps=[positive('a','phat vuot den do'),positive('b','quen giay phep','h')]
    jobs=build_neighbor_jobs(ps,[],DummyTokenizer())
    assert jobs
    for j in jobs.values():
        left,right=j['packet']['left'],j['packet']['right']
        assert left['original_id']!=right['original_id']
        assert left['kind']==right['kind']=='new'


def test_gold_is_only_question_neighbor_and_never_negative():
    ps=[positive('a','phat vuot den do')]
    jobs=build_neighbor_jobs(ps,[{'id':'gold1','question':'vuot den do phat sao'}],DummyTokenizer())
    packets=[j['packet'] for j in jobs.values()]
    assert len(packets)==1
    right=next(packets[0][k] for k in ('left','right') if packets[0][k]['kind']=='gold')
    assert right['source_visible'] is None
    assert right['query']=='vuot den do phat sao'


def test_hard_stage_starts_with_two_verified_none_candidates():
    p=positive('a','q')
    from tools.data.coverage_campaign import digest
    ns=[{'id':f'n{i}','query_id':'a','query':'q','fact_revision_sha256':digest(p['required_facts']),
         'verified_negative':True,'lexical_score':i,'mining_kind':'hard_diagnostic',
         'candidate_chunk_id':f'c{i}','candidate_passage_visible':'other','candidate_doc_id':'D'} for i in range(3)]
    jobs=initial_hard_jobs([p],ns)
    assert len(jobs)==2
    assert {j['packet']['negative_id'] for j in jobs.values()}=={'n1','n2'}


def test_unverified_pair_never_initial_hard_proof():
    p=positive('a','q')
    jobs=initial_hard_jobs([p],[{'id':'n','query_id':'a','verified_negative':False}])
    assert jobs=={}


def test_negative_schema_rejects_string_false_and_boolean_index():
    from tools.data.review_source_revision_semantics import valid_negative_schema
    j={'id':'n','required_facts':['f']}
    v={'id':'n','support':'none','supported_fact_indices':[],'uncertain':False,'needs_external_context':False,'reason':'unrelated'}
    assert valid_negative_schema(v,j)
    assert not valid_negative_schema({**v,'uncertain':'false'},j)
    assert not valid_negative_schema({**v,'supported_fact_indices':[False]},j)
