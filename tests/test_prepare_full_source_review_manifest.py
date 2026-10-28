import hashlib
import json

import fitz
import pytest

from tools.data import prepare_full_source_review_manifest as mod
from traffic_corpus.ingestion.frontmatter import build_markdown_file


def write(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(data),encoding='utf-8')


@pytest.fixture
def roots(tmp_path):
    specs=[]
    for index in range(3):
        root=tmp_path/f'root{index}';doc=f'D{index}';folder=root/doc;folder.mkdir(parents=True)
        pdf=tmp_path/f'pdf{index}.pdf'
        with fitz.open() as d:
            page=d.new_page();page.insert_text((50,50),doc);d.save(pdf)
        raw=tmp_path/f'raw{index}.json';write(raw,dict(text='Raw text',doc_id=doc,page=1))
        row=dict(doc_id=doc,page=1,source_pdf=str(pdf),source_sha256=mod.digest(pdf),raw_text='Raw text',text='Draft text',
                 method='ocr',issues=[],unresolved=0,flags={},reviewer_provenance=dict(historical_metadata='Codex historical record'),
                 provenance='historical_source_reviewed_pilot',inputs={str(raw):mod.digest(raw)},manual_review_required=True,train_admitted=0)
        md=folder/'review-draft.md'
        md.write_text(build_markdown_file(dict(doc_id=doc,source_pdf=str(pdf),source_sha256=mod.digest(pdf),status='unapproved_draft'),
            '<!-- tc_page: 1 method: ocr -->\n\nDraft text'),encoding='utf-8')
        ledger=folder/'page-ledger.jsonl';ledger.write_text(json.dumps(row)+'\n',encoding='utf-8')
        write(root/'manifest.json',dict(train_admitted=0,documents=1,pages=1,inputs={str(raw):mod.digest(raw)},
            outputs={str(p.relative_to(root)):mod.digest(p) for p in [md,ledger]}))
        audit=tmp_path/f'audit{index}/manifest.json'
        write(audit,dict(inputs={str(p):mod.digest(p) for p in [md,ledger]},findings=0))
        findings=audit.parent/'findings.jsonl';findings.write_text('',encoding='utf-8')
        specs.append(dict(root=str(root),root_manifest_sha256=mod.digest(root/'manifest.json'),audit_manifest=str(audit),
                          audit_manifest_sha256=mod.digest(audit),audit_findings_sha256=mod.digest(findings)))
    return specs


def test_assemble_three_pinned_roots_preserves_raw_and_historical_provenance(roots,tmp_path):
    result=mod.assemble(roots,tmp_path/'out',expected_documents=3,expected_pages=3)
    data=mod.read(result['path'])
    assert result['documents']==3 and result['pages']==3
    row=data['sources'][0]['pages'][0]
    assert row['raw_text']=='Raw text' and row['raw_text_sha256']==hashlib.sha256(b'Raw text').hexdigest()
    assert row['reviewer'].startswith('Historical pilot provenance')
    assert row['reviewer_provenance']['reviewer_provenance']['historical_metadata']=='Codex historical record'
    assert row['risk']=='low' and data['clean_certified'] is False and data['train_admitted']==0
    with pytest.raises(ValueError,match='Create-only'):mod.assemble(roots,tmp_path/'out',expected_documents=3,expected_pages=3)


def test_default18_1154_gate_no_output(roots,tmp_path):
    with pytest.raises(ValueError,match='coverage'):mod.assemble(roots,tmp_path/'out')
    assert not (tmp_path/'out').exists()


