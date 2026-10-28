"""Propose form-fill cleanup; apply only explicit source-reviewed span registries.

Text cues never establish form boundaries or authorize edits. No API calls.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path

from tools.data.overlay_ocr_review_drafts import load_drafts, verify_file
from traffic_corpus.ingestion.frontmatter import build_markdown_file

PLACEHOLDER = '[Cần điền thông tin]'
RUN = re.compile(r'\.{3,}|…{3,}|—{8,}|-{8,}')


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def classify_runs(text, flags):
    """Return review candidates, never safe-to-delete declarations."""
    rows = []
    for match in RUN.finditer(text):
        start, end = match.span()
        line_start = text.rfind('\n', 0, start) + 1
        line_end = text.find('\n', end)
        if line_end < 0:
            line_end = len(text)
        line = text[line_start:line_end]
        before, after = text[line_start:start], text[end:line_end]
        if match.group()[0] in '-—':
            kind = 'separator_preserve'
        elif '|' in line:
            kind = 'table_ellipsis_preserve_or_source_review'
        elif not (flags.get('form') is True or flags.get('table') is True):
            kind = 'outside_form_cues_preserve'
        elif re.search(r'[A-Za-zÀ-ỹ]\s*$', before) and re.match(r'\s*[),;.]', after):
            kind = 'literal_list_ellipsis_preserve'
        elif ':' in before or re.search(r'\b(?:ngày|tháng|năm|Số|số)\s*$', before):
            kind = 'possible_blank_fill_needs_source_registry'
        else:
            kind = 'ambiguous_preserve'
        rows.append(dict(start=start, end=end, original=match.group(), classification=kind,
                         context=text[max(0,start-45):min(len(text),end+45)],
                         authorized=False))
    return rows


def apply_registry(docs, registry):
    """Mutate an in-memory copy only after full source/span/form checks.

