"""Assemble a pinned, unapproved review manifest from three uniform draft roots."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from scripts.build_source_ocr_review_html import _read_pages
from tools.data.overlay_ocr_review_drafts import load_drafts,verify_file
from tools.data.build_full_source_review_html import preflight
from tools.data.overlay_current_ocr_cleanup import prepare_cleanup_page
from tools.ops.run_ocr_draft_cleanup import text_sha
from traffic_corpus.ingestion.gemini_ocr_review import OcrReviewError,_parse_json_content,validate_review
from traffic_corpus.ingestion.line_ocr_review import validate_line_review


def read(path):return json.loads(Path(path).read_text(encoding='utf-8'))
def digest(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def reviewer_record(row):
    record={key:row[key] for key in ('reviewer','provenance','reviewer_provenance','response_path','provenance_path') if key in row}
    # Explicit current-draft provenance takes priority over inherited historical
    # pilot metadata. Its packet is not an original-raw packet.
    if row.get('provenance')=='current_draft_cleanup_raw_response':
        required=('cleanup_binding_path','cleanup_packet_path','response_path','cleanup_checkpoint_path')
        paths={}
        for key in required:
            path=row.get(key)
            if type(path) is not str or path not in row.get('inputs',{}):
                raise ValueError('Current-draft cleanup provenance is not pinned')
            paths[key]=verify_file(path,row['inputs'][path]).resolve()
        if len({paths[key].parent for key in required[:3]})!=1:
            raise ValueError('Current-draft cleanup receipt directory mismatch')
        checkpoint=read(paths['cleanup_checkpoint_path'])
        if (checkpoint.get('schema_version')!='ocr-current-draft-cleanup-v1'
                or checkpoint.get('gate') not in ('PASS_CLEANUP_PROPOSALS_PENDING_SOURCE_REVIEW','STOP_NOT_MET_CLEANUP_PROTOCOL','STOP_TRANCHE_LIMIT')):
            raise ValueError('Current-draft cleanup checkpoint is not final')
        result=prepare_cleanup_page(paths['cleanup_binding_path'].parent)
        if (type(row.get('page')) is not int or row.get('page')!=result['page'] or row.get('doc_id')!=result['doc_id']
                or row.get('raw_text')!=result['original_raw_text'] or row.get('text')!=result['proposed_text']
                or row.get('source_sha256')!=result['source_sha256']
                or Path(row.get('source_pdf','')).resolve()!=Path(result['source_pdf']).resolve()
                or row.get('issues_offset_role')!='prior_current_draft'
                or row.get('issues_source_text_sha256')!=result['current_draft_sha256']
                or row.get('cleanup_proposed_text_sha256')!=text_sha(result['proposed_text'])
                or result['status']!='proposal_pending_source_review' or result['unresolved']!=0):
            raise ValueError('Current-draft cleanup row/packet/proposal mismatch')
        receipt=result['receipt_provenance']
        for key,name in (('cleanup_binding_path','binding'),('cleanup_packet_path','packet'),('response_path','response')):
            if paths[key]!=Path(receipt[name+'_path']).resolve() or row['inputs'][row[key]]!=receipt[name+'_sha256']:
                raise ValueError('Current-draft cleanup receipt selection mismatch')
        record.update({key:row[key] for key in required},actual_model=result['actual_model'],
            response_sha256=receipt['response_sha256'],packet_prompt_version=result['packet_prompt_version'],
            packet_text_role=result['packet_text_role'],issues_offset_role=row['issues_offset_role'])
        return 'Gemini current-draft cleanup raw receipt: '+result['actual_model'],record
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


def index_findings(findings):
    """Resolve source paths once; retain every occurrence's original index."""
    indexed={}
    for index,flag in enumerate(findings):
        page=flag.get('page')
        if page is not None and type(page) is not int:
            raise ValueError('Residual finding source/page invalid')
        source=str(Path(flag['source']).resolve())
        indexed.setdefault((source,page),[]).append((index,flag))
    return indexed


def page_findings(indexed,md,ledger,page):
    """Paths are already resolved by the per-document caller, not per flag."""
    items=[]
    for source in (str(md),str(ledger)):
        items.extend(indexed.get((source,None),()))
        items.extend(indexed.get((source,page),()))
    return sorted(items,key=lambda item:item[0])


