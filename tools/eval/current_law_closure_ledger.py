"""Conservative G3 readiness ledger; source presence is never chain closure."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def assess(inventory, snapshots, graph):
    rows = []
    for document in inventory:
        identity = document['canonical_legal_id']
        sources = [row for row in snapshots['sources'] if row.get('canonical_legal_id') == identity]
        outgoing = [row['event_id'] for row in graph['events'] if row.get('source_canonical_id') == identity]
        incoming = [row['event_id'] for row in graph['events']
                    if row.get('target_canonical_id') == identity and row.get('source_canonical_id') != identity]
        rows.append({'canonical_legal_id': identity, 'physical_doc_ids': document['physical_doc_ids'],
                     'snapshot_count': len(sources), 'source_content_review_statuses': sorted({
                         row.get('source_content_status', 'UNVERIFIED') for row in sources}),
                     'outgoing_observation_ids': outgoing, 'incoming_observation_ids': incoming,
                     'coverage_complete': False, 'current_applicability': 'unknown',
                     'certificate': None, 'gate': 'G3_NOT_CLOSED',
                     'required_next_checks': ['incoming search through cutoff with query evidence',
                         'complete outgoing provision mapping', 'source-bound target existence',
                         'independent review and transition fact coverage']})
    return {'schema': 'current-law-closure-readiness-v1', 'coverage_cutoff': '2026-10-13',
            'documents': rows, 'identity_count': len(rows),
            'identities_with_snapshots': sum(row['snapshot_count'] > 0 for row in rows),
            'closed_identity_count': 0, 'allowlist': [], 'admitted_event_count': 0,
            'gate': 'STOP_NOT_MET_SOURCE_COVERAGE',
            'execution_stop': False,
            'note': 'Readiness inventory only. Continue feasible G1/G2; zero certificates are issued by this collector.'}


def main():
    directory = ROOT / 'reports/current-law-v1'
    inventory = [json.loads(line) for line in (directory / 'g0/document-inventory.jsonl').read_text(encoding='utf-8').splitlines()]
    snapshots = json.loads((directory / 'snapshots-all-identities-manifest.json').read_text(encoding='utf-8'))
    graph = json.loads((directory / 'event-graph-partial-v1.json').read_text(encoding='utf-8'))
    result = assess(inventory, snapshots, graph)
    (directory / 'closure-readiness.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({key: result[key] for key in ['identity_count', 'identities_with_snapshots', 'closed_identity_count', 'execution_stop']}))


if __name__ == '__main__':
    main()
