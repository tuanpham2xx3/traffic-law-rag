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
def test_multitarget_overlay_has_no_unmentioned_articles():
    from tools.eval.bind_tt13_registration_events import apply_multitarget_review
    import json
    from pathlib import Path
    review = json.loads(Path('reports/current-law-v1/tt13-registration-multitarget-review.json').read_text(encoding='utf-8'))
    events = [{'event_id': 'tt13-art12-clause-10'}, {'event_id': 'tt13-art12-clause-12'}]
    apply_multitarget_review(events, review)
    assert len(events[0]['target_provisions']) == 14
    assert 'Article10(1)' in events[0]['target_provisions']
    assert all(not label.startswith(('Article16', 'Article23', 'Article24', 'Article39')) for label in events[0]['target_provisions'])
    assert events[1]['evidence_role'] == 'form_replacement_instruction'
    assert not events[1]['form_payload_reviewed']

