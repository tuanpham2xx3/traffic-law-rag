"""Read-only heuristic flags for unapproved OCR drafts; never certifies clean."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import unicodedata
from pathlib import Path

PAGE = re.compile(r'<!--\s*tc_page:\s*(\d+)\s+method:.*?-->')


def scan_text(text, source):
    markers=list(PAGE.finditer(text))
    findings=[]
    def flag(start,end,reason):
        page=next((int(m.group(1)) for m in reversed(markers) if m.end()<=start),None)
        findings.append(dict(source=str(source),page=page,start=start,end=end,reason=reason))
    for index,char in enumerate(text):
        category=unicodedata.category(char)
        if category=='Co':flag(index,index+1,'unicode_private_use')
        elif char=='\ufffd':flag(index,index+1,'unicode_replacement_character')
        elif category in ('Cc','Cf') and char not in '\n\r\t':flag(index,index+1,'unicode_control_or_format')
    for match in re.finditer(r'(?:\u00c3[\u0080-\u00bf]|\u00c2[\u0080-\u00bf]|\u00c6[\u0080-\u00bf]|\u00e2[\u0080-\u00bf\u2000-\u2122]|\u00e1[\u00ba\u00bb])',text):
        flag(*match.span(),'possible_mojibake')
    for match in re.finditer(r'(?m)^[ \t]*\d{1,4}[ \t]*$',text):
        flag(*match.span(),'standalone_number_possible_page_furniture')
    for match in re.finditer(r'([^\w\s])\1{7,}|([A-Za-z0-9])\2{11,}',text):
        flag(*match.span(),'repeated_character_possible_garbage')
    boundaries=[(m.end(),markers[i+1].start() if i+1<len(markers) else len(text)) for i,m in enumerate(markers)]
    if not boundaries:boundaries=[(0,len(text))]
    for start,end in boundaries:
        placeholders=list(re.finditer(r'\[Cần điền thông tin\]',text[start:end],re.I))
        if len(placeholders)>1:
            for match in placeholders[1:]:flag(start+match.start(),start+match.end(),'repeated_placeholder_page_review_required')
    # Consecutive pipe-table rows form one table. Ignore escaped pipes.
    offset=0; expected=None; table_start=None
    for line in text.splitlines(keepends=True):
        stripped=line.strip()
        if stripped.startswith('|') and stripped.endswith('|'):
            count=len(re.split(r'(?<!\\)\|',stripped))-2
            if expected is None:expected=count;table_start=offset
            elif count!=expected:flag(offset,offset+len(line.rstrip('\r\n')),'table_inconsistent_cell_count')
            cells=re.split(r'(?<!\\)\|',stripped)[1:-1]
            if cells and all(re.fullmatch(r'\s*:?-{3,}:?\s*',cell) for cell in cells) and count!=expected:
                flag(table_start,offset+len(line.rstrip('\r\n')),'table_header_vs_separator_leaf_count_requires_image_review')
        else:expected=None;table_start=None
        offset+=len(line)
    return findings


def page_inventory(text,source,sha):
    """Text/ledger cues select image-review candidates, never prove layout fidelity."""
    markers=list(PAGE.finditer(text));rows=[]
    for index,marker in enumerate(markers):
        start=marker.end();end=markers[index+1].start() if index+1<len(markers) else len(text)
        body=text[start:end]
        reasons=[]
        if re.search(r'(?m)^\s*\|.*\|\s*$',body):reasons.append('pipe_table')
        if re.search(r'biểu\s+mức|bảng\s|danh\s+sách',body,re.I):reasons.append('table_or_list_title')
        if re.search(r'biểu\s+mẫu|mẫu\s+(?:số|giấy|đơn)|cần điền|ký tên|hướng dẫn cách ghi',body,re.I):reasons.append('form_or_form_instructions')
        if re.search(r'\.{4,}|…{2,}',body):reasons.append('dotted_blank_or_ellipsis')
        if reasons:
            rows.append(dict(source=str(source),page=int(marker.group(1)),start=start,end=end,input_sha256=sha,
                             selection_reasons=reasons,status='requires_source_layout_inventory',
                             manual_review_required=True,train_admitted=0))
    return rows


def audit_drafts(root: Path, output: Path):
    root,output=root.resolve(),output.resolve()
    if output.exists() or output==root or root in output.parents or output in root.parents:
        raise ValueError('Report must be a new separate output revision')
    paths=sorted(set(root.rglob('*.md'))|set(root.rglob('page-ledger.jsonl')))
    if not paths:raise ValueError('No draft inputs')
    inputs={}; findings=[];inventory=[]
    for path in paths:
        if not path.resolve().is_relative_to(root):raise ValueError('Input escapes draft root')
        data=path.read_bytes();inputs[str(path)]=hashlib.sha256(data).hexdigest()
        text=data.decode('utf-8')
        if path.suffix=='.md':
            findings.extend(scan_text(text,path))
            inventory.extend(page_inventory(text,path,inputs[str(path)]))
        else:
            offset=0
            for line in text.splitlines(keepends=True):
                if line.strip():
                    row=json.loads(line)
                    common=dict(source=str(path),page=row.get('page'),doc_id=row.get('doc_id'),start=offset,end=offset+len(line.rstrip('\r\n')))
                    flags=row.get('flags') or {}
                    if flags.get('table') is True or flags.get('form') is True:
                        inventory.append(dict(common,input_sha256=inputs[str(path)],selection_reasons=['ledger_'+k for k in ('table','form') if flags.get(k) is True],
                                              status='requires_source_layout_inventory',manual_review_required=True,train_admitted=0))
                    if row.get('unresolved') or str(row.get('status','')).startswith('blocked'):
                        findings.append(dict(common,reason='ledger_unresolved_or_blocked'))
                    for index,issue in enumerate(row.get('issues',[])):
                        for condition,reason in [(issue.get('numeric_change') is True or issue.get('protected_change') is True,'ledger_numeric_protected_edit'),(issue.get('status')=='unresolved','ledger_unresolved_issue')]:
                            if condition:findings.append(dict(common,reason=reason,issue_index=index,original_start=issue.get('start'),original_end=issue.get('end')))
                offset+=len(line)
    output.mkdir(parents=True,exist_ok=False)
    (output/'findings.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in findings),encoding='utf-8')
    (output/'layout-review-inventory.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in inventory),encoding='utf-8')
    counts={reason:sum(f['reason']==reason for f in findings) for reason in sorted({f['reason'] for f in findings})}
    summary=dict(gate='HEURISTIC_FLAGS_REQUIRE_SOURCE_REVIEW',files=len(paths),findings=len(findings),counts=counts,
                 manual_review_required=True,train_admitted=0,clean_certified=False,inputs=inputs,
                 layout_inventory_entries=len(inventory),layout_inventory_coverage='text_and_ledger_cues_only; absence does not establish source layout fidelity',
                 offsets='Unicode code point offsets in named source; ledger original offsets refer to raw page text')
    (output/'manifest.json').write_text(json.dumps(summary,indent=2)+'\n',encoding='utf-8')
    return summary


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--draft-root',required=True,type=Path)
    parser.add_argument('--output',required=True,type=Path)
    args=parser.parse_args()
    print(json.dumps(audit_drafts(args.draft_root,args.output)))


if __name__=='__main__':main()
