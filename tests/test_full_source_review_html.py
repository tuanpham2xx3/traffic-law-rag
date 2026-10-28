import json

import fitz
import pytest

from tools.data import build_full_source_review_html as mod
from traffic_corpus.ingestion.frontmatter import build_markdown_file


def write(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(data),encoding='utf-8')


@pytest.fixture
def manifest(tmp_path):
    pdf=tmp_path/'pdf/source.pdf';pdf.parent.mkdir()
    with fitz.open() as doc:doc.new_page();doc.save(pdf)
    md=tmp_path/'draft/review.md';md.parent.mkdir()
    md.write_text(build_markdown_file(dict(doc_id='D',source_pdf=str(pdf),source_sha256=mod.digest(pdf),status='unapproved_line_proposal_draft'),
                                     '<!-- tc_page: 1 method: ocr -->\n\nNội dung.\n'),encoding='utf-8')
    audit=tmp_path/'audit/manifest.json';write(audit,dict(inputs={str(md):mod.digest(md)},findings=2,clean_certified=False))
    path=tmp_path/'selection.json'
    source=dict(draft_path=str(md),draft_sha256=mod.digest(md),doc_id='D',source_pdf=str(pdf),source_sha256=mod.digest(pdf),page_count=1,
                audit_manifest=str(audit),audit_manifest_sha256=mod.digest(audit),pages=[dict(page=1,reviewer='Codex source-image review',unresolved=2)])
    write(path,dict(stage='unapproved_source_review',train_admitted=0,sources=[source]))
    return path,source


def test_all_page_navigation_pending_review_and_generic_labels(manifest,tmp_path):
    path,_=manifest;out=tmp_path/'html'
    result=mod.build_html(path,mod.digest(path),out,expected_files=1,expected_pages=1)
    assert result['unresolved']==2 and result['clean_certified'] is False and result['train_admitted']==0
    html=(out/'ocr-review.html').read_text(encoding='utf-8')
    assert 'Gemini đề xuất' not in html and 'Đề xuất chỉnh sửa' in html
    assert 'Codex source-image review' in html and '#page=1' in html
    assert len((out/'review-queue.jsonl').read_text(encoding='utf-8').splitlines())==1
    with pytest.raises(ValueError):mod.build_html(path,mod.digest(path),out,expected_files=1,expected_pages=1)


def test_changed_pdf_and_audit_input_rejected(manifest,tmp_path):
    path,source=manifest
    from pathlib import Path
    Path(source['source_pdf']).write_bytes(b'changed')
    with pytest.raises(ValueError,match='hash mismatch'):mod.build_html(path,mod.digest(path),tmp_path/'out',expected_files=1,expected_pages=1)
    assert not (tmp_path/'out').exists()


def test_default_18_sources_required(manifest,tmp_path):
    path,_=manifest
    with pytest.raises(ValueError,match='source count'):mod.build_html(path,mod.digest(path),tmp_path/'out')


def test_no_page_reviewer_or_bool_unresolved(manifest,tmp_path):
    path,source=manifest;source['pages'][0]['unresolved']=True
    write(path,dict(stage='unapproved_source_review',train_admitted=0,sources=[source]))
    with pytest.raises(ValueError,match='reviewer/unresolved'):mod.preflight(path,mod.digest(path),expected_files=1,expected_pages=1)
