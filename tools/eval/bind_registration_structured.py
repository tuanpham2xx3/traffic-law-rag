"""Reviewed registration observations with distinct normative/form roles."""
import hashlib
import json
from pathlib import Path
from tools.eval.map_current_law_event_identities import attach

ROOT = Path(__file__).resolve().parents[2]


def build_events(review, root=ROOT):
    events = []
    for record in review['records']:
        path = (root / record['source_pdf']).resolve()
        if not path.is_relative_to(root.resolve()) or hashlib.sha256(path.read_bytes()).hexdigest() != record['source_sha256']:
            raise ValueError('Source hash/path mismatch')
        target = record['target_ref']
        normative = target['kind'] == 'normative_provision'
        label = 'Article' + str(target['article']) if normative else json.dumps(target, ensure_ascii=False)
        if normative:
            for field in ('clause', 'point'):
                if target.get(field) is not None:
                    label += f"({target[field]})"
        events.append(dict(event_id='registration-full-' + record['candidate_id'], kind='amend',
            source_doc=record['source_doc'], target_doc=record['target_doc'], source_provision=record['source_provision'],
            target_provision=label, target_provisions=[label] if normative else [], target_scope=target,
            source_quote=record['source_quote'], source_page=record['physical_pages'][0], source_pages=record['physical_pages'],
            source_url=record['source_url'], source_snapshot_sha256=record['source_sha256'],
            effective_from=record['effective_from'], coverage_cutoff='2026-10-13', coverage_complete=False,
            review_status='reviewed_source_relative', evidence_role='normative_amendment' if normative else 'form_instruction',
            payload_reviewed=False, independent_review='main original pixel review TT51p1-3 / TT37p1,3'))
    return events


def main():
    directory = ROOT / 'reports/current-law-v1'
    path = directory / 'registration-structured-event-candidates.json'
    verdict = json.loads((directory / 'registration-structured-independent-verdict.json').read_text(encoding='utf-8'))
    if hashlib.sha256(path.read_bytes()).hexdigest() != verdict['artifact_sha256'] or verdict['rejected_candidate_count']:
        raise ValueError('Independent verdict mismatch/rejection')
    events = build_events(json.loads(path.read_text(encoding='utf-8')))
    graphpath = directory / 'event-graph-partial-v1.json'
    graph = json.loads(graphpath.read_text(encoding='utf-8'))
    graph['events'] = [row for row in graph['events'] if not row['event_id'].startswith('registration-full-')] + events
    attach(graph)
    graphpath.write_text(json.dumps(graph, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'added': len(events), 'total': len(graph['events']), 'admitted': 0}))


if __name__ == '__main__':
    main()
