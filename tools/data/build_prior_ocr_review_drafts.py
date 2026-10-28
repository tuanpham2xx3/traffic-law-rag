"""Create unapproved mixed-protocol drafts; never certify OCR or admit TRAIN."""
from __future__ import annotations

import argparse
import base64
import json
import re
from pathlib import Path

import fitz

from tools.data.build_line_review_drafts import digest, read
from tools.data.source_ocr_patches import apply_page_patches
from tools.ops.run_source_ocr_review_wave import JOBS
from traffic_corpus.ingestion.frontmatter import build_markdown_file
from traffic_corpus.ingestion.gemini_ocr_review import (
    NineRouterOcrReviewer, ReviewerConfig, _parse_json_content, validate_review,
)
from traffic_corpus.ingestion.line_ocr_review import make_packet, validate_line_review
from traffic_corpus.ingestion.ocr_v2 import _page_png


def receipt_index(folder):
    index = {}
    for path in sorted(folder.glob('*.response.json')):
        try:
            response = read(path)
            value = _parse_json_content(response['choices'][0]['message']['content'])
            key = (value['doc_id'], value['page'])
            if type(key[0]) is str and type(key[1]) is int:
                index.setdefault(key, []).append(path)
        except (ValueError, KeyError, TypeError, IndexError):
            continue
    return index


def _same(a, b):
    return json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)


def legacy_page(raw, review, image, receipts, inputs):
    doc, page, text = raw['doc_id'], raw['page'], raw['text']
    if (type(review.get('page')) is not int or review['page'] != page
            or review.get('doc_id') != doc or review.get('review_mode') != 'image_and_text'
            or review.get('extract_method') != raw['method']):
        raise ValueError('Legacy review identity mismatch')
    valid = validate_review(review, doc_id=doc, page=page, text=text)
    keys = {NineRouterOcrReviewer(ReviewerConfig(model=review['requested_model'],
            expected_response_model=pin))._cache_key(doc_id=doc, page=page,
            text=text, extract_method=raw['method'], image_png=image)
            for pin in ('', review['actual_model'])}
    if review.get('cache_key') not in keys:
        raise ValueError('Legacy image/text cache binding mismatch')
    backed = None
    for path in receipts:
        response = read(path)
        request_path = path.with_name(path.name.replace('.response.json', '.packet.json'))
        request = read(request_path)
        content = request['messages'][0]['content']
        prompt = NineRouterOcrReviewer._prompt(doc_id=doc, page=page, text=text,
                    extract_method=raw['method'], deterministic_findings=raw.get('deterministic_findings', []))
        expected = [{'type':'text', 'text':prompt}, {'type':'image_url', 'image_url':{
            'url':'data:image/png;base64,'+base64.b64encode(image).decode('ascii')}}]
        if request.get('model') != review['requested_model'] or not _same(content, expected):
            continue
        if response.get('model') != 'gemini-3.8-flash-n':
            continue
        content_value = _parse_json_content(response['choices'][0]['message']['content'])
        if type(content_value.get('page')) is not int or type(content_value.get('doc_id')) is not str:
            continue
        parsed = validate_review(content_value,
                                 doc_id=doc, page=page, text=text)
        if not _same(parsed, valid):
            continue
        inputs[str(path.resolve())] = digest(path)
        inputs[str(request_path.resolve())] = digest(request_path)
        backed = str(path.resolve())
        break
    if not backed:
        # A validated cache is historical provenance, not a raw API receipt.
        if review.get('cache_hit') is not True:
            raise ValueError('Non-cache review has no matching raw receipt')
        return text, [dict(i, status='unresolved_missing_raw_response', image_confirmed=False)
                      for i in valid['issues']], 'legacy_cached_without_raw_response', valid['verdict'], None
    if valid['verdict'] == 'uncertain':
        return text, [dict(i, status='unresolved', image_confirmed=False) for i in valid['issues']], 'legacy_raw_response', valid['verdict'], backed
    patched, ledger = apply_page_patches(text, valid['issues'])
    for item in ledger:
        item['image_confirmed'] = False
        item['numeric_change'] = re.findall(r'\d+', item['original']) != re.findall(r'\d+', item['suggestion'])
    return patched, ledger, 'legacy_raw_response', valid['verdict'], backed


