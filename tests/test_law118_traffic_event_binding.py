import hashlib
from tools.eval.bind_law118_traffic_events import build_events


def test_mixed_commencement_splits_source_date_from_obligation_date(tmp_path):
    (tmp_path / 'source.pdf').write_bytes(b'source')
    review = {'local_pdf': 'source.pdf', 'source_sha256': hashlib.sha256(b'source').hexdigest(),
        'source_url': 'https://datafiles.chinhphu.vn/source.pdf',
        'amendments': [{'source_provision': 'Article7(20)', 'physical_pages': [21],
            'target_doc': 'LAW-TTATGTDB-2024', 'targets': [{'article': 88, 'clause': '2'}, {'article': 88, 'clause': '2a'}],
            'amendment_effective_from': None,
            'full_contiguous_quote': '20. Sửa đổi\na) Sửa đổi khoản 2:\n“2. Có hiệu lực từ ngày 01 tháng 7 năm 2026.”;\nb) Bổ sung khoản 2a:\n“2a. Lộ trình camera 2028 và 2029.”.'}]}
    events = build_events(review, tmp_path)
    assert len(events) == 2
    early, general = events
    assert early['effective_from'] == '2026-01-01'
    assert early['target_provision'] == 'Article88(2)'
    assert early['embedded_target_effective_from'] == '2026-07-01'
    assert general['effective_from'] == '2026-07-01'
    assert general['target_provision'] == 'Article88(2a)'
    assert not early['coverage_complete']
