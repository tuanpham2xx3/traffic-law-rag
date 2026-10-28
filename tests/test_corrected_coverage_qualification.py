import json
from pathlib import Path
import pytest
from tools.data.run_corrected_coverage_qualification import valid_extraction, valid_judgment, assemble, verify_activation


def atom():
    return {'fact':'Có quy định cụ thể.','quote':'quy định','coverage':'new','covered_by':[],
        'topic':'traffic_rules','intent':'hỏi quy định','subject':'người lái','vehicle':'ô tô',
        'conditions':'điều kiện cụ thể','exceptions':'none','risk':'normal','reason':'nội dung mới'}


def extract():
    return {'id':'s','source_complete':True,'needs_external_context':False,'reason':'đủ căn cứ',
        'more_atoms_possible':False,'atoms':[atom()]}


def verdict():
    return {'id':'s','source_complete':True,'needs_external_context':False,'reason':'đủ căn cứ',
        'atoms':[{'index':0,'accepted':True,'coverage':'new','covered_by':[],'reason':'đã đối chiếu'}]}


def packet():
    return {'id':'s','source_group':'g','doc_id':'D','visible_passage':'quy định','existing_questions':[],
        'source_revision_sha256':'revision','passage_truncated':False,'source_locator':{}}


def test_strict_boolean_and_quote_gate():
    p=packet();ex=extract();assert valid_extraction(ex,p)
    assert not valid_extraction({**ex,'source_complete':'true'},p)
    assert not valid_extraction({**ex,'atoms':[{**atom(),'quote':'absent'}]},p)


def test_unknown_existing_question_and_boolean_index_rejected():
    p=packet();ex=extract()
    assert not valid_extraction({**ex,'atoms':[{**atom(),'coverage':'covered','covered_by':['unknown']}]},p)
    v=verdict();assert valid_judgment(v,p,ex)
    assert not valid_judgment({**v,'atoms':[{**v['atoms'][0],'index':False}]},p,ex)


def test_partial_source_cannot_export_qualified():
    p=packet();ex={**extract(),'source_complete':False};v=verdict()
    state={'records':{'s':{'extract_attempts':{'0':{'valid':True,'response':ex,'provenance':{},'raw_sha256':'x'}},
        'judge_attempts':{'0':{'valid':True,'response':v,'provenance':{},'raw_sha256':'y'}}}}}
    atoms,dispositions=assemble([p],state)
    assert len(atoms)==1 and atoms[0]['qualified'] is False


def test_uncertain_is_not_new_qualified():
    p=packet();ex=extract();v=verdict();v['atoms'][0].update(coverage='uncertain',accepted=True)
    state={'records':{'s':{'extract_attempts':{'0':{'valid':True,'response':ex,'provenance':{},'raw_sha256':'x'}},
        'judge_attempts':{'0':{'valid':True,'response':v,'provenance':{},'raw_sha256':'y'}}}}}
    atoms,_=assemble([p],state)
    assert atoms[0]['coverage']=='uncertain' and atoms[0]['qualified'] is False


def test_planning_packets_cannot_activate(tmp_path):
    (tmp_path/'summary.json').write_text('{"gate":"PLANNING_ONLY_NOT_ALLOCATED","execution_allowed":false}',encoding='utf-8')
    with pytest.raises(ValueError,match='planning_or_unprepared'):verify_activation(tmp_path)


def test_missing_activation_never_creates_receipt(tmp_path):
    (tmp_path/'summary.json').write_text('{"gate":"PREPARED_FRESH_QUALIFICATION_ONLY","execution_allowed":true}',encoding='utf-8')
    with pytest.raises(FileNotFoundError):verify_activation(tmp_path)
    assert not (tmp_path/'raw').exists()
