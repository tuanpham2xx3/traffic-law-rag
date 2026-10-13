import hashlib
import json
from pathlib import Path
import pytest
from tools.eval.bind_tt30_events import build_events
from tools.eval.bind_tt105_transition_events import verify_source_bytes


def test_tt30_reordered_observations_keep_ids_and_scope():
    review = json.loads(Path('reports/current-law-v1/tt30-operative-review.json').read_text(encoding='utf-8'))
    expected = {row['event_id']: row for row in build_events(review)}
    review['observations'].reverse()
    actual = {row['event_id']: row for row in build_events(review)}
    assert actual == expected
    assert actual['tt30-observation-2']['kind'] == 'repeal'
    assert actual['tt30-observation-4']['kind'] == 'repeal_partial'


def test_equivalence_label_cannot_override_source_bytes(tmp_path):
    local = tmp_path / 'local.pdf'
    local.write_bytes(b'original')
    remote = tmp_path / 'reports/current-law-v1/relation-sources/tt105-remote.pdf'
    remote.parent.mkdir(parents=True)
    remote.write_bytes(b'different')
    source = {'local_path': 'local.pdf', 'sha256': hashlib.sha256(b'original').hexdigest(),
              'remote_byte_equivalence': 'verified'}
    with pytest.raises(ValueError, match='pinned hash'):
        verify_source_bytes(source, tmp_path)
    remote.write_bytes(b'original')
    verify_source_bytes(source, tmp_path)


def test_road_law_graph_preserves_early_start_and_conditional_repeal():
    graph = json.loads(Path('reports/current-law-v1/event-graph-partial-v1.json').read_text(encoding='utf-8'))
    events = {row['event_id']: row for row in graph['events']}
    assert events['law35-general-start']['effective_from'] == '2025-01-01'
    early = events['law35-early-start']
    assert early['effective_from'] == '2024-10-01'
    assert early['target_provision'] == 'Article42(2)(a),(b), Article43, Article50, Article84(1)'
    repeal = events['law35-repeal-law23-conditional']
    assert repeal['kind'] == 'repeal_partial'
    assert 'except' in repeal['target_provision']
    assert not repeal['coverage_complete']
    assert repeal['review_status'] == 'reviewed_source_relative'


def test_nd238_delayed_device_target_is_l_not_d():
    from tools.eval.bind_nd238_nd241_operative_events import build_events as build_nd
    review = json.loads(Path('reports/current-law-v1/nd238-nd241-operative-event-candidates.json').read_text(encoding='utf-8'))
    events = {row['event_id']: row for row in build_nd(review)}
    delayed = events['nd-238-2026-operative-2']
    assert 'Article20(5)(l)' in delayed['target_provision']
    assert 'điểm l khoản 5 Điều 20' in delayed['source_quote']
    assert delayed['effective_from'] == '2028-01-01'
    assert not delayed['admitted']
