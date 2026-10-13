"""Exact metadata target lookup; no fuzzy fallback and no legal admission."""
import json
import re
from pathlib import Path
from tools.eval.current_law_coverage import ALIASES

ROOT = Path(__file__).resolve().parents[2]


def match_target(chunks, identity, label):
    match = re.fullmatch(r'Article(\d+[a-z]?)(?:\((\d+[a-z]?)\))?(?:\(([a-zđ])\))?', label)
    if not match:
        return None
    article, clause, point = match.groups()
    hits = []
    for chunk in chunks:
        path = chunk.get('article_path', {})
        if ALIASES.get(chunk['doc_id'], chunk['doc_id']) != identity or path.get('appendix'):
            continue
        if path.get('article') != 'Điều ' + article:
            continue
        if clause is not None and str(path.get('clause')) != clause:
            continue
        if point is not None and path.get('point') != point:
            continue
        hits.append(chunk['chunk_id'])
    return hits


def main():
    directory = ROOT / 'reports/current-law-v1'
    corpus = ROOT / 'reports/validity-current-v1/candidate-reviewed-v1/candidate-corpus.jsonl'
    chunks = [json.loads(line) for line in corpus.read_text(encoding='utf-8').splitlines() if line.strip()]
    graph = json.loads((directory / 'event-graph-partial-v1.json').read_text(encoding='utf-8'))
    rows = []
    for event in graph['events']:
        for target in event.get('target_provisions', [event['target_provision']]):
            hits = match_target(chunks, event['target_canonical_id'], target)
            rows.append({'event_id': event['event_id'], 'target': target, 'chunk_ids': hits,
                         'status': 'UNSTRUCTURED_TARGET' if hits is None else 'MATCHED_METADATA' if hits else 'NOT_IN_PINNED_CORPUS',
                         'admitted': False})
    result = {'rows': rows, 'counts': {status: sum(row['status'] == status for row in rows)
              for status in sorted({row['status'] for row in rows})}, 'coverage_complete': False,
              'note': 'Matching old target metadata does not supply amended text or close incoming history.'}
    (directory / 'target-corpus-mapping.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(result['counts']))


if __name__ == '__main__':
    main()