def line_page(raw, image, source_sha, folder, inputs):
    packet_path = folder/'source-packet.json'
    packet = read(packet_path)
    rebuilt = make_packet(raw['doc_id'], raw['page'], raw['text'], image, source_sha,
                          prompt_version=packet['prompt_version'])
    if not _same(packet, rebuilt):
        raise ValueError('Line packet/raw/source mismatch')
    inputs[str(packet_path.resolve())] = digest(packet_path)
    for path in sorted(folder.glob('attempt-*.response.json'), reverse=True):
        response = read(path)
        if response.get('model') != 'gemini-3.8-flash-n':
            continue
        try:
            valid = validate_line_review(_parse_json_content(response['choices'][0]['message']['content']), packet)
        except (ValueError, KeyError, TypeError, IndexError):
            continue
        inputs[str(path.resolve())] = digest(path)
        text, ledger = raw['text'], []
        for issue in sorted(valid['issues'], key=lambda i:i['start'], reverse=True):
            apply = valid['verdict'] != 'uncertain' and issue['confidence'] >= .95
            ledger.append(dict(issue, status='applied_to_unapproved_draft' if apply else 'unresolved',
                               numeric_change=issue['protected_change'], image_confirmed=False))
            if apply:
                text = text[:issue['start']]+issue['replacement']+text[issue['end']:]
        return text, ledger, 'line_raw_response', valid['verdict'], str(path.resolve())
    raise ValueError('No valid line recovery response')


def prepare_document(base, job, specs, receipts):
    doc, pages = job['doc_id'], job['pages']
    if type(doc) is not str or not re.fullmatch(r'[A-Za-z0-9_-]+', doc) or type(pages) is not int or pages < 1:
        raise ValueError('Invalid document/page identity')
    source, filename = specs[doc]
    pdf = base/'S1-discovery-v6/raw'/source/filename
    if digest(pdf) != job['source_sha256']:
        raise ValueError('Source PDF mismatch')
    with fitz.open(pdf) as physical:
        if len(physical) != pages:
            raise ValueError('Physical page count mismatch')
    reviews_path = base/'review-wave-v2'/doc/'gemini_reviews.jsonl'
    reviews = [json.loads(x) for x in reviews_path.read_text(encoding='utf-8').splitlines() if x.strip()]
    if any(type(r.get('page')) is not int or r.get('doc_id') != doc for r in reviews):
        raise ValueError('Invalid legacy review identity')
    by_page = {r['page']:r for r in reviews}
    failed = job['failed_pages']
    if (len(by_page) != len(reviews) or any(type(p) is not int for p in failed)
            or sorted(list(by_page)+failed) != list(range(1,pages+1))):
        raise ValueError('Mixed review page coverage mismatch')
    raw_paths = {int(Path(p).stem):Path(p) for p in job['prepared_inputs']}
    if len(raw_paths) != len(job['prepared_inputs']) or sorted(raw_paths) != list(range(1,pages+1)):
        raise ValueError('Prepared page coverage mismatch')
    rows = []
    for page in range(1,pages+1):
        path = raw_paths[page]
        if digest(path) != job['prepared_inputs'][str(path)]:
            raise ValueError('Prepared raw hash mismatch')
        raw = read(path)
        if raw.get('doc_id') != doc or type(raw.get('page')) is not int or raw['page'] != page or type(raw.get('text')) is not str:
            raise ValueError('Raw identity mismatch')
        inputs = {str(pdf.resolve()):job['source_sha256'], str(path.resolve()):digest(path), str(reviews_path.resolve()):digest(reviews_path)}
        image = _page_png(pdf, page, dpi=160)
        if page in by_page:
            text, ledger, provenance, verdict, response_path = legacy_page(raw, by_page[page], image, receipts.get((doc,page),[]), inputs)
        else:
            text, ledger, provenance, verdict, response_path = line_page(raw, image, job['source_sha256'],
                        base/'review-wave-v3-line-binding'/doc/f'p{page:04d}', inputs)
        flagged = raw['text']+'\n'+text
        blocked = provenance == 'legacy_cached_without_raw_response'
        for item in ledger:
            item['numeric_change'] = re.findall(r'\d+', item['original']) != re.findall(r'\d+', item['suggestion'])
        rows.append(dict(doc_id=doc, page=page, source_pdf=str(pdf.resolve()), source_sha256=job['source_sha256'],
                raw_text=raw['text'], text=text, method=raw['method'], issues=ledger, verdict=verdict,
                provenance=provenance, response_path=response_path,
                status='blocked_legacy_provenance' if blocked else 'proposal_pending_source_review',
                unresolved=sum(not i['status'].startswith('applied_') for i in ledger)+int(blocked or verdict=='uncertain'),
                flags=dict(table=bool(re.search(r'\||biểu mức|bảng', flagged, re.I)),
                           form=bool(re.search(r'biểu mẫu|mẫu |cần điền|ký tên', flagged, re.I))),
                inputs=inputs, manual_review_required=True, image_confirmed=False, train_admitted=0))
    return rows


