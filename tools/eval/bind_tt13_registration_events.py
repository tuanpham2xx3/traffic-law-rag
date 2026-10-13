"""Build source-relative TT13 Article 12 observations from original PDF text.

This does not admit events or certify current applicability.
"""
import hashlib
import json
import re
from pathlib import Path

import fitz

ROOT = Path(__file__).resolve().parents[2]
PDF = ROOT / 'data/laws/raw/amendments/TT-13-2025-BCA__phan1.pdf'
GRAPH = ROOT / 'reports/current-law-v1/event-graph-partial-v1.json'


def apply_multitarget_review(events, review):
    for event in events:
        if event['event_id'] == 'tt13-art12-clause-10':
            targets = []
            for row in review['clause10']['normative_targets']:
                label = f"Article{row['article']}({row['clause']})"
                if row['point'] is not None:
                    label += f"({row['point']})"
                targets.append(label)
            event.update(target_provisions=targets, target_scope=review['clause10']['normative_targets'])
        if event['event_id'] == 'tt13-art12-clause-12':
            event.update(target_forms=review['clause12']['form_targets'],
                         evidence_role='form_replacement_instruction', form_payload_reviewed=False)
    return events


def main():
    document = fitz.open(PDF)
    pages = [(page + 1, document[page].get_text()) for page in range(25, 28)]
    # Page furniture is not part of an operative clause. Keep source PDFs intact.
    text = '\n'.join(re.sub(r'(?m)^\s*(?:CÔNG BÁO/[^\n]*|\d+)\s*$', '', value)
                     for _, value in pages)
    text = text[text.index('Điều 12.'):text.index('Điều 13.')]
    markers = list(re.finditer(r'(?m)^\s*(\d+)\. (?:Sửa đổi|Bỏ cụm|Bãi bỏ|Thay thế)', text))
    if [int(marker[1]) for marker in markers] != list(range(1, 13)):
        raise ValueError('Article 12 clause sequence is not exactly 1..12')
    targets = ['Article 3(8)', 'Article 3(9)', 'Article 4(2)(b)',
               'Article 4(4)', 'Article 4(5)', 'Article 11(3)(b)',
               'Article 14(1)(c)', 'Article 27(2)(b)', 'Article 34(3)',
               'multiple provisions explicitly listed in Article 12(10)',
               'Article 4(3)', 'nine registration forms listed in Article 12(12)']
    graph = json.loads(GRAPH.read_text(encoding='utf-8'))
    events = []
    digest = hashlib.sha256(PDF.read_bytes()).hexdigest()
    for index, marker in enumerate(markers):
        end = markers[index + 1].start() if index + 1 < len(markers) else len(text)
        quote = re.sub(r'\s+', ' ', text[marker.start():end]).strip()
        number = index + 1
        events.append(dict(
            event_id=f'tt13-art12-clause-{number}',
            kind='repeal_partial' if number == 11 else 'amend',
            source_doc='13/2025/TT-BCA', target_doc='TT-79-2024-BCA',
            target_provision=targets[index], effective_from='2025-03-01',
            source_quote=quote, source_page=26 if number <= 4 else 27 if number <= 7 else 28,
            source_url='https://congbao.chinhphu.vn/tai-ve-van-ban-so-13-2025-tt-bca-44372-55293?format=pdf',
            source_snapshot_sha256=digest, coverage_cutoff='2026-10-13',
            review_status='reviewed_source_relative', coverage_complete=False,
            independent_review='tt76_independent: visually checked physical pages 26-29; exact quotes and targets accepted',
            conditions='Effective date is Article 14(1), physical page 29. Later amendments require separate chain closure.',
        ))
    review = json.loads((ROOT / 'reports/current-law-v1/tt13-registration-multitarget-review.json').read_text(encoding='utf-8'))
    if review['source_sha256'] != digest:
        raise ValueError('Multitarget source hash differs')
    apply_multitarget_review(events, review)
    ids = {event['event_id'] for event in events}
    graph['events'] = [event for event in graph['events'] if event['event_id'] not in ids] + events
    GRAPH.write_text(json.dumps(graph, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'added_or_replaced': len(events), 'total': len(graph['events']), 'admitted': 0}))


if __name__ == '__main__':
    main()
