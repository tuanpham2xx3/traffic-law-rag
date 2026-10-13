"""Import independently visually checked TT30 observations, not coverage."""
import json
from pathlib import Path
from tools.eval.map_current_law_event_identities import attach

ROOT = Path(__file__).resolve().parents[2]
STABLE_IDS = {'Điều 32 khoản 1': 1, 'Điều 32 khoản 2 điểm a': 2,
              'Điều 31': 3, 'Điều 32 khoản 2 điểm b': 4, 'Điều 32 khoản 2 điểm c': 5}


def build_events(review):
    events = []
    for observation in review['observations']:
        index = STABLE_IDS[observation['source_provision']]
        event = dict(observation)
        event.update(event_id=f'tt30-observation-{index}', source_doc='TT-30-2026-BXD',
                     target_doc=observation.get('target_doc', 'TT-30-2026-BXD'),
                     target_provision=observation.get('target_provision', observation['source_provision']),
                     source_url=review['source_url'], source_snapshot_sha256=review['source_snapshot_sha256'],
                     review_status='reviewed_source_relative', coverage_cutoff='2026-10-13', coverage_complete=False,
                     independent_review='coverage_stop_audit extracted and visually reviewed; main independently visually reviewed physical35')
        if event['kind'] == 'repeal':
            event['kind'] = 'repeal' if event['target_doc'] == 'TT-47-2024-BGTVT' else 'repeal_partial'
        events.append(event)
    return events


def main():
    review = json.loads((ROOT / 'reports/current-law-v1/tt30-operative-review.json').read_text(encoding='utf-8'))
    path = ROOT / 'reports/current-law-v1/event-graph-partial-v1.json'
    graph = json.loads(path.read_text(encoding='utf-8'))
    events = build_events(review)
    graph['events'] = [event for event in graph['events'] if not event['event_id'].startswith('tt30-observation-')] + events
    attach(graph)
    path.write_text(json.dumps(graph, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'added': len(events), 'total': len(graph['events']), 'admitted': 0}))


if __name__ == '__main__':
    main()
