from pathlib import Path

from traffic_corpus.ingestion.cli import ManifestEntry
from traffic_corpus.ingestion.ocr_v2 import _frontmatter


def test_unreviewed_ocr_does_not_claim_gemini_review():
    entry = ManifestEntry('a.pdf', 'D', '', '', '')
    assert _frontmatter(entry, Path('a.pdf'), 1)['ocr_review'] is None


def test_reviewed_ocr_names_the_actual_configured_model():
    entry = ManifestEntry('a.pdf', 'D', '', '', '')
    assert _frontmatter(entry, Path('a.pdf'), 1, review_model='ag/model')['ocr_review'] == 'ag/model'