def test_shared_row_pin_verified_once_initially_and_once_final(roots,tmp_path,monkeypatch):
    from pathlib import Path
    shared=tmp_path/'shared.txt';shared.write_text('shared',encoding='utf-8')
    original_load=mod.load_drafts
    def load(*args):
        manifest,docs=original_load(*args)
        for rows in docs.values():
            for row in rows:row['inputs'][str(shared)]=mod.digest(shared)
        return manifest,docs
    monkeypatch.setattr(mod,'load_drafts',load)
    monkeypatch.setattr(mod,'preflight',lambda *a,**k:None)
    original_verify=mod.verify_file;calls=[]
    def verify(path,expected):
        if Path(path).resolve()==shared.resolve():calls.append(expected)
        return original_verify(path,expected)
    monkeypatch.setattr(mod,'verify_file',verify)
    mod.assemble(roots,tmp_path/'out',expected_documents=3,expected_pages=3)
    assert len(calls)==2


def test_shared_pin_changed_before_publication_fails(roots,tmp_path,monkeypatch):
    from pathlib import Path
    shared=Path(roots[0]['root']).parent/'raw0.json'
    monkeypatch.setattr(mod,'preflight',lambda *a,**k:shared.write_text('changed',encoding='utf-8'))
    with pytest.raises(ValueError,match='hash mismatch'):
        mod.assemble(roots,tmp_path/'out',expected_documents=3,expected_pages=3)
    assert not (tmp_path/'out').exists()


def test_conflicting_expected_pins_cannot_overwrite_prior_hash(roots,tmp_path,monkeypatch):
    from pathlib import Path
    original_load=mod.load_drafts
    shared=Path(roots[0]['root']).parent/'raw0.json'
    def load(*args):
        manifest,docs=original_load(*args)
        if Path(args[0]).name=='root1':
            for rows in docs.values():
                for row in rows:row['inputs'][str(shared)]='a'*64
        return manifest,docs
    monkeypatch.setattr(mod,'load_drafts',load)
    with pytest.raises(ValueError,match='Conflicting expected hash'):
        mod.assemble(roots,tmp_path/'out',expected_documents=3,expected_pages=3)
    assert not (tmp_path/'out').exists()


def test_finding_index_keeps_original_order_none_scope_and_duplicate_indices(roots,tmp_path):
    from pathlib import Path
    spec=roots[0];root=Path(spec['root']);md=root/'D0/review-draft.md';ledger=root/'D0/page-ledger.jsonl'
    flags=[dict(source=str(md),page=1,reason='layout_first'),
           dict(source=str(ledger),page=None,doc_id='D0',reason='all_pages'),
           dict(source=str(md),page=1,reason='layout_first')]
    audit=Path(spec['audit_manifest']);findings=audit.parent/'findings.jsonl'
    findings.write_text(''.join(json.dumps(f)+'\n' for f in flags),encoding='utf-8')
    data=mod.read(audit);data['findings']=3;write(audit,data)
    spec['audit_manifest_sha256']=mod.digest(audit);spec['audit_findings_sha256']=mod.digest(findings)
    result=mod.assemble(roots,tmp_path/'out',expected_documents=3,expected_pages=3)
    row=mod.read(result['path'])['sources'][0]['pages'][0]
    assert [r['index'] for r in row['audit_refs']]==[0,1,2]
    assert row['flag_summary']==['all_pages','layout_first']
    indexed=mod.index_findings(flags)
    assert [i for i,_ in mod.page_findings(indexed,md.resolve(),ledger.resolve(),2)]==[1]
    assert [i for i,_ in mod.page_findings(indexed,md.resolve(),ledger.resolve(),99)]==[1]


def test_finding_index_does_not_resolve_paths_for_every_page(roots,tmp_path,monkeypatch):
    from pathlib import Path
    original=Path.resolve;calls=[]
    target=(Path(roots[0]['root'])/'D0/review-draft.md')
    # The helper index itself resolves each finding once and each source query
    # once; it never re-resolves every finding while iterating page rows.
    flags=[dict(source=str(target),page=1,reason='x') for _ in range(40)]
    def resolve(path,*args,**kwargs):
        if str(path)==str(target):calls.append(path)
        return original(path,*args,**kwargs)
    monkeypatch.setattr(Path,'resolve',resolve)
    indexed=mod.index_findings(flags)
    before=len(calls)
    for page in range(1,101):mod.page_findings(indexed,target,target.parent/'page-ledger.jsonl',page)
    assert before==40
    assert len(calls)<=240