def assemble(specs,output,*,expected_documents=18,expected_pages=1154):
    output=Path(output).resolve()
    if output.exists():raise ValueError('Create-only output exists')
    if len(specs)!=3 or len({str(Path(s['root']).resolve()) for s in specs})!=3:
        raise ValueError('Exactly three distinct uniform roots required')
    sources=[];inputs={};seen=set()
    # Invocation-local only: repeated per-page provenance must not rehash the
    # same immutable bytes thousands of times. Conflicting pins fail before
    # they can overwrite the aggregate chain. Publication still rehashes all.
    verified={}
    def pin(path,expected):
        resolved=Path(path).resolve();key=str(resolved)
        if key in inputs and inputs[key]!=expected:
            raise ValueError('Conflicting expected hash for '+key)
        inputs[key]=expected
        if key not in verified:
            verify_file(resolved,expected)
            verified[key]=expected
        elif verified[key]!=expected:
            raise ValueError('Conflicting expected hash for '+key)
        return resolved
    for spec in specs:
        root=Path(spec['root']).resolve()
        if output.is_relative_to(root) or root.is_relative_to(output):raise ValueError('Output overlaps inputs')
        manifest,docs=load_drafts(root,spec['root_manifest_sha256'])
        pin(root/'manifest.json',spec['root_manifest_sha256'])
        for name,sha in manifest['outputs'].items():pin(root/name,sha)
        for path,sha in manifest['inputs'].items():pin(path,sha)
        audit_path=pin(spec['audit_manifest'],spec['audit_manifest_sha256'])
        audit=read(audit_path)
        audit_inputs={str(Path(p).resolve()):sha for p,sha in audit['inputs'].items()}
        expected_audit_inputs={str(p.resolve()) for p in root.rglob('*') if p.is_file() and (p.suffix=='.md' or p.name=='page-ledger.jsonl')}
        if set(audit_inputs)!=expected_audit_inputs:raise ValueError('Residual audit missing/extra draft inputs')
        for path,sha in audit_inputs.items():pin(path,sha)
        findings_path=audit_path.parent/'findings.jsonl'
        findings_sha=spec.get('audit_findings_sha256') or audit.get('outputs',{}).get('findings.jsonl')
        if not findings_sha:raise ValueError('Pinned residual findings hash required')
        pin(findings_path,findings_sha)
        findings=[json.loads(line) for line in findings_path.read_text(encoding='utf-8').splitlines() if line.strip()]
        if type(audit.get('findings')) is not int or audit['findings']!=len(findings):
            raise ValueError('Residual finding count mismatch')
        finding_index=index_findings(findings)
        source_documents={str((root/doc/name).resolve()):(doc,len(rows))
            for doc,rows in docs.items() for name in ('review-draft.md','page-ledger.jsonl')}
        for (source,page),items in finding_index.items():
            if source not in audit_inputs:
                raise ValueError('Residual finding source/page invalid')
            if source not in source_documents:
                raise ValueError('Residual finding outside physical page inventory')
            source_doc,page_count=source_documents[source]
            if page is not None and not 1<=page<=page_count:
                raise ValueError('Residual finding outside physical page inventory')
            for _,flag in items:
                if flag.get('doc_id') is not None and flag['doc_id']!=source_doc:
                    raise ValueError('Residual finding document mismatch')
        for doc,rows in docs.items():
            if doc in seen:raise ValueError('Duplicate source document')
            seen.add(doc);md=(root/doc/'review-draft.md').resolve();ledger=(root/doc/'page-ledger.jsonl').resolve()
            meta,pages=_read_pages(md)
            if len({(r['source_pdf'],r['source_sha256']) for r in rows})!=1:raise ValueError('Mixed physical PDF rows')
            for row in rows:
                for path,sha in row['inputs'].items():pin(path,sha)
            page_rows=[]
            for row in rows:
                reviewer,record=reviewer_record(row)
                indexed_flags=page_findings(finding_index,md,ledger,row['page'])
                flags=[flag for _,flag in indexed_flags]
                risk,reasons=page_priority(row,flags)
                page_rows.append(dict(page=row['page'],reviewer=reviewer,reviewer_provenance=record,unresolved=row['unresolved'],risk=risk,
                    flag_summary=reasons,reason='Priority only; source cleanup and user manual review remain required.',
                    raw_text=row['raw_text'],raw_text_sha256=hashlib.sha256(row['raw_text'].encode('utf-8')).hexdigest(),
                    audit_refs=[dict(path=str(findings_path),sha256=findings_sha,index=index) for index,_ in indexed_flags]))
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
