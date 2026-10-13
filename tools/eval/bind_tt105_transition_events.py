"""Bind visually checked split dates; never infer uniform TT105 commencement."""
import json
import hashlib
from pathlib import Path
from tools.eval.map_current_law_event_identities import attach

ROOT = Path(__file__).resolve().parents[2]


def verify_source_bytes(source, root=ROOT):
    local = (root / source['local_path']).resolve()
    remote = (root / 'reports/current-law-v1/relation-sources/tt105-remote.pdf').resolve()
    if not local.is_relative_to(root.resolve()):
        raise ValueError('Source path escapes root')
    if any(hashlib.sha256(path.read_bytes()).hexdigest() != source['sha256'] for path in (local, remote)):
        raise ValueError('Local/remote source bytes do not match pinned hash')


def main():
    review = json.loads((ROOT / 'reports/current-law-v1/tt65-incoming-review.json').read_text(encoding='utf-8'))
    findings = {finding['id']: finding for finding in review['findings']}
    source = next(row for row in review['sources'] if row['doc'] == '105/2026/TT-BCA')
    verify_source_bytes(source)
    equivalence = source['remote_byte_equivalence']
    if not isinstance(equivalence, str) or equivalence not in {'verified_byte_identical', 'verified', 'verified_sha256_identical'}:
        # Accept the explicit object only when the two hashes agree.
        equivalence = source['remote_byte_equivalence']
        if not isinstance(equivalence, dict) or equivalence.get('status') != 'verified_byte_identical':
            raise ValueError('Remote byte equivalence must be verified before source binding')
    path = ROOT / 'reports/current-law-v1/event-graph-partial-v1.json'
    graph = json.loads(path.read_text(encoding='utf-8'))
    events = []
    for key in ('tt105-art6-2-end-simulation', 'tt105-art6-3-old-theory-transition',
                'tt105-art6-4-pending-registrations', 'tt105-art6-5-restoration-theory-only'):
        finding = findings[key]
        event = dict(event_id=key, kind='repeal_partial' if finding['kind'] == 'end' else 'transition',
                     source_doc='TT-105-2026-BCA', target_doc='TT-65-2024-BCA',
                     target_provision=finding.get('target_provisions', finding.get('source_provision')),
                     effective_from=finding['effective_from'], source_quote=finding['source_quote'],
                     source_page=5, source_url='https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/7/thong-tu-105.2026.tt-bca-ngay-26.6.2026.pdf',
                     source_snapshot_sha256=source['sha256'], coverage_cutoff='2026-10-13',
                     review_status='reviewed_source_relative', coverage_complete=False,
                     independent_review='worker corrected pixel quotes; main independently inspected physical5')
        event['target_provision'] = str(event['target_provision'])
        if finding.get('transition_until_inclusive'):
            event['transition_until'] = finding['transition_until_inclusive']
        if key.endswith('restoration-theory-only'):
            event['conditions'] = 'Only a person with an automobile driving licence whose points are exhausted; do not extend to all licence categories.'
        events.append(event)
    finding = findings['tt105-art1-replace-tt65-art6']
    events.append(dict(event_id='tt105-new-art6-1-3-deferred-start', kind='start',
                       source_doc='TT-105-2026-BCA', target_doc='TT-65-2024-BCA',
                       target_provision='Article 6(1), Article 6(2), Article 6(3), TT105 replacement edition only',
                       effective_from='2027-07-01', source_quote=finding['date_source_quote'], source_page=5,
                       source_url=events[0]['source_url'], source_snapshot_sha256=source['sha256'],
                       coverage_cutoff='2026-10-13', review_status='reviewed_source_relative', coverage_complete=False,
                       independent_review=events[0]['independent_review']))
    ids = {event['event_id'] for event in events}
    graph['events'] = [event for event in graph['events'] if event['event_id'] not in ids] + events
    attach(graph)
    path.write_text(json.dumps(graph, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'events': len(graph['events']), 'admitted': 0}))


if __name__ == '__main__':
    main()
