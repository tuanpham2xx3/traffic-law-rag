"""Resolve same-target phrase/form overlaps using complete official payload text.

This proves whether a superseded phrase remains in the new form. It does not
certify OCR table layout or promote a replacement payload to the corpus.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from collections import defaultdict
from pathlib import Path
from zipfile import ZipFile

from lxml import etree

from tools.data.audit_amendment_appendices import replacement_payload


ROOT=Path(__file__).resolve().parents[2]
BASE=ROOT/'reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1'
REGISTRY=BASE/'integrated-v5/audit/normalized-registry.json'
SOURCE=BASE.parent/'nd/official-ND-218-2026'


def sha(value):
    return hashlib.sha256(value if isinstance(value,bytes) else value.encode('utf-8')).hexdigest()


def compact(value):
    return re.sub(r'\s+','',value).casefold()


def payload_span(text,identity):
    """Use source appendix scopes and the last form heading after its TOC."""
    headings=list(re.finditer(r'(?m)^Phụ lục ([IVXL]+)\s*$',text))
    appendix_match=re.search(r'Phụ lục ([IVXL]+)',identity)
    if not appendix_match:raise ValueError('missing_appendix_identity')
    matching=[(m.start(),headings[i+1].start() if i+1<len(headings) else len(text)) for i,m in enumerate(headings) if m[1]==appendix_match[1]]
    if len(matching)!=1:raise ValueError('ambiguous_appendix_heading')
    start,end=matching[0]
    form=re.search(r'Mẫu số (\d+)',identity)
    if form:
        local=text[start:end]
        matches=list(re.finditer(r'(?m)^\s*Mẫu số (\d+)\s*$',local))
        by_form=defaultdict(list)
        for match in matches:by_form[int(match[1])].append(match)
        candidates=by_form.get(int(form[1]),[])
        if len(candidates)!=2:raise ValueError('expected_contents_and_payload_headings')
        selected=candidates[-1]
        # All forms in these appendix inventories have a TOC and a full payload;
        # the second heading in each pair is a complete-form boundary.
        actual=[ms[-1] for ms in by_form.values() if len(ms)==2]
        next_start=min([m.start() for m in actual if m.start()>selected.start()] or [len(local)])
        start,end=start+selected.start(),start+next_start
    return start,end,text[start:end]


def composition_verdict(payload,old_term):
    if not payload.strip() or not old_term.strip():raise ValueError('empty_composition_input')
    return 'blocked_old_phrase_remains_in_replacement' if compact(old_term) in compact(payload) else 'compatible_replacement_body_supersedes_old_term'


def run(output):
    output=Path(output);output.mkdir(parents=True,exist_ok=False)
    registry=json.loads(REGISTRY.read_text(encoding='utf-8'))
    edges=registry['edges'];groups=defaultdict(list)
    for edge in edges:
        for target in edge['target_provisions']:
            groups[(edge['target_doc'],target,edge['effective_from'])].append(edge)
    text_path=SOURCE/'official-text.txt';docx_path=SOURCE/'official.docx'
    text=text_path.read_text(encoding='utf-8')
    xml=ZipFile(docx_path).read('word/document.xml')
    tree=etree.fromstring(xml)
    raw_visible=''.join(tree.xpath('//w:t/text()',namespaces={'w':'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}))
    if compact(raw_visible)!=compact(text):raise ValueError('official_text_vs_docx_xml_character_drift')
    # Verify the original byte/text pins before using the complete payload.
    source_edge=next(e for e in edges if e['source_doc']=='ND-218-2026')
    if sha(docx_path.read_bytes())!=source_edge['evidence']['snapshot_sha256'] or sha(text)!=source_edge['evidence']['text_sha256']:
        raise ValueError('official_source_pin_mismatch')
    packets=[];decisions=[];group_results=[]
    for key,values in groups.items():
        if len(values)!=2 or not any(e['scope_kind']=='appendix' for e in values) or not any(e['scope_kind']=='phrase' for e in values):continue
        whole=next(e for e in values if e['scope_kind']=='appendix')
        phrase=next(e for e in values if e['scope_kind']=='phrase')
        if whole['source_doc']!='ND-218-2026':raise ValueError('unexpected_overlap_source')
        identity=replacement_payload(whole)
        start,end,payload=payload_span(text,identity)
        if payload!=text[start:end]:raise ValueError('payload_offset_mismatch')
        if compact(payload) not in compact(raw_visible):raise ValueError('payload_missing_in_docx_xml')
        old=phrase['replacement_term_from'];new=phrase['replacement_term_to']
        disposition=composition_verdict(payload,old)
        packet_id='payload_'+sha(identity+':'+sha(payload))[:24]
        packets.append({'packet_id':packet_id,'identity':identity,'source_doc':'ND-218-2026',
            'text_path':str(text_path),'text_utf8_sha256':sha(text),'snapshot_path':str(docx_path),
            'snapshot_sha256':sha(docx_path.read_bytes()),'document_xml_sha256':sha(xml),
            'start':start,'end':end,'quote':payload,'quote_sha256':sha(payload),
            'docx_visible_text_nonwhitespace_equal':True,'physical_pages':None,
            'page_note':'Official DOCX text binding; no physical PDF page asserted.'})
        reason=('The exact source clause replaces the complete old form with the named new payload. '
            'The complete new payload is bound to the official DOCX and its visible XML text. '
            'The old phrase is absent, so applying the simultaneous old-phrase substitution to the new body '
            'does not create a conflicting value. This does not certify table layout or old-edition fidelity.')
        group_results.append({'target_doc':key[0],'target_provision':key[1],'effective_from':key[2],
            'edge_ids':[e['edge_id'] for e in values],'new_payload_identity':identity,'payload_packet_id':packet_id,
            'replacement_term_from':old,'replacement_term_to':new,
            'old_term_occurrences':compact(payload).count(compact(old)),
            'new_term_occurrences':compact(payload).count(compact(new)),
            'disposition':disposition,'reason':reason,'reviewer':'Codex',
            'table_payload_verified':False,'full_closure':False,'admitted':False})
        for edge in values:
            decisions.append({'edge_id':edge['edge_id'],'overlap_status':disposition,
                'clear_coarse_overlap':disposition=='compatible_replacement_body_supersedes_old_term',
                'payload_packet_id':packet_id,'reason':reason,'reviewer':'Codex'})
    assert len(group_results)==12 and len(decisions)==24 and len({d['edge_id'] for d in decisions})==24
    summary={'groups_reviewed':len(group_results),'edges_reviewed':len(decisions),
        'groups_compatible':sum(g['disposition']=='compatible_replacement_body_supersedes_old_term' for g in group_results),
        'coarse_overlap_edges_clear':sum(d['clear_coarse_overlap'] for d in decisions),
        'complete_official_payload_packets':len(packets),'docx_visible_text_character_integrity':True,
        'full_table_layouts_verified':0,'corpus_admission':False,'full_closure':False,
        'inputs':[{'path':str(REGISTRY),'sha256':sha(REGISTRY.read_bytes())}]}
    for filename,value in [('summary',summary),('payload-packets',packets),('groups',group_results),('decisions',decisions)]:
        (output/(filename+'.json')).write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(summary,ensure_ascii=False));return summary


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--output',type=Path,default=BASE/'appendix-composition-v1');args=parser.parse_args();run(args.output)
