import hashlib
import json
import pytest
from tools.eval.bind_nd241_review import bind_part


def test_rejected_independent_quote_cannot_enter_graph(tmp_path):
    source = tmp_path / 'source.pdf'
    source.write_bytes(b'source')
    review = {'source_pdf': 'source.pdf', 'source_sha256': hashlib.sha256(b'source').hexdigest(),
              'records': [{'source_article': 1, 'physical_pages': [2], 'source_quote': 'quoted',
                           'targets': [{'article': '4'}]}]}
    path = tmp_path / 'review.json'
    path.write_text(json.dumps(review), encoding='utf-8')
    verdict = {'reviewed_artifact_sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
               'records': [{'source_article': 1, 'verdict': 'REJECT'}]}
    with pytest.raises(ValueError, match='independent'):
        bind_part(path, verdict, tmp_path)


def test_review_changes_invalidate_independent_verdict(tmp_path):
    path = tmp_path / 'review.json'
    path.write_text('{}', encoding='utf-8')
    with pytest.raises(ValueError, match='artifact hash'):
        bind_part(path, {'reviewed_artifact_sha256': '0' * 64}, tmp_path)


def test_reviewed_part1_stays_source_relative():
    from pathlib import Path
    path = Path('reports/current-law-v1/nd241-full-quote-review-part1.json')
    verdict = json.loads(Path('reports/current-law-v1/nd241-part1-independent-verdict.json').read_text(encoding='utf-8'))
    events = bind_part(path, verdict)
    assert len(events) == 8
    assert all(not event['coverage_complete'] for event in events)
    assert all(event['review_status'] == 'reviewed_source_relative' for event in events)
