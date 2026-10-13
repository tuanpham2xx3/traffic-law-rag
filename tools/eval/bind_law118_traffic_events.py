"""Source-relative Law118 Article7 with explicit nested date separation."""
import hashlib
import json
import re
from pathlib import Path
from tools.eval.map_current_law_event_identities import attach

ROOT = Path(__file__).resolve().parents[2]


def target_label(target):
    label = f"Article{target['article']}"
    for key in ('clause', 'point'):
        if target.get(key) is not None:
            label += f"({target[key]})"
    return label


def build_events(review, root=ROOT):
    path = (root / review['local_pdf']).resolve()
    if not path.is_relative_to(root.resolve()) or hashlib.sha256(path.read_bytes()).hexdigest() != review['source_sha256']:
        raise ValueError('Invalid source path/hash')
    events = []
    for amendment in review['amendments']:
        quote = amendment['full_contiguous_quote']
        parts = [(amendment['source_provision'], quote, [target_label(t) for t in amendment['targets']],
                  amendment['amendment_effective_from'])]
        if amendment['source_provision'] == 'Article7(20)':
            first, second = re.split(r'\nb\) ', quote, maxsplit=1)
            parts = [('Article7(20)(a)', first, ['Article88(2)'], '2026-01-01'),
                     ('Article7(20)(b)', 'b) ' + second, ['Article88(2a)'], '2026-07-01')]
        for provision, full_quote, targets, start in parts:
            if not full_quote.strip() or not start or not targets:
                raise ValueError('Unresolved quote, date or target')
            row = dict(event_id='law118-traffic-' + re.sub(r'[^a-z0-9]+', '-', provision.lower()).strip('-'),
                kind='repeal_partial' if re.match(r'^\s*\d+\.\s*Bãi bỏ', full_quote) else 'amend',
                source_doc='118/2025/QH15', target_doc=amendment['target_doc'], source_provision=provision,
                target_provision='; '.join(targets), target_provisions=targets,
                effective_from=start, source_quote=full_quote, source_page=amendment['physical_pages'][0],
                source_pages=amendment['physical_pages'], source_url=review['source_url'],
                source_snapshot_sha256=review['source_sha256'], coverage_cutoff='2026-10-13',
                coverage_complete=False, review_status='reviewed_source_relative',
                independent_review='worker and main visually inspected physical16-22/28')
            if provision == 'Article7(20)(a)':
                row.update(embedded_target_provision='Article10(3)', embedded_target_effective_from='2026-07-01')
            if provision == 'Article7(20)(b)':
                row['conditions'] = 'Article35(2) driver-image duties start2028-01-01; passenger-compartment duties start2029-01-01 with Government roadmap; not all Article35 duties are deferred.'
            events.append(row)
    return events


def main():
    directory = ROOT / 'reports/current-law-v1'
    review = json.loads((directory / 'law118-traffic-law-full-review.json').read_text(encoding='utf-8'))
    events = build_events(review)
    path = directory / 'event-graph-partial-v1.json'
    graph = json.loads(path.read_text(encoding='utf-8'))
    graph['events'] = [row for row in graph['events'] if not row['event_id'].startswith('law118-traffic-')] + events
    attach(graph)
    path.write_text(json.dumps(graph, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'added': len(events), 'total': len(graph['events']), 'admitted': 0}))


if __name__ == '__main__':
    main()
