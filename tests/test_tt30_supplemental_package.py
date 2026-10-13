import hashlib
import json
from pathlib import Path

import fitz
import pytest

from tools.eval.build_tt30_supplemental_package import build_package


def make_pdf(tmp_path):
    path = tmp_path / "tt30.pdf"
    doc = fitz.open()
    for i in range(35):
        page = doc.new_page()
        if i == 34:
            page.insert_text((50, 80), "Dieu 31. Chuyen tiep\nGiay chung nhan kiem dinh tiep tuc duoc su dung den het thoi han.")
            page.insert_text((50, 140), "Dieu 32. Hieu luc\nCo hieu luc tu ngay 01 thang 7 nam 2026.")
    doc.save(path)
    doc.close()
    return path


def test_package_binds_pdf_page_offsets_and_does_not_claim_admission(tmp_path):
    pdf = make_pdf(tmp_path)
    out = tmp_path / "package.json"
    result = build_package(pdf, out)
    assert result["source_sha256"] == hashlib.sha256(pdf.read_bytes()).hexdigest()
    assert result["chunks"]
    assert all(c["page_start"] == 35 and c["page_end"] == 35 for c in result["chunks"])
    assert all(c["source_sha256"] == result["source_sha256"] for c in result["chunks"])
    assert result["current_law_admitted"] is False
    assert result["pinned_corpus_integration"] is False


def test_package_rejects_wrong_page_count(tmp_path):
    pdf = tmp_path / "short.pdf"
    doc = fitz.open()
    for _ in range(3): doc.new_page()
    doc.save(pdf); doc.close()
    with pytest.raises(ValueError, match="physical page 35"):
        build_package(pdf, tmp_path / "out.json")