def test_changed_findings_fail_before_output(roots,tmp_path):
    from pathlib import Path
    (Path(roots[0]['audit_manifest']).parent/'findings.jsonl').write_text('{}\n',encoding='utf-8')
    with pytest.raises(ValueError,match='hash mismatch'):mod.assemble(roots,tmp_path/'out',expected_documents=3,expected_pages=3)
    assert not (tmp_path/'out').exists()


def test_extra_unpinned_root_file_is_rejected(roots,tmp_path):
    from pathlib import Path
    (Path(roots[0]['root'])/'extra.md').write_text('x',encoding='utf-8')
    with pytest.raises(ValueError,match='unpinned'):mod.assemble(roots,tmp_path/'out',expected_documents=3,expected_pages=3)


def test_priority_is_not_known_error_or_clean():
    row=dict(unresolved=0,issues=[dict(numeric_change=True)],flags={})
    risk,reasons=mod.page_priority(row,[])
    assert risk=='high' and reasons==['numeric_protected_edit_requires_source_review']
    row=dict(unresolved=0,issues=[],flags=dict(table=True))
    assert mod.page_priority(row,[])[0]=='medium'
    assert mod.page_priority(dict(unresolved=1,issues=[],flags={}),[])[0]=='high'


def test_missing_actual_reviewer_provenance_cannot_be_invented():
    with pytest.raises(ValueError,match='verifiable reviewer'):mod.reviewer_record(dict(inputs={},doc_id='D',page=1,raw_text='raw'))


def test_raw_receipt_identity_and_current_validation_required(tmp_path):
    from traffic_corpus.ingestion.line_ocr_review import make_packet
    packet=make_packet('D',1,'raw',b'png','a'*64)
    packet_path=tmp_path/'source-packet.json';write(packet_path,packet)
    response_path=tmp_path/'attempt-1.response.json'
    content=dict(packet_id=packet['packet_id'],doc_id='D',page=1,verdict='clean',issues=[])
    write(response_path,dict(model='gemini-3.8-flash-n',choices=[dict(message=dict(content=json.dumps(content)))]))
    row=dict(doc_id='D',page=1,raw_text='raw',inputs={str(p):mod.digest(p) for p in [packet_path,response_path]})
    reviewer,record=mod.reviewer_record(row)
    assert reviewer=='Gemini raw receipt: gemini-3.8-flash-n' and record['response_path']==str(response_path)
    content['page']=2
    write(response_path,dict(model='gemini-3.8-flash-n',choices=[dict(message=dict(content=json.dumps(content)))]))
    with pytest.raises(ValueError,match='verifiable reviewer'):mod.reviewer_record(row)


def test_malformed_receipt_skipped_before_valid_reviewer(tmp_path):
    bad=tmp_path/'attempt-1.response.json'
    good=tmp_path/'attempt-2.response.json'
    write(bad,dict(model='gemini-3.8-flash-n',choices=[dict(message=dict(content='not JSON'))]))
    value=dict(doc_id='D',page=1,verdict='clean',issues=[])
    write(good,dict(model='gemini-3.8-flash-n',choices=[dict(message=dict(content=json.dumps(value)))]))
    row=dict(doc_id='D',page=1,raw_text='raw',inputs={str(p):mod.digest(p) for p in [bad,good]})
    reviewer,record=mod.reviewer_record(row)
    assert reviewer=='Gemini raw receipt: gemini-3.8-flash-n' and record['response_path']==str(good)
    row['inputs']={str(bad):mod.digest(bad)}
    with pytest.raises(ValueError,match='No verifiable reviewer provenance'):mod.reviewer_record(row)


