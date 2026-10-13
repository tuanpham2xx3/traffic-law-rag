import json
from pathlib import Path


def test_tt13_twelve_clauses_are_source_bound_without_page_furniture():
    graph = json.loads(Path('reports/current-law-v1/event-graph-partial-v1.json').read_text(encoding='utf-8'))
    rows = [row for row in graph['events'] if row['event_id'].startswith('tt13-art12-clause-')]
    assert len(rows) == 12
    assert {row['event_id'] for row in rows} == {f'tt13-art12-clause-{i}' for i in range(1, 13)}
    for row in rows:
        assert 'CÔNG BÁO/' not in row['source_quote']
        assert row['effective_from'] == '2025-03-01'
        assert row['coverage_complete'] is False
        assert row['target_doc'] == 'TT-79-2024-BCA'
        assert row['source_page'] in {26, 27, 28}
