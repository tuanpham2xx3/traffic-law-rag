"""Assemble a pinned, unapproved review manifest from three uniform draft roots."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from scripts.build_source_ocr_review_html import _read_pages
from tools.data.overlay_ocr_review_drafts import load_drafts,verify_file
from tools.data.build_full_source_review_html import preflight
from traffic_corpus.ingestion.gemini_ocr_review import OcrReviewError,_parse_json_content,validate_review
from traffic_corpus.ingestion.line_ocr_review import validate_line_review


def read(path):return json.loads(Path(path).read_text(encoding='utf-8'))
def digest(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def reviewer_record(row):
    record={key:row[key] for key in ('reviewer','provenance','reviewer_provenance','response_path','provenance_path') if key in row}
    if row.get('reviewer_provenance'):
        return str(row.get('reviewer') or 'Historical pilot provenance; see pinned page record'),record
    if row.get('reviewer') and str(row.get('reviewer')).startswith('Codex'):
        if row.get('provenance')!='codex_source_image_proposal' or not row.get('provenance_path'):
            raise ValueError('Codex reviewer lacks source provenance')
        if row['provenance_path'] not in row['inputs']:
            raise ValueError('Codex provenance is not pinned')
        provenance=read(row['provenance_path'])
        if provenance.get('reviewer')!=row['reviewer'] or provenance.get('doc_id')!=row['doc_id'] or provenance.get('page')!=row['page']:
            raise ValueError('Codex reviewer provenance mismatch')
        return row['reviewer'],record
    inputs=row['inputs'];packets=[]
    for path in inputs:
        if Path(path).name=='source-packet.json':
            packet=read(path)
            if packet.get('doc_id')==row['doc_id'] and packet.get('page')==row['page'] and packet.get('text')==row['raw_text']:
                packets.append(packet)
    candidates=[row['response_path']] if row.get('response_path') else [p for p in inputs if p.endswith('.response.json')]
    for path in candidates:
        if path not in inputs:raise ValueError('Reviewer response is not pinned')
        try:
            response=read(path)
            value=_parse_json_content(response['choices'][0]['message']['content'])
            if response.get('model')!='gemini-3.8-flash-n':continue
            if type(value.get('page')) is not int or type(value.get('doc_id')) is not str:continue
            if 'packet_id' in value:
                if not any(_valid_line(value,p) for p in packets):continue
            else:validate_review(value,doc_id=row['doc_id'],page=row['page'],text=row['raw_text'])
            record.update(response_path=path,response_sha256=inputs[path],actual_model=response['model'])
            return 'Gemini raw receipt: '+response['model'],record
        except (OcrReviewError,ValueError,KeyError,TypeError,IndexError):continue
    raise ValueError('No verifiable reviewer provenance for page')


def _valid_line(value,packet):
    try:validate_line_review(value,packet);return True
    except ValueError:return False


def page_priority(row,flags):
    reasons=sorted(set(f['reason'] for f in flags))
    issues=row.get('issues',[])
    numeric=any(i.get('numeric_change') is True or i.get('protected_change') is True for i in issues)
    unresolved=row.get('unresolved')
    if type(unresolved) is not int or unresolved<0:raise ValueError('Invalid unresolved count')
    high=unresolved>0 or row.get('verdict')=='uncertain' or str(row.get('status','')).startswith('blocked') or numeric
    high=high or any(any(word in reason for word in ('unicode','mojibake','garbage','table_','unresolved','blocked','numeric')) for reason in reasons)
    layout=any((row.get('flags') or {}).get(k) is True for k in ('table','form'))
    risk='high' if high else 'medium' if reasons or layout else 'low'
    if numeric:reasons.append('numeric_protected_edit_requires_source_review')
    if layout:reasons.append('table_or_form_layout_requires_source_review')
    return risk,sorted(set(reasons))


def assemble(specs,output,*,expected_documents=18,expected_pages=1154):
    output=Path(output).resolve()
    if output.exists():raise ValueError('Create-only output exists')
    if len(specs)!=3 or len({str(Path(s['root']).resolve()) for s in specs})!=3:
        raise ValueError('Exactly three distinct uniform roots required')
    sources=[];inputs={};seen=set()
    for spec in specs:
        root=Path(spec['root']).resolve()
        if output.is_relative_to(root) or root.is_relative_to(output):raise ValueError('Output overlaps inputs')
        manifest,docs=load_drafts(root,spec['root_manifest_sha256'])
        inputs[str(root/'manifest.json')]=spec['root_manifest_sha256']
        inputs.update({str((root/p).resolve()):sha for p,sha in manifest['outputs'].items()})
        inputs.update(manifest['inputs'])
        audit_path=verify_file(spec['audit_manifest'],spec['audit_manifest_sha256']).resolve()
        audit=read(audit_path)
        audit_inputs={str(Path(p).resolve()):sha for p,sha in audit['inputs'].items()}
        expected_audit_inputs={str(p.resolve()) for p in root.rglob('*') if p.is_file() and (p.suffix=='.md' or p.name=='page-ledger.jsonl')}
        if set(audit_inputs)!=expected_audit_inputs:raise ValueError('Residual audit missing/extra draft inputs')
        for path,sha in audit_inputs.items():verify_file(path,sha)
        findings_path=audit_path.parent/'findings.jsonl'
        findings_sha=spec.get('audit_findings_sha256') or audit.get('outputs',{}).get('findings.jsonl')
        if not findings_sha:raise ValueError('Pinned residual findings hash required')
        verify_file(findings_path,findings_sha)
        findings=[json.loads(line) for line in findings_path.read_text(encoding='utf-8').splitlines() if line.strip()]
        if type(audit.get('findings')) is not int or audit['findings']!=len(findings):
            raise ValueError('Residual finding count mismatch')
        inputs.update({str(audit_path):spec['audit_manifest_sha256'],str(findings_path):findings_sha})
        for flag in findings:
            if str(Path(flag['source']).resolve()) not in audit_inputs or flag.get('page') is not None and type(flag['page']) is not int:
                raise ValueError('Residual finding source/page invalid')
            matching=[(doc,rows) for doc,rows in docs.items() if Path(flag['source']).resolve().parent==root/doc]
            if len(matching)!=1 or flag.get('page') is not None and not 1<=flag['page']<=len(matching[0][1]):
                raise ValueError('Residual finding outside physical page inventory')
            if flag.get('doc_id') is not None and flag['doc_id']!=matching[0][0]:
                raise ValueError('Residual finding document mismatch')
        for doc,rows in docs.items():
            if doc in seen:raise ValueError('Duplicate source document')
            seen.add(doc);md=root/doc/'review-draft.md';ledger=root/doc/'page-ledger.jsonl'
            meta,pages=_read_pages(md)
            if len({(r['source_pdf'],r['source_sha256']) for r in rows})!=1:raise ValueError('Mixed physical PDF rows')
            for row in rows:
                for path,sha in row['inputs'].items():verify_file(path,sha);inputs[path]=sha
            page_rows=[]
            for row in rows:
                reviewer,record=reviewer_record(row)
                flags=[f for f in findings if Path(f['source']).resolve() in (md.resolve(),ledger.resolve()) and f.get('page') in (None,row['page'])]
                risk,reasons=page_priority(row,flags)
                page_rows.append(dict(page=row['page'],reviewer=reviewer,reviewer_provenance=record,unresolved=row['unresolved'],risk=risk,
                    flag_summary=reasons,reason='Priority only; source cleanup and user manual review remain required.',
                    raw_text=row['raw_text'],raw_text_sha256=hashlib.sha256(row['raw_text'].encode('utf-8')).hexdigest(),
                    audit_refs=[dict(path=str(findings_path),sha256=findings_sha,index=findings.index(f)) for f in flags]))
            sources.append(dict(doc_id=doc,draft_path=str(md),draft_sha256=digest(md),source_pdf=rows[0]['source_pdf'],
                source_sha256=rows[0]['source_sha256'],page_count=len(rows),pages=page_rows,
                audit_manifest=str(audit_path),audit_manifest_sha256=spec['audit_manifest_sha256'],
                page_ledger=str(ledger),page_ledger_sha256=digest(ledger)))
    if len(sources)!=expected_documents or sum(s['page_count'] for s in sources)!=expected_pages:raise ValueError('Expected physical source/page coverage not met')
    manifest=dict(schema_version='full-source-review-input-v1',stage='unapproved_source_review',manual_review_required=True,train_admitted=0,
                  clean_certified=False,risk_meaning='Review priority only; low does not certify clean.',sources=sources,inputs=inputs)
    # Validate final builder contract before exposing the create-only output.
    import tempfile
    with tempfile.TemporaryDirectory() as temporary:
        path=Path(temporary)/'manifest.json';path.write_text(json.dumps(manifest,ensure_ascii=False),encoding='utf-8')
        preflight(path,digest(path),expected_files=expected_documents,expected_pages=expected_pages)
    if any(Path(p).resolve().is_relative_to(output) for p in inputs):raise ValueError('Output contains input')
    for path,sha in inputs.items():verify_file(path,sha)
    output.mkdir(parents=True,exist_ok=False)
    target=output/'full-source-review-manifest.json'
    target.write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    return dict(path=str(target),sha256=digest(target),documents=len(sources),pages=expected_pages,train_admitted=0)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--roots-spec',type=Path,required=True);parser.add_argument('--roots-spec-sha256',required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();verify_file(args.roots_spec,args.roots_spec_sha256)
    print(json.dumps(assemble(read(args.roots_spec)['roots'],args.output)))


if __name__=='__main__':main()
