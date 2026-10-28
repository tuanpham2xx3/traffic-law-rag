import json
from pathlib import Path

import pytest

from tools.data import overlay_current_ocr_cleanup as mod
from tools.ops.run_ocr_draft_cleanup import text_sha
from traffic_corpus.ingestion.frontmatter import build_markdown_file
from traffic_corpus.ingestion.line_ocr_review import make_packet


def write(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(value),encoding='utf-8')


@pytest.fixture
def fixture(tmp_path,monkeypatch):
    root=tmp_path/'draft';doc=root/'D';doc.mkdir(parents=True)
    pdf=tmp_path/'source.pdf';pdf.write_bytes(b'pdf')
    row=dict(doc_id='D',page=1,text='bad 12\n',raw_text='raw 12\n',method='ocr',source_pdf=str(pdf),source_sha256=mod.digest(pdf),
        issues=[],unresolved=1,status='proposal_pending_source_review',inputs={str(pdf):mod.digest(pdf)},manual_review_required=True,train_admitted=0)
    md=doc/'review-draft.md';ledger=doc/'page-ledger.jsonl'
    md.write_text(build_markdown_file(dict(doc_id='D',source_pdf=str(pdf),source_sha256=mod.digest(pdf),status='unapproved_draft'),
        '<!-- tc_page: 1 method: ocr -->\n\nbad 12\n'),encoding='utf-8')
    ledger.write_text(json.dumps(row)+'\n',encoding='utf-8')
    manifest=dict(pages=1,documents=1,train_admitted=0,inputs={str(pdf):mod.digest(pdf)},outputs={str(p.relative_to(root)):mod.digest(p) for p in [md,ledger]})
    write(root/'manifest.json',manifest)
    cleanup=tmp_path/'cleanup';folder=cleanup/'D/p0001'
    task=dict(doc_id='D',page=1,root=str(root),root_manifest_sha256=mod.digest(root/'manifest.json'),source_pdf=str(pdf),source_sha256=mod.digest(pdf),
        draft_path=str(md),draft_sha256=mod.digest(md),page_ledger_path=str(ledger),page_ledger_sha256=mod.digest(ledger),
        current_draft_text=row['text'],current_draft_sha256=text_sha(row['text']),original_raw_text=row['raw_text'],original_raw_sha256=text_sha(row['raw_text']),reasons=['unresolved_or_blocked'])
    packet=make_packet('D',1,row['text'],b'image',mod.digest(pdf))
    value=dict(doc_id='D',page=1,packet_id=packet['packet_id'],verdict='issues_found',issues=[dict(start_line=1,end_line=1,replacement='good 12\n',confidence=.99)])
    response=dict(model='gemini-3.8-flash-n',choices=[dict(message=dict(content=json.dumps(value)))])
    write(folder/'draft-binding.json',task);write(folder/'source-packet.json',packet);write(folder/'attempt-1.response.json',response)
    write(cleanup/'checkpoint.json',dict(schema_version='ocr-current-draft-cleanup-v1',gate='PASS_CLEANUP_PROPOSALS_PENDING_SOURCE_REVIEW',train_admitted=0,inputs={}))
    monkeypatch.setattr(mod,'_page_png',lambda *a,**k:b'image')
    return root,cleanup,folder,task,packet,value,tmp_path/'new'


def run(fixture):
    root,cleanup,folder,task,packet,value,out=fixture
    return mod.overlay(root,mod.digest(root/'manifest.json'),cleanup,mod.digest(cleanup/'checkpoint.json'),out)


def test_overlay_keeps_raw_offsets_provenance_and_history(fixture):
    root,cleanup,folder,task,packet,value,out=fixture
    write(folder/'page-result.json',{'qualified':True,'proposed_text':'FABRICATED'})
    before={p:mod.digest(p) for p in root.rglob('*') if p.is_file()}
    summary=run(fixture);row=json.loads((out/'D/page-ledger.jsonl').read_text(encoding='utf-8'))
    assert row['text']=='good 12\n' and row['raw_text']=='raw 12\n'
    assert row['issues_offset_role']=='prior_current_draft'
    assert row['overlay_history'][0]['prior_ledger']['text']=='bad 12\n'
    assert row['provenance']=='current_draft_cleanup_raw_response' and row['cleanup_packet_path']
    assert summary['train_admitted']==0 and summary['clean_certified'] is False
    assert all(mod.digest(p)==sha for p,sha in before.items())


@pytest.mark.parametrize('change',['draft','pdf','packet'])
def test_changed_binding_or_response_rejected(fixture,change):
    root,cleanup,folder,task,packet,value,out=fixture
    if change=='draft':Path(task['draft_path']).write_text('changed')
    if change=='pdf':Path(task['source_pdf']).write_bytes(b'changed')
    if change=='packet':packet['text']='wrong';write(folder/'source-packet.json',packet)
    with pytest.raises(ValueError):run(fixture)
    assert not out.exists()


