"""Apply source-image suggestions to an unapproved review draft, with offsets.

This never grants clean-corpus or training admission. Ambiguous, overlapping,
low-confidence and non-image-supported edits remain unresolved.
"""
from __future__ import annotations

import re
import argparse
import hashlib
import json
import math
from pathlib import Path

from traffic_corpus.ingestion.frontmatter import build_markdown_file
from traffic_corpus.ingestion.gemini_ocr_review import NineRouterOcrReviewer, ReviewerConfig
from traffic_corpus.ingestion.ocr_v2 import _page_png


def apply_page_patches(text: str, issues: list[dict]) -> tuple[str, list[dict]]:
    ledger, spans = [], []
    norm = lambda value: re.sub(r'\s+', ' ', value).strip()
    for index, issue in enumerate(issues):
        row = {**issue, 'issue_index': index, 'status': 'unresolved'}
        ledger.append(row)
        original, suggestion = issue.get('original'), issue.get('suggestion')
        confidence = issue.get('confidence')
        if (not isinstance(original, str) or not original or not isinstance(suggestion, str)
                or type(confidence) not in (int, float) or not math.isfinite(confidence) or not .95 <= confidence <= 1
                or issue.get('source_support') != 'page_image'):
            row['reason_unresolved'] = 'invalid_or_insufficient_image_support'
            continue
        candidates = []
        for match in re.finditer('(?=' + re.escape(original) + ')', text):
            end = match.start() + len(original)
            left, right = issue.get('left_context') or '', issue.get('right_context') or ''
            if left and not norm(text[:match.start()]).endswith(norm(left)):
                continue
            if right and not norm(text[end:]).startswith(norm(right)):
                continue
            candidates.append((match.start(), end))
        if len(candidates) != 1:
            row['reason_unresolved'] = 'missing_or_ambiguous_exact_context'
            continue
        start, end = candidates[0]
        row.update(start=start, end=end)
        spans.append((start, end, index))
    conflicts = set()
    for pos, (start, end, index) in enumerate(spans):
        for other_start, other_end, other_index in spans[pos + 1:]:
            if start < other_end and other_start < end:
                conflicts.update((index, other_index))
    for start, end, index in sorted(spans, reverse=True):
        row = ledger[index]
        if index in conflicts:
            row['reason_unresolved'] = 'overlapping_suggestions'
        else:
            text = text[:start] + row['suggestion'] + text[end:]
            row['status'] = 'applied_to_review_draft'
    return text, ledger


