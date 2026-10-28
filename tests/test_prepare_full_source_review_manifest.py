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
