import json

import pytest

from traffic_corpus.ingestion.line_ocr_review import make_packet, prompt_for_packet, validate_line_review


def packet():
    return make_packet('doc', 2, 'first\r\nĐiều 12\nlast', b'png', 'a' * 64)


def test_legacy_prompt_packets_remain_valid_after_prompt_revision():
    p=make_packet('doc',2,'first\r\nĐiều 12\nlast',b'png','a'*64,prompt_version='ocr-line-review-vi-v1')
    assert validate_line_review(response(p),p)['packet_id']==p['packet_id']


def test_new_prompt_removes_signature_noise_without_rewriting_law():
    p=packet()
    prompt=prompt_for_packet(p)
    assert p['prompt_version']=='ocr-line-review-vi-v2'
    assert 'Không tạo lại metadata' in prompt
    assert 'giá trị số' in prompt


def test_empty_replacement_deletes_whole_line_without_merging_neighbors():
    p=packet(); r=response(p)
    r['issues']=[dict(start_line=2,end_line=2,replacement='',confidence=.99)]
    result=validate_line_review(r,p)
    issue=result['issues'][0]
    output=p['text'][:issue['start']]+issue['suggestion']+p['text'][issue['end']:]
    assert output=='first\r\nlast'
    assert result['validation_revision']=='ocr-line-validation-v2'


def test_nonempty_missing_terminator_still_cannot_merge_next_line():
    p=packet(); r=response(p)
    r['issues']=[dict(start_line=2,end_line=2,replacement='changed',confidence=.99)]
    with pytest.raises(ValueError,match='line boundary'):
        validate_line_review(r,p)


def response(p, **changes):
    return dict(packet_id=p['packet_id'], doc_id='doc', page=2, verdict='issues_found',
                issues=[dict(start_line=2, end_line=3, replacement='Điều 13\ncuối', confidence=.99)], **changes)


def test_exact_multiline_span_and_manual_provenance():
    p = packet()
    json.dumps(p)
    result = validate_line_review(response(p), p)
    issue = result['issues'][0]
    assert issue['original'] == 'Điều 12\nlast'
    assert (issue['start'], issue['end']) == (7, len(p['text']))
    assert issue['left_context'] == 'first\r\n'
    assert issue['right_context'] == ''
    assert issue['original_derivation'] == 'packet_line_range'
    assert issue['protected_change'] is True
    assert result['manual_review_required'] is True and result['train_admitted'] == 0
    assert p == packet()
    assert 'dữ liệu' in prompt_for_packet(p)


@pytest.mark.parametrize('field,value', [('packet_id','bad'),('page',True),('page',3),('doc_id',3),('doc_id','other')])
def test_identity(field, value):
    p = packet(); r = response(p); r[field] = value
    with pytest.raises(ValueError): validate_line_review(r, p)


@pytest.mark.parametrize('start,end', [(True,2),(1,False),(0,2),(2,4),(3,2),(1.0,2)])
def test_invalid_ranges(start, end):
    p = packet(); r = response(p); r['issues'][0].update(start_line=start,end_line=end)
    with pytest.raises(ValueError): validate_line_review(r,p)


def test_overlaps():
    p = packet(); r = response(p); r['issues'] *= 2
    with pytest.raises(ValueError): validate_line_review(r,p)


@pytest.mark.parametrize('field,value', [('text','changed'),('image_png_base64','eA=='),('source_pdf_sha256','b'*64),('text_sha256','0'*64),('lines',[])])
def test_mutated_packet(field,value):
    p = packet(); r = response(p); p[field] = value
    with pytest.raises(ValueError): validate_line_review(r,p)


@pytest.mark.parametrize('confidence', [True, '0.9', float('nan'),float('inf'),-1,2])
def test_confidence(confidence):
    p=packet(); r=response(p); r['issues'][0]['confidence']=confidence
    with pytest.raises(ValueError): validate_line_review(r,p)


def test_verdict_and_replacement_boundary():
    p=packet(); r=response(p); r['verdict']='clean'
    with pytest.raises(ValueError): validate_line_review(r,p)
    r=response(p); r['issues']=[]
    with pytest.raises(ValueError): validate_line_review(r,p)
    r['verdict']='uncertain'
    assert validate_line_review(r,p)['manual_review_required']
    r=response(p); r['issues'][0].update(end_line=2,replacement='Điều 12')
    with pytest.raises(ValueError): validate_line_review(r,p)
    r['issues'][0]['replacement']='Điều 12\n'
    assert not validate_line_review(r,p)['issues'][0]['protected_change']
    r['issues'][0]['replacement']=None
    with pytest.raises(ValueError): validate_line_review(r,p)


@pytest.mark.parametrize('sha', ['', 'x'*64, 'a'*63, True])
def test_pdf_hash_required(sha):
    with pytest.raises(ValueError): make_packet('doc',2,'text',b'png',sha)
