"""Normalize historically source-reviewed pilots without upgrading approval."""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

import fitz

from scripts.build_source_ocr_review_html import _read_pages
from tools.data.build_line_review_drafts import digest, read
from tools.data.overlay_ocr_review_drafts import verify_file
from traffic_corpus.ingestion.frontmatter import build_markdown_file
from traffic_corpus.ingestion.gemini_ocr_review import NineRouterOcrReviewer, ReviewerConfig
from traffic_corpus.ingestion.ocr_v2 import _page_png


SPECS={
    'clean-pilot-nd176-v3':('ND-176-2024','source-expansion-nd176-reviewed-v1','correction-ledger.jsonl'),
    'clean-pilot-tt155-v1':('TT-155-2025-BTC','source-expansion-tt155-reviewed-v1','codex-corrections.jsonl'),
}


def jsonl(path):
    return [json.loads(x) for x in path.read_text(encoding='utf-8').splitlines() if x.strip()]


def verify_parent_inputs(values,inputs,seen=None):
    seen=set() if seen is None else seen
    for path,sha in values.items():
        path=verify_file(path,sha).resolve();inputs[str(path)]=sha
        if path.name=='manifest.json' and path not in seen:
            seen.add(path)
            verify_parent_inputs(read(path).get('inputs',{}),inputs,seen)


def prepare_pilot(base,folder_name,expected_manifest):
    doc,raw_run_name,correction_name=SPECS[folder_name]
    folder=base/folder_name
    manifest_path=verify_file(folder/'manifest.json',expected_manifest)
    manifest=read(manifest_path)
    if manifest.get('gate')!='READY_FOR_MANUAL_REVIEW_PILOT_ONLY' or type(manifest.get('train_admitted')) is not int or manifest['train_admitted']!=0 or manifest.get('pages')!=6:
        raise ValueError('Pilot source has not reached the pending-review gate')
    inputs={str(manifest_path.resolve()):expected_manifest}
    for name,sha in manifest['outputs'].items():
        path=(folder/name).resolve()
        if not path.is_relative_to(folder.resolve()):raise ValueError('Pilot output path escapes folder')
        verify_file(path,sha);inputs[str(path)]=sha
    verify_parent_inputs(manifest.get('inputs',{}),inputs)
    markdown=folder/(doc+'.review.md')
    if markdown.name not in manifest['outputs']:
        raise ValueError('Pilot Markdown is not pinned')
    metadata,pages=_read_pages(markdown)
    if metadata.get('doc_id')!=doc or metadata.get('train_eligible') is not False or metadata.get('source_sha256')!=manifest['source_sha256']:
        raise ValueError('Pilot metadata/source identity mismatch')
    if sorted(pages)!=list(range(1,7)):
        raise ValueError('Pilot page coverage mismatch')
    pdf=verify_file(metadata['source_pdf'],manifest['source_sha256'])
    inputs[str(pdf.resolve())]=manifest['source_sha256']
    with fitz.open(pdf) as source:
        if len(source)!=6:raise ValueError('Pilot physical page count mismatch')
    raw_run=base/'ocr-runs'/raw_run_name
    raw_manifest_path=raw_run/'run_manifest.json'
    raw_manifest=read(raw_manifest_path)
    docs=[d for d in raw_manifest['documents'] if d.get('doc_id')==doc and d.get('source_sha256')==manifest['source_sha256']]
    if not docs and folder_name=='clean-pilot-nd176-v3' and raw_manifest.get('status')=='failed':
        # This run timed out before appending its document result. Preserve the
        # failure, verify its explicit raw parent and use source identity only.
        parent=Path(raw_manifest['reuse_raw_dir']).resolve()
        expected_parent=(base/'ocr-runs/source-expansion-pilot-nd176-v2').resolve()
        if parent!=expected_parent:raise ValueError('ND176 raw parent lineage mismatch')
        parent_manifest=parent/'run_manifest.json';parent_data=read(parent_manifest)
        if parent_data.get('status')!='complete':raise ValueError('ND176 raw parent incomplete')
        docs=[d for d in parent_data['documents'] if d.get('doc_id')==doc and d.get('source_sha256')==manifest['source_sha256']]
        inputs[str(parent_manifest.resolve())]=digest(parent_manifest)
    if len(docs)!=1 or type(docs[0].get('pages')) is not int or docs[0]['pages']!=6:
        raise ValueError('Pilot raw manifest identity mismatch')
    inputs[str(raw_manifest_path.resolve())]=digest(raw_manifest_path)
    paths=sorted((raw_run/'raw_candidates'/doc).glob('*.json'))
    raw_rows=[read(p) for p in paths]
    if (any(type(r.get('page')) is not int or r.get('doc_id')!=doc or type(r.get('text')) is not str for r in raw_rows)
            or [r['page'] for r in raw_rows]!=list(range(1,7))):
        raise ValueError('Pilot raw page coverage mismatch')
    for path in paths:inputs[str(path.resolve())]=digest(path)
    corrections=jsonl(folder/correction_name)
    if any(type(r.get('page')) is not int or not 1<=r['page']<=6 for r in corrections):
        raise ValueError('Pilot correction page identity mismatch')
    provenance_path=folder/'provenance.jsonl'
    provenance=jsonl(provenance_path) if provenance_path.exists() else []
    if provenance and [r['page'] for r in provenance]!=list(range(1,7)):
        raise ValueError('Pilot reviewer provenance coverage mismatch')
    # Preserve historical reviewer records verbatim. A missing record is not
    # fabricated from the fact that another page contains a correction.
    rows=[]
    for raw in raw_rows:
        page=raw['page'];text=pages[page]['text']
        prior=[r for r in provenance if r['page']==page]
        page_corrections=[r for r in corrections if r['page']==page]
        if folder_name=='clean-pilot-nd176-v3':
            if page<6:
                record=prior[0];cache=Path('data/laws/preprocessed/_runs/ocr_v2/_cache/gemini')/(record['cache_key']+'.json')
                verify_file(cache,record['cache_sha256']);inputs[str(cache.resolve())]=record['cache_sha256']
                image=_page_png(pdf,page,dpi=250)
                import hashlib
                if hashlib.sha256(image).hexdigest()!=record['image_sha256']:
                    raise ValueError('ND176 historical image binding mismatch')
                key=NineRouterOcrReviewer(ReviewerConfig(model=record['requested_model']))._cache_key(
                    doc_id=doc,page=page,text=raw['text'],extract_method=raw['method'],image_png=image)
                if key!=record['cache_key']:raise ValueError('ND176 raw/cache binding mismatch')
            elif not any(r.get('original')==raw['text'] for r in page_corrections):
                raise ValueError('ND176 p6 original raw transcription binding mismatch')
        flagged=raw['text']+'\n'+text
        rows.append(dict(doc_id=doc,page=page,source_pdf=str(pdf.resolve()),source_sha256=manifest['source_sha256'],
            raw_text=raw['text'],text=text,method=pages[page]['method'],issues=page_corrections,
            reviewer_provenance=dict(historical_metadata=metadata.get('ocr_review'),page_records=prior,
                correction_records=page_corrections,source_manifest=str(manifest_path.resolve())),
            status='pilot_pending_user_manual_review',provenance='historical_source_reviewed_pilot',
            unresolved=sum(r.get('status')=='unresolved' for r in page_corrections),
            flags=dict(table=bool(re.search(r'\||biểu mức|bảng',flagged,re.I)),
                       form=bool(re.search(r'biểu mẫu|mẫu |cần điền|ký tên',flagged,re.I))),
            inputs=dict(inputs),manual_review_required=True,train_admitted=0,image_confirmed=False))
    return rows