Each actual form has explicit page ranges, a source-review evidence file pin,
and exact edits. A reviewer must identify boundaries, including continuations.
"""
    docs = json.loads(json.dumps(docs))
    if registry.get('schema_version') != 'ocr-form-span-registry-v1':
        raise ValueError('Explicit form registry required')
    forms = registry.get('forms')
    if type(forms) is not list or not forms:
        raise ValueError('No reviewed form boundaries')
    edits_by_page, occupied, provenance, seen_forms = {}, {}, {}, set()
    for form in forms:
        form_id = form.get('form_id')
        if type(form_id) is not str or not form_id or form_id in seen_forms:
            raise ValueError('Unique actual form ID required')
        seen_forms.add(form_id)
        review = form.get('source_review', {})
        if (type(review.get('reviewer')) is not str or not review['reviewer'].strip()
                or type(review.get('reason')) is not str or not review['reason'].strip()):
            raise ValueError('Source reviewer and boundary reason required')
        proof = verify_file(review['evidence_path'], review['evidence_sha256'])
        provenance[str(proof.resolve())] = review['evidence_sha256']
        regions = form.get('regions')
        if type(regions) is not list or not regions:
            raise ValueError('Explicit source-reviewed page regions required')
        for region in regions:
            doc, page = region['doc_id'], region['page']
            if doc not in docs or type(page) is not int or not 1 <= page <= len(docs[doc]):
                raise ValueError('Invalid form page')
            row = docs[doc][page-1]
            if row['source_sha256'] != region['source_sha256']:
                raise ValueError('Form source hash mismatch')
            text = row['text']
            if hashlib.sha256(text.encode('utf-8')).hexdigest() != region['draft_text_sha256']:
                raise ValueError('Form draft text hash mismatch')
            a, b = region['start'], region['end']
            if type(a) is not int or type(b) is not int or not 0 <= a < b <= len(text):
                raise ValueError('Invalid form region')
            key = (doc,page)
            if any(a < y and x < b for x,y in occupied.get(key, [])):
                raise ValueError('Overlapping form regions')
            occupied.setdefault(key, []).append((a,b))
            for edit in region.get('edits', []):
                x,y = edit['start'],edit['end']
                if type(x) is not int or type(y) is not int or not a <= x <= y <= b:
                    raise ValueError('Edit outside reviewed form')
                original, replacement = text[x:y], edit['replacement']
                if original != edit['original'] or type(replacement) is not str:
                    raise ValueError('Exact form span mismatch')
                kind=edit.get('kind')
                if kind == 'blank_fill':
                    if not re.fullmatch(r'[.…]{3,}',original) or replacement != '':
                        raise ValueError('Blank cleanup cannot alter source words or numbers')
                elif kind == 'redundant_placeholder':
                    if original != PLACEHOLDER or replacement != '':
                        raise ValueError('Invalid explicit duplicate placeholder edit')
                elif kind == 'insert_placeholder':
                    if x != y or original or replacement != PLACEHOLDER:
                        raise ValueError('Invalid explicit placeholder insertion')
                else:
                    raise ValueError('Unsupported form edit')
                previous=edits_by_page.setdefault(key, [])
                if any(x < e['end'] and e['start'] < y or x == y == e['start'] == e['end'] for e in previous):
                    raise ValueError('Overlapping form edits')
                previous.append(dict(edit,form_id=form_id,reviewer=review['reviewer']))
        # Count placeholders after explicit edits within the whole actual form,
        # including its separate physical continuation-page regions.
        count=0
        for region in regions:
            key=(region['doc_id'],region['page'])
            text=docs[key[0]][key[1]-1]['text'];a,b=region['start'],region['end']
            part=text[a:b]
            for edit in sorted((e for e in edits_by_page.get(key,[]) if e['form_id']==form_id and a <= e['start'] <= e['end'] <= b),key=lambda e:e['start'],reverse=True):
                x,y=edit['start']-a,edit['end']-a
                part=part[:x]+edit['replacement']+part[y:]
            count += part.count(PLACEHOLDER)
        if count != 1:
            raise ValueError('Actual form must retain exactly one explicit placeholder')
    for (doc,page), edits in edits_by_page.items():
        row=docs[doc][page-1];before=row['text'];text=before
        for edit in sorted(edits,key=lambda e:e['start'],reverse=True):
            text=text[:edit['start']]+edit['replacement']+text[edit['end']:]
        row['text']=text
        row.setdefault('blank_normalization_history',[]).append(dict(prior_text_sha256=hashlib.sha256(before.encode('utf-8')).hexdigest(),edits=edits))
        row['manual_review_required']=True;row['train_admitted']=0
        row['inputs'].update(provenance)
    return docs, provenance


def normalize(root, expected_manifest, registry_path, registry_sha256, output):
    root,output=Path(root).resolve(),Path(output).resolve()
    if output.exists() or root==output or root in output.parents or output in root.parents:
        raise ValueError('Create-only sibling revision required')
    manifest,docs=load_drafts(root,expected_manifest)
    registry_path=verify_file(registry_path,registry_sha256).resolve()
    updated,provenance=apply_registry(docs,json.loads(registry_path.read_text(encoding='utf-8')))
    output.mkdir(parents=True,exist_ok=False)
    for doc,rows in updated.items():
        folder=output/doc;folder.mkdir()
        meta=dict(doc_id=doc,source_pdf=rows[0]['source_pdf'],source_sha256=rows[0]['source_sha256'],page_count=len(rows),status='unapproved_form_blank_revision',manual_review_required=True,train_eligible=False)
        body='\n\n'.join(f"<!-- tc_page: {r['page']} method: {r['method']} -->\n\n{r['text']}" for r in rows)
        (folder/'review-draft.md').write_text(build_markdown_file(meta,body),encoding='utf-8')
        (folder/'page-ledger.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in rows),encoding='utf-8')
    result=dict(gate='BLOCKED_PENDING_SOURCE_CLEANUP_AND_MANUAL_REVIEW',pages=manifest['pages'],documents=manifest['documents'],manual_review_required=True,train_admitted=0,
                inputs={**manifest['inputs'],str(root/'manifest.json'):expected_manifest,str(registry_path):registry_sha256,**provenance},
                outputs={str(p.relative_to(output)):digest(p) for p in output.rglob('*') if p.is_file()})
    (output/'manifest.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path,required=True)
    args=parser.parse_args()
    # Default CLI is deliberately proposal-only. Applying edits requires the
    # explicit Python API with independently reviewed registry and parent pins.
    results=[]
    for path in sorted(args.root.glob('*/page-ledger.jsonl')):
        for line in path.read_text(encoding='utf-8').splitlines():
            row=json.loads(line)
            results.extend(dict(doc_id=row['doc_id'],page=row['page'],**r) for r in classify_runs(row['text'],row.get('flags',{})))
    print(json.dumps(dict(gate='PROPOSALS_ONLY_NO_EDITS',runs=len(results),classifications={k:sum(r['classification']==k for r in results) for k in sorted({r['classification'] for r in results})})))


if __name__=='__main__':main()
