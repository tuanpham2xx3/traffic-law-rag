import json
from pathlib import Path


def events():
    graph = json.loads(Path('reports/current-law-v1/event-graph-partial-v1.json').read_text(encoding='utf-8'))
    return {row['event_id']: row for row in graph['events']}


def test_tt105_deferred_edition_and_vehicle_scope_are_not_generalized():
    rows = events()
    deferred = rows['tt105-new-art6-1-3-deferred-start']
    assert deferred['effective_from'] == '2027-07-01'
    assert 'replacement edition only' in deferred['target_provision']
    theory = rows['tt105-art6-5-restoration-theory-only']
    assert 'ô tô' in theory['source_quote']
    assert 'automobile' in theory['conditions']
    assert rows['tt105-art6-3-old-theory-transition']['transition_until'] == '2027-06-30'
    assert rows['tt105-art6-2-end-simulation']['effective_from'] == '2026-07-01'


def test_tt30_certificate_transition_has_no_invented_fixed_expiry():
    rows = events()
    transition = rows['tt30-observation-3']
    assert transition['transition_until'] is None
    assert 'own printed validity expiry' in transition['condition']
    assert rows['tt30-observation-2']['target_doc'] == 'TT-47-2024-BGTVT'
