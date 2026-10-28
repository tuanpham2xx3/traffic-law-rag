import hashlib
import json
from pathlib import Path

import pytest

from tools.data import overlay_ocr_review_drafts as mod
from tools.data import build_line_review_drafts as line_mod
from traffic_corpus.ingestion.frontmatter import build_markdown_file
from traffic_corpus.ingestion.line_ocr_review import make_packet


def write(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(data),encoding='utf-8')


@pytest.fixture
def draft(tmp_path,monkeypatch):
    pdf=tmp_path/'source.pdf';pdf.write_bytes(b'pdf')
    raw_path=tmp_path/'raw.json';write(raw_path,dict(doc_id='D',page=1,text='Raw 12\n',method='ocr'))
    source_manifest=tmp_path/'raw-manifest.json';write(source_manifest,dict(documents=[dict(doc_id='D',pages=1,source_sha256=mod.digest(pdf))]))
    ledger=tmp_path/'source-ledger.json';write(ledger,{})
    binding=dict(doc_id='D',page=1)
    for name,key,path in [('source_pdf','source_sha256',pdf),('raw_path','raw_sha256',raw_path),('manifest_path','manifest_sha256',source_manifest),('ledger_path','ledger_sha256',ledger)]:
        binding[name]=str(path);binding[key]=mod.digest(path)
    root=tmp_path/'draft';folder=root/'D';folder.mkdir(parents=True)
    row=dict(doc_id='D',page=1,raw_text='Raw 12\n',text='Prior 12\n',source_pdf=str(pdf),source_sha256=mod.digest(pdf),
             method='ocr',issues=[],unresolved=1,inputs={str(raw_path):mod.digest(raw_path)},
             manual_review_required=True,train_admitted=0,image_confirmed=False,flags=dict(table=False,form=False))
    (folder/'page-ledger.jsonl').write_text(json.dumps(row)+'\n',encoding='utf-8')
    meta=dict(doc_id='D',source_pdf=str(pdf),page_count=1)
    (folder/'review-draft.md').write_text(build_markdown_file(meta,'<!-- tc_page: 1 method: ocr -->\n\nPrior 12\n'),encoding='utf-8')
    manifest=dict(pages=1,documents=1,train_admitted=0,inputs={str(raw_path):mod.digest(raw_path)},outputs={str(p.relative_to(root)):mod.digest(p) for p in root.rglob('*') if p.is_file()})
    write(root/'manifest.json',manifest)
    proposal=tmp_path/'proposal.md'
    proposal.write_text(build_markdown_file(dict(doc_id='D',page=1,status='proposal_pending_user_manual_review'),
        '<!-- tc_page: 1 method: Codex -->\n\nCorrected 13\n'),encoding='utf-8')
    image=tmp_path/'image.png';image.write_bytes(b'image')
    provenance=tmp_path/'proposal.provenance.json'
    write(provenance,dict(doc_id='D',page=1,reviewer='Codex source-image visual review',status='proposal_pending_user_manual_review',
        train_admitted=0,source_binding=binding,proposal_sha256=mod.digest(proposal),render=dict(path=str(image),sha256=mod.digest(image),dpi=144,physical_page=1)))
    monkeypatch.setattr(mod,'_page_png',lambda *a,**k:b'image')
    monkeypatch.setattr(line_mod,'_page_png',lambda *a,**k:b'image')
    return root,binding,proposal,provenance


def test_codex_overlay_is_new_revision_and_keeps_history(draft,tmp_path):
    root,binding,proposal,provenance=draft
    before={p:mod.digest(p) for p in root.rglob('*') if p.is_file()}
    output=tmp_path/'revision'
    result=mod.overlay_drafts(root,output,mod.digest(root/'manifest.json'),codex=[(proposal,provenance,mod.digest(provenance))])
    row=json.loads((output/'D/page-ledger.jsonl').read_text(encoding='utf-8'))
    assert row['text']=='Corrected 13' and row['raw_text']=='Raw 12\n'
    assert row['overlay_history'][0]['prior_ledger']['text']=='Prior 12\n'
    assert row['reviewer'].startswith('Codex') and row['manual_review_required'] is True and row['train_admitted']==0
    assert result['gate'].startswith('BLOCKED') and before=={p:mod.digest(p) for p in before}


@pytest.mark.parametrize('kind',['source','page','proposalsha','provenancesha','parentmanifest','unlisted'])
def test_overlay_identity_failures_do_not_export(draft,tmp_path,kind):
    root,binding,proposal,provenance=draft
    parent_sha=mod.digest(root/'manifest.json');provenance_sha=mod.digest(provenance)
    if kind=='source': Path(binding['source_pdf']).write_bytes(b'changed')
    elif kind=='page':
        p=mod.read(provenance);p['page']=2;write(provenance,p);provenance_sha=mod.digest(provenance)
    elif kind=='proposalsha':proposal.write_text('changed',encoding='utf-8')
    elif kind=='provenancesha':provenance.write_text('{}')
    elif kind=='parentmanifest':parent_sha='0'*64
    else:(root/'unlisted.txt').write_text('unlisted')
    out=tmp_path/'out'
    with pytest.raises(ValueError):mod.overlay_drafts(root,out,parent_sha,codex=[(proposal,provenance,provenance_sha)])
    assert not out.exists()


def test_sparse_line_overlay_revalidates_bound_page(draft,tmp_path):
    root,binding,proposal,provenance=draft
    reviews=tmp_path/'line';folder=reviews/'D/p0001'
    write(folder/'source-binding.json',binding)
    packet=make_packet('D',1,'Raw 12\n',b'image',binding['source_sha256'])
    write(folder/'source-packet.json',packet)
    value=dict(packet_id=packet['packet_id'],doc_id='D',page=1,verdict='issues_found',issues=[dict(start_line=1,end_line=1,replacement='Revised 14\n',confidence=.99)])
    write(folder/'attempt-1.response.json',dict(model='gemini-3.8-flash-n',choices=[dict(message=dict(content=json.dumps(value)))]))
    write(reviews/'checkpoint.json',dict(gate='PASS_LINE_BINDING_PROPOSALS_PENDING_SOURCE_REVIEW'))
    result=mod.overlay_drafts(root,tmp_path/'revision',mod.digest(root/'manifest.json'),line_root=reviews,
        expected_line_checkpoint=mod.digest(reviews/'checkpoint.json'))
    row=json.loads((tmp_path/'revision/D/page-ledger.jsonl').read_text(encoding='utf-8'))
    assert row['text']=='Revised 14\n' and row['overlay_history'][0]['prior_ledger']['raw_text']==row['raw_text']
    assert row['issues'][0]['source_support']=='packet_line_range' and result['train_admitted']==0


def test_cannot_reuse_output_or_apply_duplicate_page(draft,tmp_path):
    root,binding,proposal,provenance=draft
    spec=(proposal,provenance,mod.digest(provenance))
    with pytest.raises(ValueError):mod.overlay_drafts(root,root,mod.digest(root/'manifest.json'),codex=[spec])
    with pytest.raises(ValueError):mod.overlay_drafts(root,tmp_path/'out',mod.digest(root/'manifest.json'),codex=[spec,spec])
