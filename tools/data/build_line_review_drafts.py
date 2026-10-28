"""Create immutable-input, unapproved drafts from line-bound review receipts."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path

from traffic_corpus.ingestion.frontmatter import build_markdown_file
from traffic_corpus.ingestion.gemini_ocr_review import OcrReviewError, _parse_json_content
from traffic_corpus.ingestion.line_ocr_review import make_packet, validate_line_review
from traffic_corpus.ingestion.ocr_v2 import _page_png


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def prepare_page(folder: Path):
    binding = read(folder/'source-binding.json')
    inputs = {}
    for name, sha in [('source_pdf','source_sha256'), ('raw_path','raw_sha256'),
                      ('manifest_path','manifest_sha256'), ('ledger_path','ledger_sha256')]:
        path = Path(binding[name])
        if digest(path) != binding[sha]:
            raise ValueError('Source binding changed: '+name)
        inputs[str(path.resolve())] = binding[sha]
    doc, page = binding['doc_id'], binding['page']
    if type(doc) is not str or not re.fullmatch(r'[A-Za-z0-9_-]+', doc) or type(page) is not int or page < 1:
        raise ValueError('Invalid document/page identity')
    raw = read(binding['raw_path'])
    if raw.get('doc_id') != doc or type(raw.get('page')) is not int or raw['page'] != page or type(raw.get('text')) is not str:
        raise ValueError('Raw identity mismatch')
    manifest = read(binding['manifest_path'])
    matching = [d for d in manifest['documents'] if d.get('doc_id') == doc and d.get('source_sha256') == binding['source_sha256']]
    if len(matching) != 1 or type(matching[0].get('pages')) is not int or page > matching[0]['pages']:
        raise ValueError('Manifest identity mismatch')
    packet_path = folder/'source-packet.json'
    packet = read(packet_path)
    rebuilt = make_packet(doc, page, raw['text'], _page_png(Path(binding['source_pdf']), page, dpi=160),
                          binding['source_sha256'], prompt_version=packet['prompt_version'])
    if json.dumps(rebuilt, sort_keys=True) != json.dumps(packet, sort_keys=True):
        raise ValueError('Packet/raw/source image mismatch')
    for path in [folder/'source-binding.json', packet_path]:
        inputs[str(path.resolve())] = digest(path)
    valid, rejected = None, []
    paths = sorted(folder.glob('attempt-*.response.json'), key=lambda p: int(p.name.split('-')[1].split('.')[0]), reverse=True)
    paths += [folder/'cache.response.json']
    for path in paths:
        if not path.exists():
            continue
        inputs[str(path.resolve())] = digest(path)
        try:
            response = read(path)
            if response.get('model') != 'gemini-3.8-flash-n':
                raise ValueError('Response model mismatch')
            valid = validate_line_review(_parse_json_content(response['choices'][0]['message']['content']), packet)
            break
        except (OcrReviewError, ValueError, KeyError, TypeError, IndexError) as error:
            rejected.append(dict(path=str(path.resolve()), error_type=type(error).__name__))
    text = raw['text']
    ledger = []
    if valid:
        for issue in sorted(valid['issues'], key=lambda i: i['start'], reverse=True):
            start, end = issue['start'], issue['end']
            if text[start:end] != issue['original']:
                raise ValueError('Original span mismatch')
            apply = valid['verdict'] != 'uncertain' and issue['confidence'] >= .95
            ledger.append(dict(issue, status='applied_to_unapproved_draft' if apply else 'unresolved',
                               numeric_change=issue['protected_change'], image_confirmed=False))
            if apply:
                text = text[:start]+issue['replacement']+text[end:]
    flag_text = raw['text']+'\n'+text
    flags = dict(table=bool(re.search(r'\||biểu mức|bảng', flag_text, re.I)),
                 form=bool(re.search(r'biểu mẫu|mẫu |cần điền|ký tên', flag_text, re.I)))
    return dict(doc_id=doc, page=page, source_pdf=binding['source_pdf'], source_sha256=binding['source_sha256'],
                expected_pages=matching[0]['pages'], raw_text=raw['text'], text=text, method=raw['method'],
                status='proposal_pending_source_review' if valid else 'blocked_no_valid_response',
                verdict=valid['verdict'] if valid else None, issues=ledger, rejected_responses=rejected,
                unresolved=sum(i['status']=='unresolved' for i in ledger) + int(not valid or valid['verdict']=='uncertain'),
                flags=flags, inputs=inputs, manual_review_required=True, train_admitted=0)


def build_drafts(review_root: Path, output: Path):
    review_root, output = review_root.resolve(), output.resolve()
    if output.exists() or output == review_root or review_root in output.parents or output in review_root.parents:
        raise ValueError('Output must be a new separate revision')
    folders = sorted({p.parent for p in review_root.glob('*/p*/source-binding.json')})
    if not folders:
        raise ValueError('No bound pages')
    pages = [prepare_page(folder) for folder in folders]
    docs = {}
    for row in pages:
        docs.setdefault(row['doc_id'], []).append(row)
    for rows in docs.values():
        rows.sort(key=lambda r:r['page'])
        if len({r['source_sha256'] for r in rows}) != 1 or len({r['expected_pages'] for r in rows}) != 1:
            raise ValueError('Document source mismatch')
        if [r['page'] for r in rows] != list(range(1,rows[0]['expected_pages']+1)):
            raise ValueError('Missing or duplicate pages')
    output.mkdir(parents=True, exist_ok=False)
    for doc, rows in docs.items():
        folder = output/doc
        folder.mkdir()
        metadata = dict(doc_id=doc, source_pdf=rows[0]['source_pdf'], source_sha256=rows[0]['source_sha256'],
                        page_count=len(rows), status='unapproved_line_proposal_draft', manual_review_required=True,
                        train_eligible=False, source_support='packet_line_range', image_confirmed=False)
        body = '\n\n'.join(f"<!-- tc_page: {r['page']} method: {r['method']} -->\n\n{r['text']}" for r in rows)
        (folder/'review-draft.md').write_text(build_markdown_file(metadata,body),encoding='utf-8')
        (folder/'page-ledger.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in rows),encoding='utf-8')
    summary = dict(gate='BLOCKED_PENDING_SOURCE_CLEANUP_AND_MANUAL_REVIEW', pages=len(pages), documents=len(docs),
                   manual_review_required=True, train_admitted=0,
                   inputs={k:v for r in pages for k,v in r['inputs'].items()},
                   outputs={str(p.relative_to(output)):digest(p) for p in output.rglob('*') if p.is_file()})
    (output/'manifest.json').write_text(json.dumps(summary,indent=2)+'\n',encoding='utf-8')
    return summary


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--review-root',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    print(json.dumps(build_drafts(args.review_root,args.output)))


if __name__=='__main__':
    main()
