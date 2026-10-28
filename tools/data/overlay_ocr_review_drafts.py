"""Create-only revision overlay of unapproved OCR drafts, never admission."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from scripts.build_source_ocr_review_html import _read_pages
from tools.data.build_line_review_drafts import digest, read, prepare_page
from traffic_corpus.ingestion.frontmatter import build_markdown_file
from traffic_corpus.ingestion.ocr_v2 import _page_png


def verify_file(path, expected):
    path=Path(path)
    if not path.is_file() or digest(path)!=expected:
        raise ValueError('Pinned file hash mismatch: '+str(path))
    return path


def load_drafts(root, expected_manifest):
    root=Path(root).resolve()
    manifest_path=verify_file(root/'manifest.json',expected_manifest)
    manifest=read(manifest_path)
    if manifest.get('train_admitted')!=0 or type(manifest.get('train_admitted')) is not int:
        raise ValueError('Only unapproved source drafts may be overlaid')
    outputs=manifest['outputs']
    actual={str(p.relative_to(root)) for p in root.rglob('*') if p.is_file() and p!=manifest_path}
    if set(outputs)!=actual:
        raise ValueError('Draft root contains unpinned or missing files')
    for name,sha in outputs.items():
        path=(root/name).resolve()
        if not path.is_relative_to(root):
            raise ValueError('Draft output path escapes root')
        verify_file(path,sha)
    for path,sha in manifest['inputs'].items():
        verify_file(path,sha)
    docs={}
    for ledger_path in sorted(root.glob('*/page-ledger.jsonl')):
        rows=[json.loads(x) for x in ledger_path.read_text(encoding='utf-8').splitlines() if x.strip()]
        metadata,pages=_read_pages(ledger_path.parent/'review-draft.md')
        if not rows or metadata.get('doc_id')!=rows[0]['doc_id']:
            raise ValueError('Draft document identity mismatch')
        doc=rows[0]['doc_id']
        if doc in docs or [r['page'] for r in rows]!=list(range(1,len(rows)+1)) or set(pages)!=set(range(1,len(rows)+1)):
            raise ValueError('Draft page coverage mismatch')
        for row in rows:
            if (row['doc_id']!=doc or type(row['page']) is not int or type(row.get('raw_text')) is not str
                    or type(row.get('train_admitted')) is not int or row['train_admitted']!=0 or row.get('manual_review_required') is not True
                    or pages[row['page']]['text']!=row['text'].strip()):
                raise ValueError('Draft ledger/text identity mismatch')
        docs[doc]=rows
    if sum(len(v) for v in docs.values())!=manifest['pages'] or len(docs)!=manifest['documents']:
        raise ValueError('Draft manifest coverage mismatch')
    return manifest,docs


def verify_overlay_identity(current, incoming):
    for key in ['doc_id','page','source_sha256','raw_text']:
        if type(current.get(key)) is not type(incoming.get(key)) or current[key]!=incoming[key]:
            raise ValueError('Overlay source/page/raw identity mismatch: '+key)
    if Path(current['source_pdf']).resolve()!=Path(incoming['source_pdf']).resolve():
        raise ValueError('Overlay PDF path mismatch')
    verify_file(current['source_pdf'],current['source_sha256'])


def codex_page(proposal_path, provenance_path, expected_provenance):
    proposal_path=Path(proposal_path).resolve()
    provenance_path=verify_file(provenance_path,expected_provenance).resolve()
    provenance=read(provenance_path)
    verify_file(proposal_path,provenance['proposal_sha256'])
    if type(provenance.get('train_admitted')) is not int or provenance['train_admitted']!=0 or provenance.get('status')!='proposal_pending_user_manual_review' or not str(provenance.get('reviewer','')).startswith('Codex'):
        raise ValueError('Codex artifact is not a pending source proposal')
    binding=provenance['source_binding'];doc,page=binding['doc_id'],binding['page']
    if type(doc) is not str or type(page) is not int or page<1 or provenance['doc_id']!=doc or type(provenance['page']) is not int or provenance['page']!=page:
        raise ValueError('Codex source/page identity mismatch')
    inputs={str(provenance_path):expected_provenance,str(proposal_path):provenance['proposal_sha256']}
    for name,sha_name in [('source_pdf','source_sha256'),('raw_path','raw_sha256'),
                          ('manifest_path','manifest_sha256'),('ledger_path','ledger_sha256')]:
        path=verify_file(binding[name],binding[sha_name])
        inputs[str(path.resolve())]=binding[sha_name]
    raw=read(binding['raw_path'])
    if raw.get('doc_id')!=doc or type(raw.get('page')) is not int or raw['page']!=page:
        raise ValueError('Codex raw identity mismatch')
    source_manifest=read(binding['manifest_path'])
    source_docs=[d for d in source_manifest['documents'] if d.get('doc_id')==doc and d.get('source_sha256')==binding['source_sha256']]
    if len(source_docs)!=1 or type(source_docs[0].get('pages')) is not int or page>source_docs[0]['pages']:
        raise ValueError('Codex source manifest identity mismatch')
    metadata,pages=_read_pages(proposal_path)
    if metadata.get('doc_id')!=doc or type(metadata.get('page')) is not int or metadata['page']!=page or set(pages)!={page}:
        raise ValueError('Codex Markdown identity mismatch')
    # Explicitly reject the superseded p106 v1, whose extra filler was corrected.
    if doc=='ND-158-2024-PART1' and page==106 and provenance.get('revision')!='v2':
        raise ValueError('ND158 p106 requires the source-corrected v2 proposal')
    render=provenance['render']
    if type(render.get('physical_page')) is not int or render['physical_page']!=page or type(render.get('dpi')) is not int:
        raise ValueError('Codex rendered page identity mismatch')
    image=verify_file(render['path'],render['sha256'])
    if hashlib.sha256(_page_png(Path(binding['source_pdf']),page,dpi=render['dpi'])).hexdigest()!=render['sha256']:
        raise ValueError('Codex render/PDF mismatch')
    inputs[str(image.resolve())]=render['sha256']
    for path,sha in provenance.get('preserved_inputs',{}).items():
        verify_file(path,sha);inputs[str(Path(path).resolve())]=sha
    return dict(doc_id=doc,page=page,source_pdf=binding['source_pdf'],source_sha256=binding['source_sha256'],
        raw_text=raw['text'],text=pages[page]['text'],method=raw['method'],issues=[],unresolved=0,
        status='proposal_pending_user_manual_review',reviewer=provenance['reviewer'],
        provenance='codex_source_image_proposal',provenance_path=str(provenance_path),inputs=inputs,
        manual_review_required=True,train_admitted=0,image_confirmed=False)


def overlay_drafts(root, output, expected_manifest, *, line_root=None,
                   expected_line_checkpoint=None, codex=()):
    root,output=Path(root).resolve(),Path(output).resolve()
    if output.exists() or root==output or root in output.parents or output in root.parents:
        raise ValueError('Overlay output must be a new sibling revision')
    manifest,docs=load_drafts(root,expected_manifest)
    changes=[]
    if line_root:
        line_root=Path(line_root).resolve()
        checkpoint_path=verify_file(line_root/'checkpoint.json',expected_line_checkpoint)
        checkpoint=read(checkpoint_path)
        if checkpoint.get('gate')=='RUNNING':
            raise ValueError('Cannot overlay active review inputs')
        folders=sorted(p.parent for p in line_root.glob('*/p*/source-binding.json'))
        if not folders:
            raise ValueError('No sparse line pages')
        for folder in folders:
            row=prepare_page(folder)
            if row['status']!='proposal_pending_source_review' or row['verdict']=='uncertain':
                raise ValueError('Sparse review page lacks a resolved provider proposal')
            row['inputs'][str(checkpoint_path.resolve())]=expected_line_checkpoint
            row['provenance']='new_line_raw_response';row['reviewer']='Gemini raw-response revalidation'
            changes.append(row)
    for proposal,provenance,sha in codex:
        changes.append(codex_page(proposal,provenance,sha))
    if not changes or len({(r['doc_id'],r['page']) for r in changes})!=len(changes):
        raise ValueError('No overlay pages or duplicate overlay identity')
    for incoming in changes:
        doc,page=incoming['doc_id'],incoming['page']
        if doc not in docs or type(page) is not int or not 1<=page<=len(docs[doc]):
            raise ValueError('Overlay target page missing')
        current=docs[doc][page-1]
        verify_overlay_identity(current,incoming)
        history=current.get('overlay_history',[])+[dict(parent_manifest_sha256=expected_manifest,prior_ledger=current)]
        # Preserve prior flags where a full-page Codex artifact has no automatic flags.
        docs[doc][page-1]={**current,**{k:v for k,v in incoming.items() if k!='inputs'},
            'inputs':{**current['inputs'],**incoming['inputs']},'overlay_history':history,
            'manual_review_required':True,'train_admitted':0,'image_confirmed':False}
    output.mkdir(parents=True,exist_ok=False)
    for doc,rows in docs.items():
        folder=output/doc;folder.mkdir()
        metadata=dict(doc_id=doc,source_pdf=rows[0]['source_pdf'],source_sha256=rows[0]['source_sha256'],
                      page_count=len(rows),status='unapproved_overlay_draft',manual_review_required=True,
                      train_eligible=False,image_confirmed=False)
        body='\n\n'.join(f"<!-- tc_page: {r['page']} method: {r['method']} -->\n\n{r['text']}" for r in rows)
        (folder/'review-draft.md').write_text(build_markdown_file(metadata,body),encoding='utf-8')
        (folder/'page-ledger.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in rows),encoding='utf-8')
    rows=[r for values in docs.values() for r in values]
    summary=dict(gate='BLOCKED_PENDING_SOURCE_CLEANUP_AND_MANUAL_REVIEW',pages=len(rows),documents=len(docs),
        overlays=[dict(doc_id=r['doc_id'],page=r['page'],reviewer=r['reviewer']) for r in changes],
        inputs={str(root/'manifest.json'):expected_manifest,**{k:v for r in rows for k,v in r['inputs'].items()}},
        outputs={str(p.relative_to(output)):digest(p) for p in output.rglob('*') if p.is_file()},
        manual_review_required=True,train_admitted=0)
    (output/'manifest.json').write_text(json.dumps(summary,indent=2)+'\n',encoding='utf-8')
    return summary


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path,required=True);parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--expected-manifest-sha256',required=True)
    parser.add_argument('--line-root',type=Path);parser.add_argument('--expected-line-checkpoint-sha256')
    parser.add_argument('--codex',nargs=3,action='append',default=[],metavar=('PROPOSAL','PROVENANCE','SHA256'))
    args=parser.parse_args()
    result=overlay_drafts(args.root,args.output,args.expected_manifest_sha256,line_root=args.line_root,
        expected_line_checkpoint=args.expected_line_checkpoint_sha256,codex=args.codex)
    print(json.dumps(dict(gate=result['gate'],pages=result['pages'],documents=result['documents'],
                         overlays=len(result['overlays']),train_admitted=0,manifest=str(args.output/'manifest.json'))))


if __name__=='__main__':main()
