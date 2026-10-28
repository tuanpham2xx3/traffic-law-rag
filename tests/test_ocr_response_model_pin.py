import json

import pytest

from traffic_corpus.ingestion import gemini_ocr_review as mod


def test_explicit_response_pin_retains_requested_and_actual(monkeypatch, tmp_path):
    def response(url, **kwargs):
        if url.endswith('/models'):
            return {'data': [{'id': 'ag/gemini-3.8-flash-high'}]}
        return {'model': 'gemini-3.8-flash-n', 'choices': [{'message': {'content': json.dumps(
            {'doc_id': 'D', 'page': 1, 'verdict': 'clean', 'issues': []})}}]}
    monkeypatch.setattr(mod, '_json_request', response)
    reviewer = mod.NineRouterOcrReviewer(mod.ReviewerConfig(
        model='ag/gemini-3.8-flash-high', expected_response_model='gemini-3.8-flash-n', cache_dir=tmp_path))
    assert reviewer.preflight()['actual_model'] == 'gemini-3.8-flash-n'
    result = reviewer.review_page(doc_id='D', page=1, text='text', extract_method='tesseract')
    assert result['requested_model'] == 'ag/gemini-3.8-flash-high'
    assert result['actual_model'] == 'gemini-3.8-flash-n'
    cache = tmp_path / (result['cache_key'] + '.json')
    stored = json.loads(cache.read_text(encoding='utf-8'))
    stored['actual_model'] = 'unexpected-model'
    cache.write_text(json.dumps(stored), encoding='utf-8')
    with pytest.raises(mod.OcrReviewError, match='cache identity'):
        reviewer.review_page(doc_id='D', page=1, text='text', extract_method='tesseract')


def test_unexpected_response_model_still_rejected(monkeypatch):
    monkeypatch.setattr(mod.NineRouterOcrReviewer, 'discover_models', lambda self: ['ag/gemini-3.8-flash-high'])
    monkeypatch.setattr(mod.NineRouterOcrReviewer, '_request_with_retry', lambda self, payload: {'model': 'other'})
    reviewer = mod.NineRouterOcrReviewer(mod.ReviewerConfig(
        model='ag/gemini-3.8-flash-high', expected_response_model='gemini-3.8-flash-n'))
    with pytest.raises(mod.OcrReviewError, match='model mismatch'):
        reviewer.preflight()


def test_response_model_pin_changes_cache_identity(tmp_path):
    first = mod.NineRouterOcrReviewer(mod.ReviewerConfig(model='alias', expected_response_model='a', cache_dir=tmp_path))
    second = mod.NineRouterOcrReviewer(mod.ReviewerConfig(model='alias', expected_response_model='b', cache_dir=tmp_path))
    kwargs = dict(doc_id='D', page=1, text='text', extract_method='tesseract', image_png=None)
    assert first._cache_key(**kwargs) != second._cache_key(**kwargs)
