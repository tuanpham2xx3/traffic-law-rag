import pytest
from hashlib import sha256
from tools.data.question_pool_current_admission import validate_independent_wave_audit, ready_row


def h(value):
    return sha256(value.encode("utf-8")).hexdigest()

def test_silver_needs_real_current_independent_sample_not_boolean():
    entry={'id':'n','packet_sha256':h('packet')}
    audit={'reviewer':'Codex /root/check','results_sha256':h('results'),'reviews':[{'id':'n','packet_sha256':h('packet'),'verified_negative':True,'reason':'Concrete zero-fact contrast.'}]}
    assert validate_independent_wave_audit([entry],audit,h('results'),minimum=1)
    audit['reviews'][0]['packet_sha256']='stale'
    with pytest.raises(ValueError):validate_independent_wave_audit([entry],audit,h('results'),minimum=1)

def test_silver_false_accept_or_stringboolean_cannot_admit():
    for value in [False,'true']:
        audit={'reviewer':'Codex /root/check','results_sha256':h('r'),'reviews':[{'id':'n','packet_sha256':h('packet'),'verified_negative':value,'reason':'contrast'}]}
        with pytest.raises(ValueError):validate_independent_wave_audit([{'id':'n','packet_sha256':h('packet')}],audit,h('r'),minimum=1)

def test_two_content_distinct_current_negatives_required():
    positive={'id':'q','fact_revision_sha256':h('facts'),'query_complete':True,'pair_tokens':100}
    source={'protected':False,'source_group':'g-pos','canonical_family':'F-pos'}
    neg_a={'fact_revision_sha256':h('facts'),'visible_sha':h('visible-a'),'pair_tokens':100,'verified_negative':True,'candidate_id':'candidate-a','source':{'protected':False,'source_group':'g-a','canonical_family':'F-a'}}
    neg_b={'fact_revision_sha256':h('facts'),'visible_sha':h('visible-b'),'pair_tokens':101,'verified_negative':True,'candidate_id':'candidate-b','source':{'protected':False,'source_group':'g-b','canonical_family':'F-b'}}
    negatives=[neg_a,neg_a]
    assert ready_row(positive,source,negatives)['ready'] is False
    negatives=[neg_a,neg_b]
    assert ready_row(positive,source,negatives)['ready'] is True
    negatives[1]['fact_revision_sha256']=h('stale facts')
    assert ready_row(positive,source,negatives)['ready'] is False

def test_protected_positive_or_negative_blocked():
    p={'id':'q','fact_revision_sha256':h('facts'),'query_complete':True,'pair_tokens':100}
    s={'protected':True,'source_group':'g','canonical_family':'F'}
    assert not ready_row(p,s,[])['ready']


def test_negative_from_positive_group_or_family_is_not_independent():
    p={'id':'q','fact_revision_sha256':h('facts'),'query_complete':True,'pair_tokens':100}
    pos={'protected':False,'source_group':'g-pos','canonical_family':'F-pos'}
    def negative(candidate_id, group, family, visible):
        return {'fact_revision_sha256':h('facts'),'visible_sha':h(visible),'pair_tokens':90,
                'verified_negative':True,'candidate_id':candidate_id,
                'source':{'protected':False,'source_group':group,'canonical_family':family}}
    assert not ready_row(p,pos,[negative('a','g-pos','F-a','a'),negative('b','g-b','F-b','b')])['ready']
    assert not ready_row(p,pos,[negative('a','g-a','F-pos','a'),negative('b','g-b','F-b','b')])['ready']


def test_bad_hashes_and_boolean_token_count_fail_closed():
    p={'id':'q','fact_revision_sha256':'f','query_complete':True,'pair_tokens':True}
    s={'protected':False,'source_group':'g-pos','canonical_family':'F-pos'}
    assert not ready_row(p,s,[])['ready']