def build_review_draft(raw_run: Path, reviewed_run: Path, output: Path) -> dict:
    if output.exists():
        raise FileExistsError(f'create-only output exists: {output}')
    raw_manifest = json.loads((raw_run / 'run_manifest.json').read_text(encoding='utf-8'))
    reviewed_manifest = json.loads((reviewed_run / 'run_manifest.json').read_text(encoding='utf-8'))
    if reviewed_manifest.get('status') != 'complete':
        raise ValueError('AI review run is incomplete')
    docs = raw_manifest['documents']
    if len(docs) != 1:
        raise ValueError('one physical PDF per review draft is required')
    doc = docs[0]
    reviewed = reviewed_manifest['documents'][0]
    if (reviewed['doc_id'], reviewed['source_sha256'], reviewed['pages']) != (doc['doc_id'], doc['source_sha256'], doc['pages']):
        raise ValueError('raw/reviewed source identity differs')
    source = Path(doc['source_pdf'])
    if hashlib.sha256(source.read_bytes()).hexdigest() != doc['source_sha256']:
        raise ValueError('PDF source hash mismatch')
    pages = [json.loads(p.read_text(encoding='utf-8')) for p in sorted((raw_run / 'raw_candidates' / doc['doc_id']).glob('*.json'))]
    reviews = [json.loads(line) for line in (reviewed_run / 'gemini_reviews.jsonl').read_text(encoding='utf-8').splitlines() if line.strip()]
    expected = list(range(1, doc['pages'] + 1))
    if (any(type(p.get('page')) is not int for p in pages + reviews)
            or sorted(p['page'] for p in pages) != expected or sorted(r['page'] for r in reviews) != expected):
        raise ValueError('missing or duplicate raw/review page IDs')
    by_page = {r['page']: r for r in reviews}
    blocks, corrections, queue, packets = [], [], [], []
    for page in pages:
        review = by_page[page['page']]
        if page.get('doc_id') != doc['doc_id'] or review['doc_id'] != doc['doc_id'] or review.get('review_mode') != 'image_and_text':
            raise ValueError('review must reference this document and page image')
        image = _page_png(source, page['page'], dpi=reviewed_manifest['paddle_config']['dpi'])
        kwargs = dict(doc_id=doc['doc_id'], page=page['page'], text=page['text'],
                      extract_method=page['method'], image_png=image)
        # Both contracts bind every byte of text and rendered image. Legacy v1
        # did not include the explicit response-name pin in the cache recipe.
        keys = {NineRouterOcrReviewer(ReviewerConfig(model=review['requested_model'],
                expected_response_model=pin))._cache_key(**kwargs): label
                for pin, label in [('', 'legacy-v1'), (review['actual_model'], 'response-pin-v1')]}
        if review.get('cache_key') not in keys:
            raise ValueError('review packet text/image identity mismatch')
        packets.append(dict(page=page['page'], cache_key=review['cache_key'],
                            contract=keys[review['cache_key']], image_sha256=hashlib.sha256(image).hexdigest(),
                            text_sha256=hashlib.sha256(page['text'].encode('utf-8')).hexdigest()))
        cleaned, ledger = apply_page_patches(page['text'], review['issues'])
        corrections.extend(dict(row, page=page['page'], doc_id=doc['doc_id']) for row in ledger)
        unresolved = sum(row['status'] == 'unresolved' for row in ledger)
        blocks.append(f"<!-- tc_page: {page['page']} method: {page['method']} -->\n\n{cleaned.strip()}")
        queue.append(dict(source_md=str((output / 'review-draft.md').resolve()), doc_id=doc['doc_id'],
                          page=page['page'], type='page_review', original='', suggestion='',
                          status='manual_review_required',
                          reason=f'Full-page PDF/text review required; unresolved suggestions: {unresolved}.'))
    output.mkdir(parents=True)
    metadata = dict(doc_id=doc['doc_id'], source_pdf=str(source.resolve()), page_count=doc['pages'],
                    ocr_review=reviewed_manifest.get('review_model'), status='unapproved_review_draft',
                    manual_review='pending', train_eligible=False)
    (output / 'review-draft.md').write_text(build_markdown_file(metadata, '\n\n'.join(blocks) + '\n'), encoding='utf-8')
    for name, rows in [('correction-ledger.jsonl', corrections), ('review-queue.jsonl', queue), ('packets.jsonl', packets)]:
        (output / name).write_text(''.join(json.dumps(x, ensure_ascii=False) + '\n' for x in rows), encoding='utf-8')
    summary = dict(gate='BLOCKED_PENDING_CLEANUP_AND_MANUAL_REVIEW', pages=len(pages),
                   applied=sum(x['status'] == 'applied_to_review_draft' for x in corrections),
                   unresolved=sum(x['status'] == 'unresolved' for x in corrections), train_admitted=0,
                   inputs={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in
                           [raw_run/'run_manifest.json', reviewed_run/'run_manifest.json', reviewed_run/'gemini_reviews.jsonl',
                            *sorted((raw_run/'raw_candidates'/doc['doc_id']).glob('*.json'))]})
    (output / 'manifest.json').write_text(json.dumps(summary, indent=2) + '\n', encoding='utf-8')
    return summary


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--raw-run', required=True, type=Path)
    parser.add_argument('--reviewed-run', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    print(json.dumps(build_review_draft(args.raw_run, args.reviewed_run, args.output)))
