"""Repairs bind added context to real source bytes and never silently promote a mislocated appendix."""
import importlib
import pytest


def test_source_witness_requires_unique_exact_quote(tmp_path):
    m=importlib.import_module('tools.data.repair_train432_semantics')
    p=tmp_path/'source.md';p.write_text('Heading\nActual rule',encoding='utf8')
    w=m.source_witness(p,'Actual rule')
    assert p.read_bytes().decode('utf8')[w['char_start']:w['char_end']]=='Actual rule'
    with pytest.raises(ValueError,match='source_quote_not_unique'):m.source_witness(p,'invented rule')


def test_condition_and_actor_fixes_are_explicit_and_survey_case_stays_held():
    m=importlib.import_module('tools.data.repair_train432_semantics')
    assert 'A>4' in m.REPAIRS['wave-b-06']['query']
    assert 'Sở Xây dựng' in m.REPAIRS['wave8b-002']['query']
    assert 'Cơ sở đào tạo' in m.REPAIRS['wave8b-011']['query']
    assert 'không kể chỗ' in m.REPAIRS['wave8b-037']['fact']
    assert 'next50-026' in m.QUARANTINE
    assert 'next50-026' not in m.REPAIRS


def test_repaired_service_scope_keeps_specialized_machinery_included():
    m=importlib.import_module('tools.data.repair_train432_semantics')
    text=m.REPAIRS['all33-r26-023']['fact']
    assert '(không bao gồm xe mô tô, xe gắn máy)' in text
    assert '; và xe máy chuyên dùng' in text
