"""Audit appendix relation scope independently from replacement-payload fidelity.

The reviewed operation-to-payload mapping below is source-derived, not a table
OCR certification. Outputs are create-only and never update corpus editions.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from collections import Counter
from pathlib import Path


ROOT=Path(__file__).resolve().parents[2]
BASE=ROOT/'reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1'
REGISTRY=BASE/'integrated-v5/audit/normalized-registry.json'
MANIFEST=ROOT/'reports/reranker-balanced-v1/full-source-review-input-v2/full-source-review-manifest.json'


def sha(value):
    return hashlib.sha256(value if isinstance(value,bytes) else value.encode('utf-8')).hexdigest()


def norm(value):
    return ' '.join(value.split())


def replacement_payload(edge):
    """Exact new payload identity from the source's operative clause."""
    doc=edge['source_doc']; target=edge['target_provisions'][0]
    if edge['operation']=='repeals': return None
    if doc=='ND-236-2026': return target
    if doc=='TT-13-2025-BCA':
        match=re.fullmatch(r'Mẫu(01|02|03|05)',target)
        if not match: raise ValueError('unreviewed_tt13_target:'+target)
        return 'Mẫu số '+match[1]+'/73'
    if doc=='TT-17-2026-BXD':
        return {'Phụ lục XXVIII':'Phụ lục I','Phụ lục XXIX':'Phụ lục II',
            'Phụ lục I':'Phụ lục III','Phụ lục II':'Phụ lục IV',
            'Phụ lục XV':'Phụ lục V','Phụ lục XVI':'Phụ lục VI',
            'Phụ lục XIX':'Phụ lục VII','Mẫu số 2 Phụ lục XXII':'Phụ lục VIII',
            'Phụ lục XXVII':'Phụ lục IX'}[target]
    if doc=='TT-19-2026-BXD':
        number={'Phụ lục I':1,'Phụ lục II':2,'Phụ lục III':3,'Phụ lục IV':4,
            'Phụ lục XII':5,'Phụ lục XVI':6}[target]
        return f'Phụ lục số {number:02d}'
    if doc=='ND-218-2026':
        if edge['operation']=='amends': return 'phần Hướng dẫn Phụ lục II (nội dung thay đổi nằm trong Điều 37)'
        if target=='Phụ lục I': return target
        match=re.fullmatch(r'Mẫu số (\d+) Phụ lục (VII|VIII|IX|X|XI|XII)',target)
        if not match: raise ValueError('unreviewed_nd218_target:'+target)
        return 'Mẫu số '+match[1]+' Phụ lục '+{'VII':'II','VIII':'III','IX':'IV','X':'V','XI':'VI','XII':'VII'}[match[2]]
    if doc=='ND-220-2026': return target
    raise ValueError('unsupported_appendix_source:'+doc)


def verify_evidence(edge):
    evidence=edge['evidence']; path=Path(evidence['snapshot_path'])
    if sha(path.read_bytes())!=evidence['snapshot_sha256']: raise ValueError('snapshot_hash_mismatch:'+edge['edge_id'])
    quote=edge['operative_quote']
    if sha(quote)!=edge['operative_quote_sha256']: raise ValueError('quote_hash_mismatch:'+edge['edge_id'])
    if evidence['mode']=='text_snapshot':
        text_path=Path(evidence['text_path']); text=text_path.read_text(encoding='utf-8')
        actual=sha(text) if evidence.get('text_hash_mode')=='utf8_text' else sha(text_path.read_bytes())
        if actual!=evidence['text_sha256'] or quote not in text: raise ValueError('quote_source_mismatch:'+edge['edge_id'])
        return 'exact_official_text_quote'
    if evidence['mode']=='pdf_text':
        packet=Path(evidence['page_text_path'])
        if sha(packet.read_bytes())!=evidence['page_text_sha256']:raise ValueError('page_packet_hash_mismatch')
        pages=json.loads(packet.read_text(encoding='utf-8'))
        visible=' '.join(p['text'] for p in pages if p['physical_page'] in edge['physical_pages'])
        if norm(quote) not in norm(visible):raise ValueError('quote_not_visible_on_stated_page')
        return 'exact_normalized_pdf_text_quote'
    if evidence['mode']=='source_image':
        images=evidence.get('reviewed_images') or []
        if not images:raise ValueError('source_image_bindings_missing')
        for image in images:
            if sha(Path(image['path']).read_bytes())!=image['sha256']:raise ValueError('reviewed_image_hash_mismatch')
        return 'pinned_previous_visual_review_plus_scope_audit'
    raise ValueError('unsupported_source_evidence')


