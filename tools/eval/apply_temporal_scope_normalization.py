"""Reviewed scope metadata overlay; conditional groups are not flattened."""
import copy
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def apply(graph, review):
    result = copy.deepcopy(graph)
    index = {row['event_id']: row for row in result['events']}
    for row in review['records']:
        event = index[row['event_id']]
        if hashlib.sha256(event['source_quote'].encode('utf-8')).hexdigest() != row['source_quote_sha256']:
            raise ValueError('Source quote hash differs')
        event['normalized_scope'] = row['normalized_scope']
        event['scope_review'] = row
        if row['normalized_scope'] == 'normative_refs':
            targets = []
            for ref in row['normative_refs']:
                label = 'Article' + str(ref['article'])
                for field in ('clause', 'point'):
                    if ref.get(field) is not None:
                        label += f"({ref[field]})"
                targets.append(label)
            event['target_provisions'] = targets
        event['coverage_complete'] = False
    return result


def main():
    directory = ROOT / 'reports/current-law-v1'
    path = directory / 'unstructured-target-normalization-review.json'
    verdict = json.loads((directory / 'unstructured-target-independent-repair-verdict.json').read_text(encoding='utf-8'))
    if hashlib.sha256(path.read_bytes()).hexdigest() != verdict['input_sha256']:
        raise ValueError('Review artifact differs')
    graphpath = directory / 'event-graph-partial-v1.json'
    graph = apply(json.loads(graphpath.read_text(encoding='utf-8')), json.loads(path.read_text(encoding='utf-8')))
    graphpath.write_text(json.dumps(graph, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    print(json.dumps({'events':len(graph['events']), 'admitted':0}))


if __name__ == '__main__':
    main()
