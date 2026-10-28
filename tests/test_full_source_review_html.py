import json

import fitz
import pytest


def test_empty_raw_is_hash_bound_not_a_blank_pdf_claim(manifest):
    import hashlib
    path,source=manifest
    source['pages'][0].update(raw_text='',raw_text_sha256=hashlib.sha256(b'').hexdigest())
    value=mod.read(path);value['sources']=[source];write(path,value)
    queue,_,_=mod.preflight(path,mod.digest(path),expected_files=1,expected_pages=1)
    assert queue[0]['original']=='' and queue[0]['raw_available'] is True
    assert 'does not establish' in queue[0]['reason']

from tools.data import build_full_source_review_html as mod
from traffic_corpus.ingestion.frontmatter import build_markdown_file


def write(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    if path.name=='selection.json' and 'inputs' not in data:
        data=dict(data,inputs={})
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
                audit_manifest=str(audit),audit_manifest_sha256=mod.digest(audit),pages=[dict(page=1,reviewer='Codex source-image review',unresolved=2,risk='high',flag_summary=['layout_uncertain'])])
    write(path,dict(stage='unapproved_source_review',train_admitted=0,sources=[source]))
    return path,source


def test_all_page_navigation_pending_review_and_generic_labels(manifest,tmp_path):
    path,_=manifest;out=tmp_path/'html'
    result=mod.build_html(path,mod.digest(path),out,expected_files=1,expected_pages=1)
    assert result['unresolved']==2 and result['clean_certified'] is False and result['train_admitted']==0
    html=(out/'ocr-review.html').read_text(encoding='utf-8')
    assert 'Gemini đề xuất' not in html and 'Bản đang duyệt' in html and 'Bản nguồn OCR' in html
    assert 'Codex source-image review' in html and '#page=1' in html
    assert len((out/'review-queue.jsonl').read_text(encoding='utf-8').splitlines())==1
    queue=json.loads((out/'review-queue.jsonl').read_text(encoding='utf-8'))
    assert queue['original'].strip()=='Nội dung.' and queue['suggestion'].strip()=='Nội dung.'
    assert 'not an independent raw source' in queue['reason']
    assert '<iframe src=' in html and 'const pageSize = 1;' in html
    assert 'Reviewer: ${esc(issue.reviewer)}' in html
    payload=json.loads(html.split('<script type="application/json" id="review-data">')[1].split('</script>')[0])
    assert payload['issues'][0]['risk']=='high' and payload['stats']['high_risk_issues']==1
    assert payload['issues'][0]['flag_summary']==['layout_uncertain']
    assert "x.risk!==state.risk" in html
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


def test_preflight_repeated_pin_hashed_once_per_invocation(manifest,monkeypatch):
    from pathlib import Path
    path,source=manifest
    data=mod.read(path);data['inputs']={source['draft_path']:source['draft_sha256']}
    write(path,data)
    original_digest=mod.digest;calls=[]
    def counted(pin):
        if Path(pin).resolve()==Path(source['draft_path']).resolve():calls.append(str(pin))
        return original_digest(pin)
    monkeypatch.setattr(mod,'digest',counted)
    mod.preflight(path,original_digest(path),expected_files=1,expected_pages=1)
    assert len(calls)==1
    mod.preflight(path,original_digest(path),expected_files=1,expected_pages=1)
    assert len(calls)==2  # no cross-invocation cache


def test_preflight_conflicting_repeat_pin_rejected(manifest):
    path,source=manifest
    data=mod.read(path);data['inputs']={source['draft_path']:source['draft_sha256']}
    data['sources'][0]['draft_sha256']='a'*64
    write(path,data)
    with pytest.raises(ValueError,match='Conflicting expected hash'):
        mod.preflight(path,mod.digest(path),expected_files=1,expected_pages=1)


def test_no_page_reviewer_or_bool_unresolved(manifest,tmp_path):
    path,source=manifest;source['pages'][0]['unresolved']=True
    write(path,dict(stage='unapproved_source_review',train_admitted=0,sources=[source]))
    with pytest.raises(ValueError,match='reviewer/unresolved'):mod.preflight(path,mod.digest(path),expected_files=1,expected_pages=1)


def test_verified_raw_is_visible_beside_draft(manifest):
    import hashlib
    path,source=manifest
    raw='Raw OCR before correction.'
    source['pages'][0].update(raw_text=raw,raw_text_sha256=hashlib.sha256(raw.encode()).hexdigest())
    write(path,dict(stage='unapproved_source_review',train_admitted=0,sources=[source]))
    queue,_,_=mod.preflight(path,mod.digest(path),expected_files=1,expected_pages=1)
    assert queue[0]['original']==raw and queue[0]['suggestion'].strip()=='Nội dung.'
    source['pages'][0]['raw_text']='mutated'
    write(path,dict(stage='unapproved_source_review',train_admitted=0,sources=[source]))
    with pytest.raises(ValueError,match='Raw page text hash'):mod.preflight(path,mod.digest(path),expected_files=1,expected_pages=1)


@pytest.mark.parametrize('risk',[None,'clean',True,1,'HIGH'])
def test_invalid_or_missing_risk_rejected(manifest,risk):
    path,source=manifest;source['pages'][0]['risk']=risk
    write(path,dict(stage='unapproved_source_review',train_admitted=0,sources=[source]))
    with pytest.raises(ValueError,match='Per-page risk'):mod.preflight(path,mod.digest(path),expected_files=1,expected_pages=1)


@pytest.mark.parametrize('summary',['layout',{'layout':True},[False]])
def test_invalid_flag_summary_rejected(manifest,summary):
    path,source=manifest;source['pages'][0]['flag_summary']=summary
    write(path,dict(stage='unapproved_source_review',train_admitted=0,sources=[source]))
    with pytest.raises(ValueError,match='reason/flag summary'):mod.preflight(path,mod.digest(path),expected_files=1,expected_pages=1)


def test_top_level_provenance_mutation_rejected_before_output(manifest,tmp_path):
    path,source=manifest
    provenance=tmp_path/'receipt.json';write(provenance,dict(reviewer='Codex'))
    write(path,dict(stage='unapproved_source_review',train_admitted=0,sources=[source],inputs={str(provenance):mod.digest(provenance)}))
    write(provenance,dict(reviewer='changed'))
    out=tmp_path/'out'
    with pytest.raises(ValueError,match='hash mismatch'):mod.build_html(path,mod.digest(path),out,expected_files=1,expected_pages=1)
    assert not out.exists()


def test_publication_rechecks_pins_after_payload_build(manifest,tmp_path,monkeypatch):
    path,source=manifest
    findings=tmp_path/'findings.jsonl';findings.write_text('',encoding='utf-8')
    write(path,dict(stage='unapproved_source_review',train_admitted=0,sources=[source],inputs={str(findings):mod.digest(findings)}))
    real=mod.build_payload
    def mutate(*args):
        result=real(*args);findings.write_text('{}\n',encoding='utf-8');return result
    monkeypatch.setattr(mod,'build_payload',mutate)
    out=tmp_path/'out'
    with pytest.raises(ValueError,match='before HTML publication'):mod.build_html(path,mod.digest(path),out,expected_files=1,expected_pages=1)
    assert not (out/'ocr-review.html').exists()


def test_missing_top_inputs_rejected(manifest):
    path,source=manifest
    path.write_text(json.dumps(dict(stage='unapproved_source_review',train_admitted=0,sources=[source])),encoding='utf-8')
    with pytest.raises(ValueError,match='Top-level pinned inputs'):mod.preflight(path,mod.digest(path),expected_files=1,expected_pages=1)
