import json
from pathlib import Path

import pytest

from tools.data import build_line_review_drafts as mod
from traffic_corpus.ingestion.line_ocr_review import make_packet


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data), encoding='utf-8')


@pytest.fixture
def source(tmp_path, monkeypatch):
    root=tmp_path/'reviews'; folder=root/'D/p0001'
    pdf=tmp_path/'source.pdf'; pdf.write_bytes(b'pdf')
    raw=tmp_path/'raw.json'; write(raw,dict(doc_id='D',page=1,text='Mẫu bảng 12\nlast\n',method='ocr'))
    manifest=tmp_path/'raw-manifest.json'; write(manifest,dict(documents=[dict(doc_id='D',pages=1,source_sha256=mod.digest(pdf))]))
    ledger=tmp_path/'ledger.json'; write(ledger,{})
    binding=dict(doc_id='D',page=1)
    for name,path in [('source_pdf',pdf),('raw_path',raw),('manifest_path',manifest),('ledger_path',ledger)]:
        binding[name]=str(path)
        binding[dict(source_pdf='source_sha256',raw_path='raw_sha256',manifest_path='manifest_sha256',ledger_path='ledger_sha256')[name]]=mod.digest(path)
    write(folder/'source-binding.json',binding)
    packet=make_packet('D',1,mod.read(raw)['text'],b'image',mod.digest(pdf))
    write(folder/'source-packet.json',packet)
    content=dict(packet_id=packet['packet_id'],doc_id='D',page=1,verdict='issues_found',issues=[dict(start_line=1,end_line=1,replacement='Mẫu bảng 13\n',confidence=.99)])
    response=dict(model='gemini-3.8-flash-n',choices=[dict(message=dict(content=json.dumps(content)))])
    write(folder/'attempt-1.response.json',response)
    monkeypatch.setattr(mod,'_page_png',lambda *a,**k:b'image')
    return root,folder,raw,pdf,content


def test_draft_keeps_raw_and_manual_flags(source,tmp_path):
    root,folder,raw,pdf,content=source
    before={p:mod.digest(p) for p in root.rglob('*') if p.is_file()}
    out=tmp_path/'new-revision'; summary=mod.build_drafts(root,out)
    row=json.loads((out/'D/page-ledger.jsonl').read_text(encoding='utf-8'))
    assert row['raw_text']=='Mẫu bảng 12\nlast\n'
    assert row['text']=='Mẫu bảng 13\nlast\n'
    assert row['issues'][0]['numeric_change'] is True
    assert row['issues'][0]['source_support']=='packet_line_range'
    assert row['issues'][0]['image_confirmed'] is False
    assert row['flags']==dict(table=True,form=True)
    assert summary['train_admitted']==0 and summary['manual_review_required'] is True
    assert '<!-- tc_page: 1 method: ocr -->' in (out/'D/review-draft.md').read_text(encoding='utf-8')
    assert before=={p:mod.digest(p) for p in before}
    with pytest.raises(ValueError):mod.build_drafts(root,out)


@pytest.mark.parametrize('target',['raw','pdf','packet'])
def test_changed_inputs_rejected_before_output(source,tmp_path,target):
    root,folder,raw,pdf,_=source
    path=dict(raw=raw,pdf=pdf,packet=folder/'source-packet.json')[target]
    path.write_bytes(path.read_bytes()+b' ')
    if target=='packet':
        packet=mod.read(path); packet['text']='other';write(path,packet)
    out=tmp_path/'output'
    with pytest.raises(ValueError):mod.build_drafts(root,out)
    assert not out.exists()


def test_accepted_boolean_cannot_override_invalid_response(source,tmp_path):
    root,folder,*_=source
    write(folder/'validated-proposals.json',dict(accepted=True))
    write(folder/'attempt-1.response.json',dict(model='other'))
    mod.build_drafts(root,tmp_path/'out')
    row=json.loads((tmp_path/'out/D/page-ledger.jsonl').read_text(encoding='utf-8'))
    assert row['status']=='blocked_no_valid_response' and row['text']==row['raw_text']


def test_uncertain_remains_unresolved(source,tmp_path):
    root,folder,raw,pdf,content=source
    content['verdict']='uncertain'
    write(folder/'attempt-1.response.json',dict(model='gemini-3.8-flash-n',choices=[dict(message=dict(content=json.dumps(content)))]))
    mod.build_drafts(root,tmp_path/'out')
    row=json.loads((tmp_path/'out/D/page-ledger.jsonl').read_text(encoding='utf-8'))
    assert row['text']==row['raw_text'] and row['unresolved']>0


def test_output_cannot_mutate_input_tree(source):
    root,*_=source
    with pytest.raises(ValueError):mod.build_drafts(root,root/'export')


def test_overlapping_response_does_not_apply_any_span(source,tmp_path):
    root,folder,raw,pdf,content=source
    content['issues']*=2
    write(folder/'attempt-1.response.json',dict(model='gemini-3.8-flash-n',choices=[dict(message=dict(content=json.dumps(content)))]))
    mod.build_drafts(root,tmp_path/'out')
    row=json.loads((tmp_path/'out/D/page-ledger.jsonl').read_text(encoding='utf-8'))
    assert row['status']=='blocked_no_valid_response' and row['text']==row['raw_text']


def test_missing_page_rejected_before_export(source,tmp_path):
    root,folder,*_=source
    binding=mod.read(folder/'source-binding.json')
    manifest=Path(binding['manifest_path'])
    data=mod.read(manifest);data['documents'][0]['pages']=2;write(manifest,data)
    binding['manifest_sha256']=mod.digest(manifest);write(folder/'source-binding.json',binding)
    out=tmp_path/'out'
    with pytest.raises(ValueError,match='Missing or duplicate'):mod.build_drafts(root,out)
    assert not out.exists()


@pytest.mark.parametrize('content',['','{broken'])
def test_malformed_response_preserves_blocked_raw_page(source,tmp_path,content):
    root,folder,*_=source
    write(folder/'attempt-1.response.json',dict(model='gemini-3.8-flash-n',choices=[dict(message=dict(content=content))]))
    summary=mod.build_drafts(root,tmp_path/'out')
    row=json.loads((tmp_path/'out/D/page-ledger.jsonl').read_text(encoding='utf-8'))
    assert summary['pages']==1 and summary['train_admitted']==0
    assert row['status']=='blocked_no_valid_response' and row['text']==row['raw_text']
    assert row['issues']==[] and row['verdict'] is None and row['unresolved']==1
    assert row['rejected_responses'][0]['error_type']=='OcrReviewError'