def normalize_pilots(base,output,pins):
    base,output=Path(base).resolve(),Path(output).resolve()
    if output.exists() or output==base or base in output.parents or output in base.parents:
        raise ValueError('New separate pilot revision required')
    if set(pins)!=set(SPECS):raise ValueError('Both pilot manifest pins required')
    pages=[r for folder in SPECS for r in prepare_pilot(base,folder,pins[folder])]
    output.mkdir(parents=True,exist_ok=False)
    for doc in [s[0] for s in SPECS.values()]:
        rows=[r for r in pages if r['doc_id']==doc]
        folder=output/doc;folder.mkdir()
        meta=dict(doc_id=doc,source_pdf=rows[0]['source_pdf'],source_sha256=rows[0]['source_sha256'],page_count=6,
                  status='unapproved_normalized_pilot',manual_review_required=True,train_eligible=False,image_confirmed=False)
        body='\n\n'.join(f"<!-- tc_page: {r['page']} method: {r['method']} -->\n\n{r['text']}" for r in rows)
        (folder/'review-draft.md').write_text(build_markdown_file(meta,body),encoding='utf-8')
        (folder/'page-ledger.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in rows),encoding='utf-8')
    summary=dict(gate='BLOCKED_PENDING_USER_MANUAL_REVIEW',pages=12,documents=2,manual_review_required=True,train_admitted=0,
        inputs={k:v for r in pages for k,v in r['inputs'].items()},
        outputs={str(p.relative_to(output)):digest(p) for p in output.rglob('*') if p.is_file()})
    (output/'manifest.json').write_text(json.dumps(summary,indent=2)+'\n',encoding='utf-8')
    return summary


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base',type=Path,required=True);parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--pilot-pin',nargs=2,action='append',required=True,metavar=('FOLDER','SHA256'))
    args=parser.parse_args()
    result=normalize_pilots(args.base,args.output,dict(args.pilot_pin))
    print(json.dumps(dict(gate=result['gate'],pages=result['pages'],documents=result['documents'],train_admitted=0)))


if __name__=='__main__':main()
