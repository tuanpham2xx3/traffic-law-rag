import copy
import json
from pathlib import Path

import pytest

from tools.data.run_proposition_review import select_pilot, validate_author, validate_judge, pilot_passes, verify_split


def packet(family='D::dieu_1'):
    return {'family':family,'sources':[{'chunk_id':family+'::1','text':'Người lái xe phải đủ tuổi và có giấy phép còn hiệu lực.',
        'heading_chain':['Điều 1. Người lái xe'],'page_start':1,'page_end':1}]}


def proposal():
    return {'propositions':[{'id':'p1','family':'D::dieu_1','fact':'Người lái xe phải đủ tuổi và có giấy phép còn hiệu lực.',
        'actor':'Người lái xe','action':'lái xe','conditions':['đủ tuổi','giấy phép còn hiệu lực'],
        'exceptions':[],'outcome':'được lái xe','topic':'traffic_rules','intent':'conditions',
        'validity_status':'source_relative','supports':[{'chunk_id':'D::dieu_1::1',
        'quote':'Người lái xe phải đủ tuổi và có giấy phép còn hiệu lực.'}]}]}


def reviews():
    return {'reviews':[{'id':'p1','supported':True,'scope_complete':True,'distinct':True,
        'topic_supported':True,'wrong_source':False,'reasons':['Both cumulative requirements occur in the quote.']}]}


def test_author_exact_source_and_schema_are_required():
    assert validate_author(proposal(),[packet()]) == []
    bad=proposal();bad['propositions'][0]['supports'][0]['quote']='Giấy phép hết hạn vẫn được lái xe.'
    assert 'quote_not_in_source:p1' in validate_author(bad,[packet()])
    bad=proposal();bad['propositions'][0]['family']='GOLD::dieu_1'
    assert 'family_not_in_packet:p1' in validate_author(bad,[packet()])


def test_optional_answer_is_not_required_and_unverified_validity_is_rejected():
    assert validate_author(proposal(),[packet()]) == []
    bad=proposal();bad['propositions'][0]['validity_status']='current'
    assert 'invalid_validity_status:p1' in validate_author(bad,[packet()])


def test_judge_rejects_string_boolean_missing_duplicate_and_unknown_ids():
    assert validate_judge(reviews(),proposal()['propositions']) == []
    bad=reviews();bad['reviews'][0]['supported']='false'
    assert 'invalid_boolean:p1:supported' in validate_judge(bad,proposal()['propositions'])
    assert 'missing_review_id:p1' in validate_judge({'reviews':[]},proposal()['propositions'])
    bad=reviews();bad['reviews'].append(copy.deepcopy(bad['reviews'][0]))
    assert 'duplicate_review_id:p1' in validate_judge(bad,proposal()['propositions'])


def test_pilot_requires_ninety_percent_and_zero_wrong_source():
    assert pilot_passes(reviews()['reviews'])
    bad=reviews()['reviews'];bad[0]['scope_complete']=False
    assert not pilot_passes(bad)
    bad=reviews()['reviews'];bad[0]['wrong_source']=True
    assert not pilot_passes(bad)


def test_pilot_is_deterministic_and_selects_distinct_source_docs_first():
    packets=[packet('A::dieu_1'),packet('A::dieu_2'),packet('B::dieu_1'),packet('C::dieu_1'),packet('D::dieu_1')]
    selected=select_pilot(packets)
    assert selected==select_pilot(list(reversed(packets)))
    assert len({p['family'].split('::')[0] for p in selected})==4


def test_split_hash_drift_is_rejected_before_decisions_parse(tmp_path):
    folder=tmp_path/'split';folder.mkdir()
    (folder/'manifest.json').write_text(json.dumps({'outputs':{'split-decisions.json':'0'*64},'inputs':{}}),encoding='utf8')
    (folder/'split-decisions.json').write_text('not json',encoding='utf8')
    with pytest.raises(ValueError,match='split_output_hash_mismatch'):
        verify_split(folder)
