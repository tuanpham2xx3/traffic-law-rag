import hashlib
import pytest
from tools.data.build_source_clean_review_bundle import validate_source_pdf


def test_changed_pdf_is_rejected(tmp_path):
    pdf=tmp_path/'source.pdf'
    pdf.write_bytes(b'%PDF-original')
    sha=hashlib.sha256(pdf.read_bytes()).hexdigest()
    md=tmp_path/'source.md'
    md.write_text(f'---\ndoc_id: D\nsource_pdf: {pdf.as_posix()}\nsource_sha256: {sha}\npage_count: 6\n---\ntext',encoding='utf-8')
    assert validate_source_pdf(md,sha)['sha256']==sha
    pdf.write_bytes(b'%PDF-changed')
    with pytest.raises(ValueError,match='PDF source'):
        validate_source_pdf(md,sha)