def test_unresolved_cleanup_keeps_parent_text_and_records_skip(fixture):
    root,cleanup,folder,task,packet,value,out=fixture
    value['issues'][0]['confidence']=.88
    write(folder/'attempt-1.response.json',dict(model='gemini-3.8-flash-n',choices=[dict(message=dict(content=json.dumps(value)))]))
    summary=run(fixture);row=json.loads((out/'D/page-ledger.jsonl').read_text(encoding='utf-8'))
    assert row['text']=='bad 12\n' and row['unresolved']==1
    assert summary['overlays']==[] and summary['skipped_unresolved'][0]['page']==1


def test_active_checkpoint_and_existing_output_rejected(fixture):
    root,cleanup,folder,task,packet,value,out=fixture
    cp=json.loads((cleanup/'checkpoint.json').read_text());cp['gate']='RUNNING';write(cleanup/'checkpoint.json',cp)
    with pytest.raises(ValueError,match='Final'):run(fixture)
    cp['gate']='PASS_CLEANUP_PROPOSALS_PENDING_SOURCE_REVIEW';write(cleanup/'checkpoint.json',cp)
    out.mkdir()
    with pytest.raises(ValueError,match='separate'):run(fixture)


def test_other_root_pages_are_not_forced_into_target(fixture):
    root,cleanup,folder,task,packet,value,out=fixture
    write(cleanup/'OTHER/p0001/draft-binding.json',dict(doc_id='OTHER',page=1))
    assert len(run(fixture)['overlays'])==1


def test_global_checkpoint_inputs_are_pinned_once_not_copied_into_each_page(fixture):
    root,cleanup,folder,task,packet,value,out=fixture
    unrelated=cleanup.parent/'unrelated-source.json';write(unrelated,{'other':'source'})
    checkpoint=json.loads((cleanup/'checkpoint.json').read_text())
    checkpoint['inputs']={str(unrelated):mod.digest(unrelated)};write(cleanup/'checkpoint.json',checkpoint)
    summary=run(fixture);row=json.loads((out/'D/page-ledger.jsonl').read_text(encoding='utf-8'))
    assert summary['inputs'][str(unrelated)]==mod.digest(unrelated)
    assert str(unrelated) not in row['inputs']
    assert row['cleanup_binding_path'] in row['inputs']
    assert row['cleanup_packet_path'] in row['inputs']
    assert row['response_path'] in row['inputs']
    assert row['cleanup_checkpoint_path'] in row['inputs']


def test_one_bad_provider_page_is_preserved_while_valid_page_overlaid(fixture):
    root,cleanup,folder,task,packet,value,out=fixture
    # Add second document using the same source image bytes but separate identity.
    doc=root/'E';doc.mkdir()
    prior=json.loads((root/'D/page-ledger.jsonl').read_text(encoding='utf-8'));prior['doc_id']='E'
    (doc/'page-ledger.jsonl').write_text(json.dumps(prior)+'\n',encoding='utf-8')
    (doc/'review-draft.md').write_text(build_markdown_file(dict(doc_id='E',source_pdf=task['source_pdf'],
        source_sha256=task['source_sha256'],status='unapproved_draft'),'<!-- tc_page: 1 method: ocr -->\n\nbad 12\n'),encoding='utf-8')
    manifest=json.loads((root/'manifest.json').read_text());manifest.update(pages=2,documents=2)
    manifest['outputs']={str(p.relative_to(root)):mod.digest(p) for p in root.glob('*/*')}
    write(root/'manifest.json',manifest)
    task['root_manifest_sha256']=mod.digest(root/'manifest.json');write(folder/'draft-binding.json',task)
    other=dict(task,doc_id='E',draft_path=str(doc/'review-draft.md'),draft_sha256=mod.digest(doc/'review-draft.md'),
        page_ledger_path=str(doc/'page-ledger.jsonl'),page_ledger_sha256=mod.digest(doc/'page-ledger.jsonl'))
    bad=cleanup/'E/p0001';write(bad/'draft-binding.json',other)
    other_packet=make_packet('E',1,other['current_draft_text'],b'image',other['source_sha256'])
    write(bad/'source-packet.json',other_packet)
    write(bad/'attempt-1.response.json',dict(model='gemini-3.8-flash-n',choices=[dict(message=dict(content=''),finish_reason='recitation')]))
    summary=run(fixture)
    assert len(summary['overlays'])==1 and summary['skipped_unresolved'][0]['doc_id']=='E'
    assert summary['skipped_unresolved'][0]['status']=='not_applied_no_valid_response'
    assert json.loads((out/'E/page-ledger.jsonl').read_text(encoding='utf-8'))==prior
    assert summary['skipped_unresolved'][0]['rejected_receipts'][0]['sha256']==mod.digest(bad/'attempt-1.response.json')
