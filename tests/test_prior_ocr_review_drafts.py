import base64
import json

import fitz
import pytest

from tools.data import build_prior_ocr_review_drafts as mod
from traffic_corpus.ingestion.gemini_ocr_review import NineRouterOcrReviewer, ReviewerConfig
from traffic_corpus.ingestion.line_ocr_review import make_packet


def write(path, data):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(data),encoding='utf-8')


@pytest.fixture
def mixed(tmp_path,monkeypatch):
    base=tmp_path/'input'; doc='D'; image=b'image'
    pdf=base/'S1-discovery-v6/raw/src/source.pdf'; pdf.parent.mkdir(parents=True)
    with fitz.open() as d:
        d.new_page(); d.new_page(); d.save(pdf)
    raws=[]
    for page in [1,2]:
        path=base/f'prepared/{page:04d}.json'
        write(path,dict(doc_id=doc,page=page,text='Mẫu bảng 12\n',method='ocr'))
        raws.append(path)
    key=NineRouterOcrReviewer(ReviewerConfig(model='ag/gemini-3.8-flash-low',expected_response_model='gemini-3.8-flash-n'))._cache_key(
        doc_id=doc,page=1,text='Mẫu bảng 12\n',extract_method='ocr',image_png=image)
    review=dict(doc_id=doc,page=1,verdict='issues_found',review_mode='image_and_text',extract_method='ocr',cache_hit=True,
                requested_model='ag/gemini-3.8-flash-low',actual_model='gemini-3.8-flash-n',cache_key=key,
                issues=[dict(type='number_or_unit',original='12',suggestion='13',left_context='Mẫu bảng ',right_context='\n',confidence=.99,reason='image',source_support='page_image')])
    p=base/'review-wave-v2/D/gemini_reviews.jsonl'; p.parent.mkdir(parents=True)
    p.write_text(json.dumps(review)+'\n',encoding='utf-8')
    packet=make_packet(doc,2,'Mẫu bảng 12\n',image,mod.digest(pdf),prompt_version='ocr-line-review-vi-v1')
    folder=base/'review-wave-v3-line-binding/D/p0002'
    write(folder/'source-packet.json',packet)
    write(folder/'attempt-1.response.json',dict(model='gemini-3.8-flash-n',choices=[dict(message=dict(content=json.dumps(
        dict(packet_id=packet['packet_id'],doc_id=doc,page=2,verdict='issues_found',issues=[dict(start_line=1,end_line=1,replacement='Mẫu bảng 14\n',confidence=.99)]))))]))
    job=dict(doc_id=doc,pages=2,source_sha256=mod.digest(pdf),failed_pages=[2],prepared_inputs={str(p):mod.digest(p) for p in raws})
    monkeypatch.setattr(mod,'_page_png',lambda *a,**k:image)
    return base,job,{'D':('src','source.pdf')},review,raws,pdf


def test_cache_without_raw_stays_blocked_and_unapplied(mixed):
    base,job,specs,review,raws,pdf=mixed
    rows=mod.prepare_document(base,job,specs,{})
    assert rows[0]['status']=='blocked_legacy_provenance'
    assert rows[0]['text']==rows[0]['raw_text']=='Mẫu bảng 12\n'
    assert rows[0]['response_path'] is None
    assert rows[0]['unresolved']>0
    assert rows[1]['text']=='Mẫu bảng 14\n'
    assert rows[1]['provenance']=='line_raw_response'
    assert rows[1]['issues'][0]['source_support']=='packet_line_range'
    assert all(r['manual_review_required'] is True and r['train_admitted']==0 and r['image_confirmed'] is False for r in rows)


def test_raw_backed_legacy_revalidated_and_applied(mixed):
    base,job,specs,review,raws,pdf=mixed
    path=base/'review-wave-v2/receipts/test.response.json'
    parsed={k:review[k] for k in ['doc_id','page','verdict','issues']}
    write(path,dict(model='gemini-3.8-flash-n',choices=[dict(message=dict(content=json.dumps(parsed)))]))
    prompt=NineRouterOcrReviewer._prompt(doc_id='D',page=1,text='Mẫu bảng 12\n',extract_method='ocr',deterministic_findings=[])
    write(path.with_name('test.packet.json'),dict(model=review['requested_model'],messages=[dict(content=[
        dict(type='text',text=prompt),dict(type='image_url',image_url=dict(url='data:image/png;base64,'+base64.b64encode(b'image').decode('ascii')))])]))
    rows=mod.prepare_document(base,job,specs,mod.receipt_index(path.parent))
    assert rows[0]['provenance']=='legacy_raw_response'
    assert rows[0]['text']=='Mẫu bảng 13\n'
    assert rows[0]['issues'][0]['numeric_change'] is True
    assert str(path.resolve()) in rows[0]['inputs']


@pytest.mark.parametrize('failure',['pdf','raw','coverage','packet'])
def test_source_identity_and_mixed_completeness_rejected(mixed,failure):
    base,job,specs,review,raws,pdf=mixed
    if failure=='pdf': pdf.write_bytes(b'changed')
    elif failure=='raw': raws[0].write_bytes(b'changed')
    elif failure=='coverage': job['failed_pages']=[]
    else:
        p=base/'review-wave-v3-line-binding/D/p0002/source-packet.json';d=mod.read(p);d['text']='changed';write(p,d)
    with pytest.raises(ValueError): mod.prepare_document(base,job,specs,{})


