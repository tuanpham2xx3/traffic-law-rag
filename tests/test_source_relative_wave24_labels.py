import pytest
from tools.data.source_relative_wave24_labels import atomic_facts, validate_draft_negative


def test_atomic_revision_splits_only_composite_facts():
    source='cá nhân chụp ảnh trực tiếp tại nơi tiếp nhận hồ sơ và phải hoàn thành nghĩa vụ nộp lệ phí khi được tiếp nhận hồ sơ'
    facts=atomic_facts(9,[{'fact':source,'quote':source}],source)
    assert len(facts)==2
    assert all(f['quote'] in source for f in facts)


def test_negative_support_booleans_cannot_be_integer_zero():
    c={'label':'negative','verified':True,'uncertain':False,'supported_fact_indexes':[],
       'facts_supported':[0],'fact_strings':['f'],'fact_revision_sha256':'h',
       'candidate_passage_visible':'other','pair_tokens':10,'reason':'different',
       'per_fact_reasons':[{'fact':'f','reason':'different'}]}
    with pytest.raises(ValueError,match='boolean'):
        validate_draft_negative(c,[{'fact':'f','quote':'quote'}],'h')
