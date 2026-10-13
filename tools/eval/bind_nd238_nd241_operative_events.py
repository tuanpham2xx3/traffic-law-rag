"""Bind independently reviewed operative clauses; never certify coverage."""
import hashlib
import json
from pathlib import Path
from tools.eval.map_current_law_event_identities import attach

ROOT = Path(__file__).resolve().parents[2]


def build_events(review, root=ROOT):
    events = []
    for candidate in review['events']:
        source = (root / candidate['local_pdf']).resolve()
        if not source.is_relative_to(root.resolve()):
            raise ValueError('Source escapes repository')
        if hashlib.sha256(source.read_bytes()).hexdigest() != candidate['source_snapshot_sha256']:
            raise ValueError('Source does not match pinned hash')
        row = dict(candidate)
        row['event_id'] = row.pop('candidate_id')
        row.update(review_status='reviewed_source_relative', coverage_cutoff='2026-10-13',
                   coverage_complete=False, admitted=False,
                   independent_review='coverage_stop_audit and main visually inspected ND238 physical12-14 / ND241 physical29-31')
        if len(row.get('visual_review_pages', [])) > 1:
            row['source_pages'] = row['visual_review_pages']
        events.append(row)
    return events


def main():
    directory = ROOT / 'reports/current-law-v1'
    review = json.loads((directory / 'nd238-nd241-operative-event-candidates.json').read_text(encoding='utf-8'))
    events = build_events(review)
    path = directory / 'event-graph-partial-v1.json'
    graph = json.loads(path.read_text(encoding='utf-8'))
    ids = {row['event_id'] for row in events}
    graph['events'] = [row for row in graph['events'] if row['event_id'] not in ids] + events
    attach(graph)
    path.write_text(json.dumps(graph, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'total': len(graph['events']), 'added': len(events), 'admitted': 0}))


if __name__ == '__main__':
    main()
