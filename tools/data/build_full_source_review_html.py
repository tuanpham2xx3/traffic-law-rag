"""Build an unapproved full-page PDF/text review UI from a pinned source manifest."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path

import fitz

from scripts.build_source_ocr_review_html import _read_pages,build_payload,HTML_TEMPLATE


def digest(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def read(path):return json.loads(Path(path).read_text(encoding='utf-8'))


def preflight(manifest_path,manifest_sha256,*,expected_files=18,expected_pages=1154):
    manifest_path=Path(manifest_path).resolve()
    if digest(manifest_path)!=manifest_sha256:raise ValueError('Pinned manifest hash mismatch')
    manifest=read(manifest_path)
    if manifest.get('stage')!='unapproved_source_review' or manifest.get('train_admitted')!=0 or type(manifest.get('train_admitted')) is not int:
        raise ValueError('Explicit unapproved stage/train0 required')
    sources=manifest.get('sources')
    if type(sources) is not list or len(sources)!=expected_files:raise ValueError('Physical source count mismatch')
    inputs={str(manifest_path):manifest_sha256};queue=[];seen=set();pdfs=set();total_unresolved=0
    # Scoped to this preflight only. The same root audit is referenced by many
    # documents; do not rehash its full input chain once per source. The builder
    # still independently rehashes every unique pin immediately before publish.
    verified={str(manifest_path):manifest_sha256}
    def pin(path,sha):
        path=Path(path).resolve()
        key=str(path)
        if key in inputs and inputs[key]!=sha:
            raise ValueError('Conflicting expected hash for '+key)
        if key not in verified:
            if digest(path)!=sha:raise ValueError('Pinned input hash mismatch: '+key)
            verified[key]=sha
        elif verified[key]!=sha:
            raise ValueError('Conflicting expected hash for '+key)
        inputs[key]=sha
        return path
    if type(manifest.get('inputs')) is not dict:
        raise ValueError('Top-level pinned inputs required')
    for path,sha in manifest['inputs'].items():pin(path,sha)
    for source in sources:
        md=pin(source['draft_path'],source['draft_sha256'])
        pdf=pin(source['source_pdf'],source['source_sha256'])
        if source['source_sha256'] in pdfs:raise ValueError('Duplicate physical PDF')
        pdfs.add(source['source_sha256'])
        audit=pin(source['audit_manifest'],source['audit_manifest_sha256'])
        audit_data=read(audit)
        if type(audit_data.get('inputs')) is not dict or str(md) not in audit_data['inputs']:
            raise ValueError('Audit does not bind this draft')
        for path,sha in audit_data['inputs'].items():pin(path,sha)
        metadata,pages=_read_pages(md)
        if metadata.get('doc_id')!=source['doc_id'] or metadata.get('source_sha256')!=source['source_sha256']:
            raise ValueError('Draft/source metadata mismatch')
        if not str(metadata.get('status','')).startswith(('unapproved','proposal_pending')):
            raise ValueError('Draft must remain unapproved')
        metadata_pdf=Path(str(metadata.get('source_pdf','')))
        if not metadata_pdf.is_absolute():metadata_pdf=manifest_path.parent/metadata_pdf
        if metadata_pdf.resolve()!=pdf:raise ValueError('Draft PDF path mismatch')
        with fitz.open(pdf) as physical:count=len(physical)
        if type(source.get('page_count')) is not int or count!=source['page_count']:raise ValueError('Physical page count mismatch')
        text=md.read_text(encoding='utf-8')
        marker_ids=[int(x) for x in re.findall(r'<!--\s*tc_page:\s*(\d+)\s+method:',text)]
        if sorted(marker_ids)!=list(range(1,count+1)) or sorted(pages)!=list(range(1,count+1)):
            raise ValueError('Missing or duplicate physical page markers')
        rows=source.get('pages')
        if type(rows) is not list or any(type(r.get('page')) is not int for r in rows) or sorted(r['page'] for r in rows)!=list(range(1,count+1)):
            raise ValueError('Per-page provenance coverage mismatch')
        for row in rows:
            page=row['page'];identity=(source['doc_id'],page)
            if identity in seen:raise ValueError('Duplicate document/page')
            seen.add(identity)
            if type(row.get('reviewer')) is not str or not row['reviewer'].strip() or type(row.get('unresolved')) is not int or row['unresolved']<0:
                raise ValueError('Per-page reviewer/unresolved required')
            if row.get('risk') not in ('high','medium','low') or type(row.get('risk')) is not str:
                raise ValueError('Per-page risk must be high/medium/low')
            flag_summary=row.get('flag_summary',[])
            reason=row.get('reason','')
            if type(flag_summary) is not list or any(type(flag) is not str for flag in flag_summary) or type(reason) is not str:
                raise ValueError('Invalid per-page reason/flag summary')
            if not pages[page]['text'].strip():raise ValueError('Empty review page')
            current=pages[page]['text']
            raw=row.get('raw_text')
            if raw is not None:
                if type(raw) is not str or hashlib.sha256(raw.encode('utf-8')).hexdigest()!=row.get('raw_text_sha256'):
                    raise ValueError('Raw page text hash required')
                original=raw
                raw_note='Raw OCR supplied and hash verified.' if raw.strip() else 'Original raw OCR is empty; hash verified. This does not establish that the PDF page is blank.'
            else:
                original=current
                raw_note='Original raw OCR not supplied; left panel repeats the current draft, not an independent raw source.'
            total_unresolved+=row['unresolved']
            queue.append(dict(source_md=str(md),doc_id=source['doc_id'],page=page,type='page_review',original=original,suggestion=current,
                              status='pending_manual_review',reviewer=row['reviewer'],unresolved=row['unresolved'],raw_available=raw is not None,
                              risk=row['risk'],flag_summary=flag_summary,
                              reason=f"Reviewer: {row['reviewer']}; unresolved: {row['unresolved']}. Flags: {', '.join(flag_summary)}. {reason} {raw_note} Risk is review priority only, not a clean verdict. Full-page source review required."))
    if len(queue)!=expected_pages:raise ValueError('Total physical page count mismatch')
    return queue,inputs,total_unresolved


def build_html(manifest_path,manifest_sha256,output,*,expected_files=18,expected_pages=1154):
    output=Path(output).resolve();manifest_path=Path(manifest_path).resolve()
    if output.exists():raise ValueError('Create-only output exists')
    queue,inputs,unresolved=preflight(manifest_path,manifest_sha256,expected_files=expected_files,expected_pages=expected_pages)
    source_specs=read(manifest_path)['sources']
    protected_roots=[Path(s['draft_path']).resolve().parent for s in source_specs]+[Path(s['audit_manifest']).resolve().parent for s in source_specs]
    protected_roots += [Path(s['page_ledger']).resolve().parent.parent for s in source_specs if s.get('page_ledger')]
    if any(Path(path).is_relative_to(output) for path in inputs) or any(output.is_relative_to(root) for root in protected_roots):
        raise ValueError('Output must be separate from draft/audit/PDF inputs')
    output.mkdir(parents=True,exist_ok=False)
    queue_path=output/'review-queue.jsonl'
    queue_path.write_text(''.join(json.dumps(row,ensure_ascii=False)+'\n' for row in queue),encoding='utf-8')
    summary=dict(schema_version='full-source-review-html-v1',stage='unapproved_source_review',gate='PENDING_CLEANUP_AND_USER_MANUAL_REVIEW',
                 source_files=expected_files,pages=expected_pages,review_queue=len(queue),unresolved=unresolved,
                 manual_review_required=True,train_admitted=0,clean_certified=False,inputs=inputs,output_root=str(output))
    summary_path=output/'manifest.json';summary_path.write_text(json.dumps(summary,indent=2)+'\n',encoding='utf-8')
    html=output/'ocr-review.html'
    payload=build_payload(Path.cwd().resolve(),queue_path,summary_path,html)
    if len(payload['pages'])!=expected_pages or any(not p['pdf_href'] or not p['text'] for p in payload['pages'].values()):raise ValueError('HTML page binding mismatch')
    provenance={(row['doc_id'],row['page']):row for row in queue}
    for issue in payload['issues']:
        row=provenance[(issue['doc_id'],issue['page'])]
        issue.update(reviewer=row['reviewer'],unresolved=row['unresolved'],raw_available=row['raw_available'],risk=row['risk'],flag_summary=row['flag_summary'])
    payload['stats']['high_risk_issues']=sum(issue['risk']=='high' for issue in payload['issues'])
    payload['stats']['high_risk_pages']=len({issue['page_key'] for issue in payload['issues'] if issue['risk']=='high'})
    template=HTML_TEMPLATE.replace('Gemini đề xuất','Bản đang duyệt').replace('OCR hiện tại','Bản nguồn OCR').replace('Các đề xuất của Gemini/9Router chỉ là gợi ý.','Các đề xuất chỉnh sửa chỉ là gợi ý; bản đối chiếu này chưa được duyệt và chưa chứng nhận sạch.')
    template=template.replace('const pageSize = 30;','const pageSize = 1;')
    template=template.replace('<h3>Bản nguồn OCR</h3>','<h3>${issue.raw_available?"Bản nguồn OCR":"Chưa cung cấp OCR gốc — lặp bản đang duyệt"}</h3>')
    template=template.replace('${esc(issue.folder)} · confidence','Reviewer: ${esc(issue.reviewer)} · unresolved: ${esc(issue.unresolved)} · ${esc(issue.folder)} · confidence')
    template=template.replace('<div class="reason">Lý do giữ lại:', '<div class="pdf-preview">${page.pdf_href?`<iframe src="${esc(page.pdf_href)}" title="PDF nguồn trang ${esc(issue.page)}" loading="lazy"></iframe>`:""}</div><div class="reason">Lý do giữ lại:')
    template=template.replace('</style>','.pdf-preview iframe { width:100%; height:720px; border:1px solid #c9d6d2; margin-top:12px; } .box pre { max-height:560px; } </style>')
    encoded=json.dumps(payload,ensure_ascii=False,separators=(',',':')).replace('<','\\u003c').replace('>','\\u003e').replace('&','\\u0026')
    for path,sha in inputs.items():
        if digest(path)!=sha:raise ValueError('Pinned input changed before HTML publication')
    html.write_text(template.replace('/*DATA*/',encoded),encoding='utf-8')
    return summary


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest',type=Path,required=True);parser.add_argument('--manifest-sha256',required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();print(json.dumps(build_html(args.manifest,args.manifest_sha256,args.output)))


if __name__=='__main__':main()