def payload_candidates(doc,payload,sources):
    if payload is None:return []
    result=[]
    for source in sources:
        if source['doc_id']!=doc and not source['doc_id'].startswith(doc+'-PART'):continue
        draft=Path(source['draft_path']); raw=draft.read_bytes()
        if sha(raw)!=source['draft_sha256']:raise ValueError('draft_pin_mismatch')
        text=draft.read_text(encoding='utf-8')
        # Each appendix header determines a scope. Form TOC lines are candidates
        # too and remain explicitly marked; no unreviewed location is certified.
        appendix=None; page=None; offset=0
        form=re.search(r'Mẫu số (\d+)(/\d+)?',payload)
        appendix_match=re.search(r'Phụ lục(?: số)? ([IVXLCDM]+|\d+)',payload)
        wanted_appendix=appendix_match[1] if appendix_match else None
        for line in text.splitlines(keepends=True):
            pm=re.search(r'tc_page:\s*(\d+)',line)
            if pm:page=int(pm[1])
            heading=re.match(r'^\s*(?:#{1,6}\s*|\*\*)?Phụ lục(?: số)? ([IVXLCDM]+|\d+)\b',line,re.I)
            if heading:appendix=heading[1]
            accepted=False
            if form:
                fm=re.match(r'^\s*(?:#{1,6}\s*|\*\*)?Mẫu số\s*(\d+)(/\d+)?\b',line,re.I)
                accepted=bool(fm and int(fm[1])==int(form[1]) and (not form[2] or fm[2]==form[2]) and (not wanted_appendix or appendix==wanted_appendix))
            elif heading and wanted_appendix:
                accepted=heading[1]==wanted_appendix or (heading[1].isdigit() and wanted_appendix.isdigit() and int(heading[1])==int(wanted_appendix))
            if accepted:
                result.append({'doc_id':source['doc_id'],'draft_path':str(draft),'draft_sha256':source['draft_sha256'],
                    'source_pdf':source['source_pdf'],'source_sha256':source['source_sha256'],'physical_page_candidate':page,
                    'heading_quote':line.strip(),'draft_text_offset':offset,
                    'status':'location_candidate_not_payload_review','may_be_contents_list':('|' in line)})
            offset+=len(line)
    return result


def run(output):
    output=Path(output);output.mkdir(parents=True,exist_ok=False)
    registry=json.loads(REGISTRY.read_text(encoding='utf-8')); sources=json.loads(MANIFEST.read_text(encoding='utf-8'))['sources']
    edges=[edge for edge in registry['edges'] if edge['scope_kind']=='appendix' and edge.get('table_verified') is not True]
    assert len(edges)==78
    rows=[]
    for edge in edges:
        payload=replacement_payload(edge)
        evidence_result=verify_evidence(edge)
        if edge['operation']=='repeals':
            payload_status='not_applicable_repeal_has_no_replacement_payload'
            reason='Exact repeal of named form is proved by the operative clause; it does not require proving replacement table cells.'
        elif edge['operation']=='amends' and edge['source_doc']=='ND-218-2026':
            payload_status='plain_text_replacement_quote_verified_not_admitted'
            reason='Điều37 contains the complete replacement Hướng dẫn text, including fonts, sizes, colors and transport types; no table cells are asserted.'
        else:
            payload_status='blocked_full_payload_fidelity_not_reviewed'
            reason='The directive proves the operation and old/new appendix or form identities; every replacement row/cell/field still requires separate full-source payload review.'
        rows.append({'edge_id':edge['edge_id'],'source_doc':edge['source_doc'],'source_provision':edge['source_provision'],
            'target_doc':edge['target_doc'],'target_provision':edge['target_provisions'][0],'operation':edge['operation'],
            'operative_quote':edge['operative_quote'],'operative_quote_sha256':edge['operative_quote_sha256'],
            'source_evidence':edge['evidence'],'source_physical_pages':edge.get('physical_pages',[]),
            'evidence_check':evidence_result,'relation_scope_status':'verified_exact_appendix_operation_identity',
            'reviewer':'Codex','new_payload_doc':None if payload is None else edge['source_doc'],'new_payload_identity':payload,
            'payload_status':payload_status,'payload_reason':reason,'payload_location_candidates':payload_candidates(edge['source_doc'],payload,sources),
            'target_old_edition_fidelity_verified':False,'table_verified':False,'full_closure':False,'admitted':False})
    summary={'rows':len(rows),'exact_relation_scopes_verified':len(rows),'payload_status_counts':dict(Counter(r['payload_status'] for r in rows)),
        'rows_with_payload_location_candidates':sum(bool(r['payload_location_candidates']) for r in rows),
        'full_table_payloads_verified':0,'full_closure':False,'admitted':False,
        'interpretation':'Relation identity verification and replacement-payload admission are separate obligations; no old edition, payload or Gold split is promoted by this report.'}
    report={'schema':'appendix-relation-payload-audit-v1','reviewer':'Codex','inputs':[
        {'path':str(REGISTRY),'sha256':sha(REGISTRY.read_bytes())},{'path':str(MANIFEST),'sha256':sha(MANIFEST.read_bytes())}],
        'summary':summary,'rows':rows}
    (output/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    (output/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(summary,ensure_ascii=False))
    return report


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--output',type=Path,default=BASE/'appendix-audit-v1');args=parser.parse_args();run(args.output)
