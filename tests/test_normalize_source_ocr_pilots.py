import json

import fitz
import pytest

from tools.data import normalize_source_ocr_pilots as mod
from tools.data.overlay_ocr_review_drafts import load_drafts
from traffic_corpus.ingestion.frontmatter import build_markdown_file


def write(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(data),encoding='utf-8')


@pytest.fixture
def pilots(tmp_path,monkeypatch):
    specs={'pilot-a':('A','raw-a','corrections.jsonl'),'pilot-b':('B','raw-b','corrections.jsonl')}
    monkeypatch.setattr(mod,'SPECS',specs)
    base=tmp_path/'input';pins={}
    for folder_name,(doc,run_name,correction_name) in specs.items():
        pdf=base/(doc+'.pdf');pdf.parent.mkdir(parents=True,exist_ok=True)
        with fitz.open() as d:
            for _ in range(6):d.new_page()
            d.save(pdf)
        run=base/'ocr-runs'/run_name
        write(run/'run_manifest.json',dict(documents=[dict(doc_id=doc,source_sha256=mod.digest(pdf),pages=6)]))
        for page in range(1,7):write(run/f'raw_candidates/{doc}/{page:04d}.json',dict(doc_id=doc,page=page,text=f'Raw {page}',method='ocr'))
        folder=base/folder_name;folder.mkdir()
        metadata=dict(doc_id=doc,source_pdf=str(pdf),source_sha256=mod.digest(pdf),train_eligible=False,
                      ocr_review='Existing historical source review assertion')
        body='\n\n'.join(f'<!-- tc_page: {page} method: ocr -->\n\nCorrected {page}' for page in range(1,7))
        (folder/(doc+'.review.md')).write_text(build_markdown_file(metadata,body),encoding='utf-8')
        (folder/correction_name).write_text(json.dumps(dict(page=1,reviewer='Codex historical reviewer',original='Raw 1',suggestion='Corrected 1'))+'\n',encoding='utf-8')
        manifest=dict(gate='READY_FOR_MANUAL_REVIEW_PILOT_ONLY',pages=6,train_admitted=0,source_sha256=mod.digest(pdf),
                      outputs={p.name:mod.digest(p) for p in folder.iterdir() if p.is_file()})
        write(folder/'manifest.json',manifest);pins[folder_name]=mod.digest(folder/'manifest.json')
    return base,pins


def test_normalized_pilots_keep_text_and_real_historical_records(pilots,tmp_path):
    base,pins=pilots;before={p:mod.digest(p) for p in base.rglob('*') if p.is_file()}
    out=tmp_path/'normalized';result=mod.normalize_pilots(base,out,pins)
    assert result['pages']==12 and result['documents']==2 and result['train_admitted']==0
    manifest,docs=load_drafts(out,mod.digest(out/'manifest.json'))
    assert docs['A'][0]['raw_text']=='Raw 1' and docs['A'][0]['text']=='Corrected 1'
    assert docs['A'][0]['reviewer_provenance']['correction_records'][0]['reviewer']=='Codex historical reviewer'
    assert docs['A'][1]['reviewer_provenance']['correction_records']==[]
    assert all(r['manual_review_required'] is True and r['image_confirmed'] is False for rows in docs.values() for r in rows)
    assert before=={p:mod.digest(p) for p in before}


@pytest.mark.parametrize('kind',['output','pdf','rawidentity','manifestpin','missingpage'])
def test_invalid_pilot_is_blocked_before_output(pilots,tmp_path,kind):
    base,pins=pilots
    if kind=='output':(base/'pilot-a/A.review.md').write_text('changed')
    elif kind=='pdf':(base/'A.pdf').write_bytes(b'changed')
    elif kind=='rawidentity':write(base/'ocr-runs/raw-a/raw_candidates/A/0001.json',dict(doc_id='OTHER',page=1,text='Raw 1'))
    elif kind=='manifestpin':pins['pilot-a']='0'*64
    else:(base/'ocr-runs/raw-a/raw_candidates/A/0006.json').unlink()
    out=tmp_path/'normalized'
    with pytest.raises(ValueError):mod.normalize_pilots(base,out,pins)
    assert not out.exists()


def test_existing_output_and_missing_pin_rejected(pilots,tmp_path):
    base,pins=pilots
    with pytest.raises(ValueError):mod.normalize_pilots(base,base,pins)
    with pytest.raises(ValueError):mod.normalize_pilots(base,tmp_path/'out',{})


def test_nested_parent_input_hash_is_verified(pilots,tmp_path):
    base,pins=pilots
    raw=base/'ocr-runs/raw-a/raw_candidates/A/0001.json'
    parent=base/'parent/manifest.json';write(parent,dict(inputs={str(raw):mod.digest(raw)}))
    path=base/'pilot-a/manifest.json';data=mod.read(path);data['inputs']={str(parent):mod.digest(parent)};write(path,data)
    pins['pilot-a']=mod.digest(path)
    write(raw,dict(doc_id='A',page=1,text='Tampered',method='ocr'))
    with pytest.raises(ValueError,match='hash mismatch'):mod.normalize_pilots(base,tmp_path/'out',pins)


def test_failed_nd176_manifest_cannot_claim_arbitrary_raw_parent(pilots,monkeypatch):
    base,pins=pilots
    (base/'pilot-a').rename(base/'clean-pilot-nd176-v3')
    monkeypatch.setattr(mod,'SPECS',{'clean-pilot-nd176-v3':('A','raw-a','corrections.jsonl')})
    write(base/'ocr-runs/raw-a/run_manifest.json',dict(status='failed',documents=[],reuse_raw_dir=str(base/'arbitrary')))
    with pytest.raises(ValueError,match='lineage mismatch'):
        mod.prepare_pilot(base,'clean-pilot-nd176-v3',pins['pilot-a'])
