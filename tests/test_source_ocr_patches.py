from tools.data.source_ocr_patches import apply_page_patches
import math
import hashlib
import json
import pytest
from pathlib import Path
from tools.data.source_ocr_patches import build_review_draft
from traffic_corpus.ingestion.gemini_ocr_review import NineRouterOcrReviewer, ReviewerConfig
from traffic_corpus.ingestion.ocr_v2 import _page_png


def test_repeated_original_uses_context_without_global_replace():
    text = 'mức chỉ đúng; nội dung chỉ khác'
    issue = dict(original='chỉ', suggestion='chi', left_context='nội dung ', right_context=' khác', source_support='page_image', confidence=.99)
    result, ledger = apply_page_patches(text, [issue])
    assert result == 'mức chỉ đúng; nội dung chi khác'
    assert ledger[0]['status'] == 'applied_to_review_draft'


def test_ambiguous_and_unbacked_changes_remain_unresolved():
    text = 'chỉ chỉ'
    result, ledger = apply_page_patches(text, [dict(original='chỉ', suggestion='chi', source_support='page_image', confidence=.99)])
    assert result == text
    assert ledger[0]['status'] == 'unresolved'


def test_overlapping_edits_are_not_silently_combined():
    text = 'số tiền 100'
    issues = [dict(original='số tiền', suggestion='tiền', source_support='page_image', confidence=.99),
              dict(original='tiền 100', suggestion='tiền 200', source_support='page_image', confidence=.99)]
    result, ledger = apply_page_patches(text, issues)
    assert result == text
    assert all(x['status'] == 'unresolved' for x in ledger)


def test_nan_confidence_does_not_admit_a_patch():
    text, ledger = apply_page_patches('a', [dict(original='a', suggestion='b', source_support='page_image', confidence=math.nan)])
    assert text == 'a'
    assert ledger[0]['status'] == 'unresolved'


def test_overlapping_occurrences_are_ambiguous():
    text, ledger = apply_page_patches('111', [dict(original='11', suggestion='22', source_support='page_image', confidence=.99)])
    assert text == '111'
    assert ledger[0]['status'] == 'unresolved'


@pytest.mark.parametrize('tamper', ['text', 'doc_id', 'image'])
def test_review_draft_rejects_changed_source_packet(tmp_path, tamper):
    import pymupdf
    pdf = tmp_path / 'source.pdf'
    document = pymupdf.open()
    document.new_page()
    document.save(pdf)
    document.close()
    raw, reviewed, output = [tmp_path / name for name in ['raw', 'reviewed', 'output']]
    pages = raw / 'raw_candidates' / 'D'
    pages.mkdir(parents=True)
    reviewed.mkdir()
    doc = dict(doc_id='D', source_pdf=str(pdf), source_sha256=hashlib.sha256(pdf.read_bytes()).hexdigest(), pages=1)
    manifest = dict(status='complete', documents=[doc], paddle_config={'dpi': 72})
    for root in [raw, reviewed]:
        (root / 'run_manifest.json').write_text(json.dumps(manifest), encoding='utf-8')
    key = NineRouterOcrReviewer(ReviewerConfig(model='model'))._cache_key(
        doc_id='D', page=1, text='original', extract_method='tesseract', image_png=_page_png(pdf, 1, dpi=72))
    page = dict(doc_id='D', page=1, text='original', method='tesseract')
    if tamper == 'text':
        page['text'] = 'changed'
    elif tamper == 'doc_id':
        page['doc_id'] = 'OTHER'
    elif tamper == 'image':
        key = 'wrong-image-key'
    (pages / '0001.json').write_text(json.dumps(page), encoding='utf-8')
    review = dict(doc_id='D', page=1, review_mode='image_and_text', requested_model='model', actual_model='model', cache_key=key, issues=[])
    (reviewed / 'gemini_reviews.jsonl').write_text(json.dumps(review)+'\n', encoding='utf-8')
    with pytest.raises(ValueError, match='identity|reference'):
        build_review_draft(raw, reviewed, output)
    assert not output.exists()
