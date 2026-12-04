"""Review preparation must expose original evidence without granting approval."""
import importlib


def test_packet_preserves_facts_and_implicit_legacy_positive():
    m=importlib.import_module('tools.data.build_train432_positive_review')
    p={'id':'p','passage':'Supported evidence','source_sha256':'text-hash'}
    q={'id':'q','query':'Question','positive':p,'required_facts':[{'fact':'Fact','quote':'evidence'}],
       'canonical_family':'DOC::dieu_1','candidates':[p,{'label':'negative','candidate_passage_visible':'Other'}]}
    packet=m.make_packet(q)
    assert packet['positive_passage']=='Supported evidence'
    assert packet['required_facts']==q['required_facts']
    assert packet['candidates'][0]['proposed_label']=='positive'
    assert packet['candidates'][1]['visible_passage']=='Other'
    assert packet['review_status']=='PENDING_CONTENT_REVIEW'
    assert packet['source_identity']['canonical_family']=='DOC::dieu_1'


def test_missing_positive_or_ambiguous_identity_is_a_hold():
    m=importlib.import_module('tools.data.build_train432_positive_review')
    packet=m.make_packet({'id':'q','query':'Q','required_facts':[],'candidates':[]})
    assert 'missing_positive_passage' in packet['preparation_holds']
    assert 'missing_required_facts' in packet['preparation_holds']
    assert packet['review_status']!='PASS'


def test_review_digest_changes_when_question_fact_or_passage_changes():
    m=importlib.import_module('tools.data.build_train432_positive_review')
    q={'id':'q','query':'Q','required_facts':['F'],'positive_passage':'P','candidates':[]}
    a=m.make_packet(q)
    for key in ('query','positive_passage','required_facts'):
        b=dict(q);b[key]=['changed'] if key=='required_facts' else 'changed'
        assert m.make_packet(b)['record_sha256']!=a['record_sha256']
