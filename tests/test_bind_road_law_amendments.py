import hashlib
import pytest
from tools.eval.bind_road_law_amendments import build_events


def fixture(tmp_path):
    (tmp_path / 'source.pdf').write_bytes(b'source')
    return {'documents': [{'source_doc': '118/2025/QH15', 'local_pdf': 'source.pdf',
        'source_url': 'https://datafiles.chinhphu.vn/source.pdf',
        'sha256': hashlib.sha256(b'source').hexdigest(), 'effective_from': '2026-07-01',
        'amendments': [{'source_provision': 'Article8(10)', 'physical_pages': [24],
            'target_doc': 'LAW-DUONGBO-2024', 'target_provisions': ['Article10(4)', 'Article83'],
            'full_contiguous_quote': '10. Bãi bỏ khoản 4 Điều 10, Điều 83.'}]}]}


def test_partial_repeal_keeps_each_exact_target_and_date(tmp_path):
    events = build_events(fixture(tmp_path), tmp_path)
    assert len(events) == 1
    assert events[0]['kind'] == 'repeal_partial'
    assert events[0]['target_provisions'] == ['Article10(4)', 'Article83']
    assert events[0]['effective_from'] == '2026-07-01'
    assert not events[0]['coverage_complete']


def test_changed_bytes_cannot_be_bound(tmp_path):
    review = fixture(tmp_path)
    (tmp_path / 'source.pdf').write_bytes(b'changed')
    with pytest.raises(ValueError, match='hash'):
        build_events(review, tmp_path)


def test_nd243_insert_does_not_become_whole_document_replacement(tmp_path):
    review = fixture(tmp_path)
    doc = review['documents'][0]
    doc['source_doc'] = '243/2025/NĐ-CP'
    doc['effective_from'] = '2025-09-11'
    amendment = doc['amendments'][0]
    amendment.update(source_provision='Article79', target_doc='ND-165-2024',
                     target_provisions=['Article51(3b)'], full_contiguous_quote='Điều 79. Bổ sung khoản 3b.')
    event = build_events(review, tmp_path)[0]
    assert event['kind'] == 'amend'
    assert event['target_provisions'] == ['Article51(3b)']
    assert event['effective_from'] == '2025-09-11'
