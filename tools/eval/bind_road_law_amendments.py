"""Import full source-bound Road Law amendment observations, never coverage."""
import hashlib
import json
import re
from pathlib import Path
from tools.eval.map_current_law_event_identities import attach

ROOT = Path(__file__).resolve().parents[2]


def build_events(review, root=ROOT):
    events = []
    for document in review['documents']:
        path = (root / document['local_pdf']).resolve()
        if not path.is_relative_to(root.resolve()):
            raise ValueError('Source path outside repository')
        if hashlib.sha256(path.read_bytes()).hexdigest() != document['sha256']:
            raise ValueError('Source hash mismatch')
        for amendment in document['amendments']:
            provision = amendment['source_provision']
            quote = amendment['full_contiguous_quote']
            if not quote.strip() or not amendment['target_provisions']:
                raise ValueError('Empty quote or targets')
            slug = re.sub(r'[^a-z0-9]+', '-', provision.lower()).strip('-')
            symbol = 'law118' if document['source_doc'] == '118/2025/QH15' else 'nd243'
            kind = 'repeal_partial' if re.match(r'^\s*\d+\.\s*Bãi bỏ', quote) else 'amend'
            events.append(dict(event_id=f'{symbol}-full-{slug}', kind=kind,
                source_doc=document['source_doc'], target_doc=amendment['target_doc'],
                source_provision=provision, target_provisions=amendment['target_provisions'],
                target_provision='; '.join(amendment['target_provisions']),
                effective_from=document['effective_from'], source_quote=quote,
                source_page=amendment['physical_pages'][0], source_pages=amendment['physical_pages'],
                source_url=document['source_url'], source_snapshot_sha256=document['sha256'],
                coverage_cutoff='2026-10-13', coverage_complete=False,
                review_status='reviewed_source_relative',
                independent_review='worker transcribed original; main visually checked Law118 physical22-24/28; ND243 full clause still pending main visual review' if symbol == 'nd243' else
                    'worker and main visually inspected physical22-24/28'))
    return events


def main():
    directory = ROOT / 'reports/current-law-v1'
    review = json.loads((directory / 'road-law-additional-incoming-independent-review.json').read_text(encoding='utf-8'))
    # Only main-reviewed Law118 is bound here. ND243 remains pending visual adjudication.
    review['documents'] = [row for row in review['documents'] if row['source_doc'] == '118/2025/QH15']
    events = build_events(review)
    path = directory / 'event-graph-partial-v1.json'
    graph = json.loads(path.read_text(encoding='utf-8'))
    ids = {row['event_id'] for row in events}
    graph['events'] = [row for row in graph['events'] if row['event_id'] not in ids] + events
    attach(graph)
    path.write_text(json.dumps(graph, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'added': len(events), 'total': len(graph['events']), 'admitted': 0}))


if __name__ == '__main__':
    main()