def test_create_only_guard_before_input_read(tmp_path):
    base=tmp_path/'base';base.mkdir()
    with pytest.raises(ValueError): mod.build_drafts(base,base)
    existing=tmp_path/'existing';existing.mkdir()
    with pytest.raises(ValueError): mod.build_drafts(base,existing)


def test_missing_noncache_receipt_is_not_disguised_as_cache(mixed):
    base,job,specs,review,raws,pdf=mixed
    review['cache_hit']=False
    path=base/'review-wave-v2/D/gemini_reviews.jsonl'
    path.write_text(json.dumps(review)+'\n',encoding='utf-8')
    with pytest.raises(ValueError,match='no matching raw receipt'):
        mod.prepare_document(base,job,specs,{})


def test_selection_pins_sources_and_is_create_only(mixed,tmp_path,monkeypatch):
    base,job,specs,review,raws,pdf=mixed
    monkeypatch.setattr(mod,'JOBS',[('short','D','src','source.pdf')])
    write(base/'review-wave-v2/checkpoint.json',dict(jobs=[job]))
    write(base/'review-wave-v2/D/run_manifest.json',dict(documents=[]))
    write(base/'S1-discovery-v6/source-ledger.json',dict(sources=[dict(source_id='src',attachments=[dict(
        relative_path='raw/src/source.pdf',sha256=mod.digest(pdf))])]))
    path=tmp_path/'selection.json'
    result=mod.build_revalidation_selection(base,path,expected_pages=2,expected_missing=1,expected_doc='D')
    assert result['pages']==1 and result['tasks'][0]['page']==1
    assert result['tasks'][0]['raw_sha256']==job['prepared_inputs'][str(raws[0])]
    assert result['train_admitted']==0 and result['manual_review_required'] is True
    with pytest.raises(FileExistsError):mod.build_revalidation_selection(base,path)


def test_selection_does_not_trust_cache_hit_when_raw_receipt_exists(mixed,tmp_path,monkeypatch):
    base,job,specs,review,raws,pdf=mixed
    monkeypatch.setattr(mod,'JOBS',[('short','D','src','source.pdf')])
    write(base/'review-wave-v2/checkpoint.json',dict(jobs=[job]))
    write(base/'review-wave-v2/D/run_manifest.json',dict(documents=[]))
    write(base/'S1-discovery-v6/source-ledger.json',dict(sources=[dict(source_id='src',attachments=[dict(
        relative_path='raw/src/source.pdf',sha256=mod.digest(pdf))])]))
    path=base/'review-wave-v2/receipts/test.response.json'
    parsed={k:review[k] for k in ['doc_id','page','verdict','issues']}
    write(path,dict(model='gemini-3.8-flash-n',choices=[dict(message=dict(content=json.dumps(parsed)))]))
    prompt=NineRouterOcrReviewer._prompt(doc_id='D',page=1,text='Mẫu bảng 12\n',extract_method='ocr',deterministic_findings=[])
    write(path.with_name('test.packet.json'),dict(model=review['requested_model'],messages=[dict(content=[
        dict(type='text',text=prompt),dict(type='image_url',image_url=dict(url='data:image/png;base64,'+base64.b64encode(b'image').decode('ascii')))])]))
    result=mod.build_revalidation_selection(base,tmp_path/'selection.json',expected_pages=2,expected_missing=0,expected_doc='D')
    assert result['tasks']==[]


def test_selection_missing_noncache_raw_fails_before_export(mixed,tmp_path,monkeypatch):
    base,job,specs,review,raws,pdf=mixed
    monkeypatch.setattr(mod,'JOBS',[('short','D','src','source.pdf')])
    write(base/'review-wave-v2/checkpoint.json',dict(jobs=[job]))
    write(base/'S1-discovery-v6/source-ledger.json',dict(sources=[]))
    review['cache_hit']=False
    (base/'review-wave-v2/D/gemini_reviews.jsonl').write_text(json.dumps(review)+'\n',encoding='utf-8')
    out=tmp_path/'selection.json'
    with pytest.raises(ValueError,match='no matching raw receipt'):
        mod.build_revalidation_selection(base,out,expected_pages=2,expected_missing=1,expected_doc='D')
    assert not out.exists()


def test_cli_prints_compact_summary_only(monkeypatch,capsys,tmp_path):
    import sys
    monkeypatch.setattr(sys,'argv',['draft','--base',str(tmp_path/'base'),'--output',str(tmp_path/'out')])
    monkeypatch.setattr(mod,'build_drafts',lambda *a:dict(gate='BLOCKED',pages=211,documents=3,
        cache_only_pages=[{}]*37,train_admitted=0,inputs={'large':'not printed'}))
    mod.main()
    result=json.loads(capsys.readouterr().out)
    assert result['cache_only_pages']==37 and 'inputs' not in result