def build_drafts(base, output):
    base, output = base.resolve(), output.resolve()
    if output.exists() or base == output or base in output.parents or output in base.parents:
        raise ValueError('Output must be a new revision outside input tree')
    checkpoint_path = base/'review-wave-v2/checkpoint.json'
    checkpoint = read(checkpoint_path)
    specs = {doc:(source,filename) for _,doc,source,filename in JOBS}
    jobs = checkpoint['jobs']
    if sorted(j['doc_id'] for j in jobs) != sorted(specs):
        raise ValueError('Require exactly three prior documents')
    receipts = receipt_index(base/'review-wave-v2/receipts')
    pages = [r for job in jobs for r in prepare_document(base,job,specs,receipts)]
    if len(pages) != 211:
        raise ValueError('Expected 211 prior pages')
    output.mkdir(parents=True,exist_ok=False)
    for doc in specs:
        rows = [r for r in pages if r['doc_id']==doc]
        folder = output/doc; folder.mkdir()
        metadata = dict(doc_id=doc, source_pdf=rows[0]['source_pdf'], source_sha256=rows[0]['source_sha256'],
                        page_count=len(rows), status='unapproved_mixed_protocol_draft', manual_review_required=True,
                        train_eligible=False, image_confirmed=False)
        body = '\n\n'.join(f"<!-- tc_page: {r['page']} method: {r['method']} -->\n\n{r['text']}" for r in rows)
        (folder/'review-draft.md').write_text(build_markdown_file(metadata,body),encoding='utf-8')
        (folder/'page-ledger.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in rows),encoding='utf-8')
    summary = dict(gate='BLOCKED_PENDING_SOURCE_CLEANUP_AND_MANUAL_REVIEW', pages=211, documents=3,
        cache_only_pages=[dict(doc_id=r['doc_id'],page=r['page']) for r in pages if r['provenance']=='legacy_cached_without_raw_response'],
        manual_review_required=True,train_admitted=0,
        inputs={str(checkpoint_path.resolve()):digest(checkpoint_path), **{k:v for r in pages for k,v in r['inputs'].items()}},
        outputs={str(p.relative_to(output)):digest(p) for p in output.rglob('*') if p.is_file()})
    (output/'manifest.json').write_text(json.dumps(summary,indent=2)+'\n',encoding='utf-8')
    return summary


def build_revalidation_selection(base, output, *, expected_pages=211, expected_missing=37,
                                 expected_doc='ND-156-2024'):
    """Generate a new source-bound selection; makes no provider calls."""
    base, output = base.resolve(), output.resolve()
    if output.exists():
        raise FileExistsError(output)
    checkpoint_path=base/'review-wave-v2/checkpoint.json'
    checkpoint=read(checkpoint_path)
    ledger_path=base/'S1-discovery-v6/source-ledger.json'
    ledger=read(ledger_path)
    specs={doc:(source,filename) for _,doc,source,filename in JOBS}
    if sorted(j['doc_id'] for j in checkpoint['jobs']) != sorted(specs):
        raise ValueError('Selection requires all prior source documents')
    receipts=receipt_index(base/'review-wave-v2/receipts')
    checked=[r for job in checkpoint['jobs'] for r in prepare_document(base,job,specs,receipts)]
    if len(checked)!=expected_pages:
        raise ValueError('Selection full-page coverage mismatch')
    missing={(r['doc_id'],r['page']) for r in checked if r['provenance']=='legacy_cached_without_raw_response'}
    if len(missing)!=expected_missing or any(doc!=expected_doc for doc,page in missing):
        raise ValueError('Selection audited missing-response population mismatch')
    tasks=[]
    inputs={str(p.resolve()):digest(p) for p in [checkpoint_path,ledger_path]}
    inputs.update({k:v for r in checked for k,v in r['inputs'].items()})
    for job in checkpoint['jobs']:
        doc=job['doc_id'];source,filename=specs[doc]
        pdf=base/'S1-discovery-v6/raw'/source/filename
        attachment=[a for s in ledger['sources'] if s['source_id']==source for a in s['attachments']
                    if (ledger_path.parent/a['relative_path']).resolve()==pdf.resolve()]
        if len(attachment)!=1 or attachment[0]['sha256']!=job['source_sha256'] or digest(pdf)!=job['source_sha256']:
            raise ValueError('Selection PDF/ledger binding mismatch')
        manifest_path=base/'review-wave-v2'/doc/'run_manifest.json'
        for missing_doc,page in sorted(missing):
            if missing_doc!=doc:
                continue
            paths=[Path(p) for p in job['prepared_inputs'] if Path(p).name==f'{page:04d}.json']
            if len(paths)!=1 or digest(paths[0])!=job['prepared_inputs'][str(paths[0])]:
                raise ValueError('Selection raw binding mismatch')
            task=dict(doc_id=doc,page=page)
            for name,sha_name,path in [('source_pdf','source_sha256',pdf),('raw_path','raw_sha256',paths[0]),
                    ('manifest_path','manifest_sha256',manifest_path),('ledger_path','ledger_sha256',ledger_path)]:
                task[name]=str(path.resolve());task[sha_name]=digest(path)
                inputs[str(path.resolve())]=task[sha_name]
            tasks.append(task)
    if len({(t['doc_id'],t['page']) for t in tasks})!=len(tasks):
        raise ValueError('Duplicate selection pages')
    selection=dict(schema_version='legacy-ocr-revalidation-selection-v1',validation_revision='missing-raw-response-selection-v2',
        tasks=tasks,pages=len(tasks),full_source_pages_verified=len(checked),
        reason='Historical parsed cache lacks raw provider response; fresh review required',
        inputs=inputs,manual_review_required=True,train_admitted=0)
    output.parent.mkdir(parents=True,exist_ok=True)
    with output.open('x',encoding='utf-8') as handle:
        handle.write(json.dumps(selection,indent=2)+'\n')
    return selection


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    summary=build_drafts(args.base,args.output)
    print(json.dumps(dict(gate=summary['gate'],pages=summary['pages'],documents=summary['documents'],
                         cache_only_pages=len(summary['cache_only_pages']),train_admitted=summary['train_admitted'],
                         manifest=str((args.output/'manifest.json').resolve()))))


if __name__=='__main__':
    main()
