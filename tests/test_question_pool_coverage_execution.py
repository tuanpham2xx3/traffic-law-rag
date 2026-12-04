from tools.data.question_pool_coverage_execution import build_packets, bounded_article

def body(i,text):return {'unit_id':i,'text':text,'body_sha256':'x','source_records':[]}

def test_heading_locator_and_body_are_disposed_without_heading_proposition():
    packets,dispositions=build_packets([{'canonical_family':'D::dieu_1','source_units':[body('h','Điều 1. Phạm vi'),body('a','1. Chủ thể phải làm việc A.')]}],limit=100)
    assert len(packets)==1
    assert [b['unit_id'] for b in packets[0]['bodies']]==['a']
    assert any(d['unit_id']=='h' and d['status']=='heading_locator' for d in dispositions)

def test_no_silent_body_truncation():
    packets,dispositions=build_packets([{'canonical_family':'D::dieu_1','source_units':[body('a','a'*110)]}],limit=100)
    assert not packets
    assert dispositions[0]['status']=='blocked_oversize_body'

def test_actual_article_stops_before_distribution_and_appendix():
    text='Điều 28. Hiệu lực\n1. Quy tắc.\nNơi nhận:\nX\nPhụ lục\nNội dung khác'
    start,end=bounded_article(text,28)
    assert text[start:end].strip()=='Điều 28. Hiệu lực\n1. Quy tắc.'

def test_prompt_aliases_are_reversible_without_long_source_ids():
    from tools.data.question_pool_coverage_execution import projection
    packets,_=build_packets([{'canonical_family':'D::dieu_1','source_units':[body('sourcebody:verylong','1. Nội dung A.')]}])
    p=projection(packets[0])
    assert p['bodies'][0]['unit_id']=='b1'
    assert p['bodies'][0]['text']==packets[0]['bodies'][0]['text']

def test_local_body_evidence_is_explicit_and_does_not_mutate_model_response():
    from tools.data.question_pool_coverage_execution import derive_body_quotes
    packet={'bodies':[{'unit_id':'b1','text':'Exact unchanged body'}]}
    raw={'units':[{'id':'p1','source_unit_id':'b1','fact':'Fact'}]}
    derived=derive_body_quotes(packet,raw)
    assert 'quote' not in raw['units'][0]
    assert derived['units'][0]['quote']=='Exact unchanged body'
    assert derived['units'][0]['quote_provenance'].startswith('local_exact')

def test_verifier_rejects_raw_hash_tampering(tmp_path):
    import pytest
    from tools.data.question_pool_coverage_execution import verify_attempt
    raw=tmp_path/'api.json';raw.write_text('{}',encoding='utf-8')
    with pytest.raises(ValueError,match='raw_hash_changed'):
        verify_attempt({}, {'raw':str(raw),'raw_sha256':'stale'})