@pytest.fixture
def cleanup_row(tmp_path,monkeypatch):
    from tools.data import overlay_current_ocr_cleanup as overlay
    from tools.ops.run_ocr_draft_cleanup import text_sha
    from traffic_corpus.ingestion.line_ocr_review import make_packet
    root=tmp_path/'parent';doc=root/'D';doc.mkdir(parents=True)
    write(root/'manifest.json',{})
    md=doc/'review-draft.md';md.write_text('draft 12\n')
    ledger=doc/'page-ledger.jsonl';ledger.write_text('ledger')
    pdf=tmp_path/'source.pdf';pdf.write_bytes(b'pdf')
    cleanup=tmp_path/'cleanup';folder=cleanup/'D/p0001'
    task=dict(doc_id='D',page=1,root=str(root),root_manifest_sha256=mod.digest(root/'manifest.json'),
        draft_path=str(md),draft_sha256=mod.digest(md),page_ledger_path=str(ledger),page_ledger_sha256=mod.digest(ledger),
        source_pdf=str(pdf),source_sha256=mod.digest(pdf),current_draft_text='draft 12\n',current_draft_sha256=text_sha('draft 12\n'),
        original_raw_text='original 12\n',original_raw_sha256=text_sha('original 12\n'),reasons=['unresolved_or_blocked'])
    packet=make_packet('D',1,task['current_draft_text'],b'image',task['source_sha256'],prompt_version='ocr-line-review-vi-v3')
    value=dict(packet_id=packet['packet_id'],doc_id='D',page=1,verdict='issues_found',
        issues=[dict(start_line=1,end_line=1,replacement='corrected 12\n',confidence=.99)])
    binding=folder/'draft-binding.json';packet_path=folder/'source-packet.json';response=folder/'attempt-1.response.json'
    write(binding,task);write(packet_path,packet);write(response,dict(model='gemini-3.8-flash-n',choices=[dict(message=dict(content=json.dumps(value)))]))
    checkpoint=cleanup/'checkpoint.json';write(checkpoint,dict(schema_version='ocr-current-draft-cleanup-v1',gate='PASS_CLEANUP_PROPOSALS_PENDING_SOURCE_REVIEW'))
    monkeypatch.setattr(overlay,'_page_png',lambda *a,**k:b'image')
    row=dict(doc_id='D',page=1,source_pdf=str(pdf),source_sha256=task['source_sha256'],raw_text='original 12\n',text='corrected 12\n',
        provenance='current_draft_cleanup_raw_response',reviewer='Gemini raw-response current-draft cleanup',
        reviewer_provenance={'historical_metadata':'must not bypass current contract'},
        cleanup_binding_path=str(binding),cleanup_packet_path=str(packet_path),response_path=str(response),cleanup_checkpoint_path=str(checkpoint),
        issues_offset_role='prior_current_draft',issues_source_text_sha256=task['current_draft_sha256'],
        cleanup_proposed_text_sha256=text_sha('corrected 12\n'),inputs={str(p):mod.digest(p) for p in [binding,packet_path,response,checkpoint]})
    return row,packet_path,response


def test_cleanup_reviewer_revalidates_current_draft_before_historical_metadata(cleanup_row):
    row,_,_=cleanup_row
    reviewer,record=mod.reviewer_record(row)
    assert reviewer=='Gemini current-draft cleanup raw receipt: gemini-3.8-flash-n'
    assert record['packet_prompt_version']=='ocr-line-review-vi-v3'
    assert record['packet_text_role']=='current_draft_not_original_raw'


@pytest.mark.parametrize('change',['row_text','raw_text','offset_role','packet','response_pin'])
def test_cleanup_reviewer_mismatch_does_not_fall_back_to_historical(cleanup_row,change):
    row,packet,response=cleanup_row
    if change=='row_text':row['text']='invented'
    if change=='raw_text':row['raw_text']='wrong original'
    if change=='offset_role':row['issues_offset_role']='original_raw'
    if change=='packet':
        value=mod.read(packet);value['text']='wrong current draft';write(packet,value)
        row['inputs'][str(packet)]=mod.digest(packet)
    if change=='response_pin':row['inputs'].pop(str(response))
    with pytest.raises(ValueError):mod.reviewer_record(row)
