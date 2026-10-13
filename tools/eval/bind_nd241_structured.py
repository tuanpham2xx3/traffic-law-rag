"""Bind reviewed per-target ND241 observations without current-law admission."""
import hashlib
import json
import re
from pathlib import Path
from tools.eval.map_current_law_event_identities import attach

ROOT = Path(__file__).resolve().parents[2]


def build_events(data):
    pool = {row['quote_id']: re.sub(r'\s+', ' ', row['source_quote']).strip() for row in data['quote_pool']}
    events = []
    for row in data['candidates']:
        quote = re.sub(r'\s+', ' ', row['source_quote_fragment']).strip()
        if not quote or quote not in pool[row['source_quote_id']]:
            raise ValueError('Quote fragment not literal in reviewed pool')
        target = row['target']
        normative = target['kind'] == 'normative_provision'
        label = 'Article' + str(target['article']) if normative else json.dumps(target, ensure_ascii=False)
        if normative:
            for key in ('clause', 'point'):
                if target.get(key) is not None:
                    label += f"({target[key]})"
        events.append(dict(event_id='nd241-structured-' + row['candidate_id'],
            kind='repeal_partial' if row['operation'] == 'repeal' else 'amend', operation=row['operation'],
            source_doc='ND-241-2026', target_doc=target['document'], source_provision=row['source_provision'],
            target_provision=label, target_provisions=[label] if normative else [], target_scope=target,
            source_quote=quote, source_page=row['physical_pages'][0], source_pages=row['physical_pages'],
            source_url='https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/7/241-ndcp.signed.pdf',
            source_snapshot_sha256=data['source_sha256'], effective_from=row['effective_from_source_relative'],
            coverage_cutoff='2026-10-13', coverage_complete=False, review_status='reviewed_source_relative',
            evidence_role='normative_amendment' if normative else 'appendix_instruction',
            conditions=row['transition_caveat'], payload_reviewed=False))
    return events


def main():
    directory = ROOT / 'reports/current-law-v1'
    path = directory / 'nd241-structured-event-candidates.json'
    verdict = json.loads((directory / 'nd241-structured-independent-verdict.json').read_text(encoding='utf-8'))
    if hashlib.sha256(path.read_bytes()).hexdigest() != verdict['input_sha256'] or verdict['accept_count'] != 112:
        raise ValueError('Independent verdict/hash mismatch')
    data = json.loads(path.read_text(encoding='utf-8'))
    if hashlib.sha256((ROOT / data['source_pdf']).read_bytes()).hexdigest() != data['source_sha256']:
        raise ValueError('Source hash mismatch')
    events = build_events(data)
    graphpath = directory / 'event-graph-partial-v1.json'
    graph = json.loads(graphpath.read_text(encoding='utf-8'))
    graph['events'] = [row for row in graph['events'] if not row['event_id'].startswith('nd241-structured-')] + events
    attach(graph)
    graphpath.write_text(json.dumps(graph, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'added': len(events), 'total': len(graph['events']), 'admitted': 0}))


if __name__ == '__main__':
    main()
