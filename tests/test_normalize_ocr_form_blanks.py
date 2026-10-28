import hashlib

import pytest

from tools.data.normalize_ocr_form_blanks import PLACEHOLDER, apply_registry, classify_runs


def sha(text):return hashlib.sha256(text.encode()).hexdigest()


def fixture(tmp_path,text):
    proof=tmp_path/'review.md';proof.write_text('Source-image checked form boundary and blank field.',encoding='utf-8')
    docs={'D':[dict(doc_id='D',page=1,text=text,raw_text=text,source_sha256='a'*64,inputs={})]}
    region=dict(doc_id='D',page=1,source_sha256='a'*64,draft_text_sha256=sha(text),start=0,end=len(text),edits=[])
    form=dict(form_id='D-form-1',source_review=dict(reviewer='Codex',reason='Image confirms actual form',evidence_path=str(proof),evidence_sha256=sha(proof.read_text())),regions=[region])
    return docs,dict(schema_version='ocr-form-span-registry-v1',forms=[form]),region


def test_classifier_preserves_legal_ellipsis_table_and_separator():
    text='Các loại taxi...);\n| ... | |\n----------------\nTên: ........\n'
    rows=classify_runs(text,dict(form=True))
    assert [r['classification'] for r in rows]==['literal_list_ellipsis_preserve','table_ellipsis_preserve_or_source_review','separator_preserve','possible_blank_fill_needs_source_registry']
    assert all(r['authorized'] is False for r in rows)
    assert classify_runs('Điều 1. ...\n',{})[0]['classification']=='outside_form_cues_preserve'


def test_exact_source_reviewed_blank_only_keeps_words_numbers_and_parent(tmp_path):
    text='Tên: ........\nSố (3): 12 kg\n'+PLACEHOLDER+'\n'
    docs,registry,region=fixture(tmp_path,text)
    start=text.index('........');region['edits']=[dict(start=start,end=start+8,original='........',replacement='',kind='blank_fill')]
    updated,pins=apply_registry(docs,registry)
    assert updated['D'][0]['text']=='Tên: \nSố (3): 12 kg\n'+PLACEHOLDER+'\n'
    assert docs['D'][0]['text']==text and pins
    assert updated['D'][0]['train_admitted']==0


def test_multiple_forms_on_one_page_not_deduped(tmp_path):
    text=PLACEHOLDER+'\nA\n'+PLACEHOLDER+'\nB\n'
    docs,registry,region=fixture(tmp_path,text)
    boundary=text.index(PLACEHOLDER,len(PLACEHOLDER))
    region['end']=boundary
    second=dict(registry['forms'][0],form_id='D-form-2',regions=[dict(region,start=boundary,end=len(text))])
    registry['forms'].append(second)
    updated,_=apply_registry(docs,registry)
    assert updated['D'][0]['text'].count(PLACEHOLDER)==2


def test_continuation_one_placeholder_for_actual_form(tmp_path):
    text='Mẫu A\n'+PLACEHOLDER+'\n'
    docs,registry,region=fixture(tmp_path,text)
    next_text='Hướng dẫn: giữ đủ 02 trục, kg.\n'
    docs['D'].append(dict(docs['D'][0],page=2,text=next_text,raw_text=next_text))
    registry['forms'][0]['regions'].append(dict(region,page=2,draft_text_sha256=sha(next_text),start=0,end=len(next_text)))
    updated,_=apply_registry(docs,registry)
    assert updated['D'][1]['text']==next_text


@pytest.mark.parametrize('change',['source','draft','span','word','duplicate','no_proof'])
def test_ambiguous_or_wrong_registry_rejected(tmp_path,change):
    text='Tên: ........\n'+PLACEHOLDER+'\n'
    docs,registry,region=fixture(tmp_path,text)
    start=text.index('........');region['edits']=[dict(start=start,end=start+8,original='........',replacement='',kind='blank_fill')]
    if change=='source':region['source_sha256']='b'*64
    elif change=='draft':region['draft_text_sha256']='b'*64
    elif change=='span':region['edits'][0]['original']='...'
    elif change=='word':region['edits'][0].update(start=0,end=3,original='Tên')
    elif change=='duplicate':docs['D'][0]['text']+=PLACEHOLDER;region['end']=len(docs['D'][0]['text']);region['draft_text_sha256']=sha(docs['D'][0]['text'])
    elif change=='no_proof':registry['forms'][0]['source_review']['evidence_sha256']='b'*64
    with pytest.raises(ValueError):apply_registry(docs,registry)
