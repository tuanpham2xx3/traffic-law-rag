from pathlib import Path

from scripts.build_gold_pdf_review_html import build_html, citation_payload, pdf_href


def test_pdf_link_uses_relative_path_and_physical_page(tmp_path: Path):
    output = tmp_path / "eval" / "review.html"
    pdf = tmp_path / "sources" / "pdfs" / "LAW-DUONGBO-2024.pdf"
    pdf.parent.mkdir(parents=True)
    pdf.write_bytes(b"%PDF-1.4")
    by_id = {"chunk": {"chunk_id": "chunk", "doc_id": "LAW-DUONGBO-2024", "page_start": 14, "text": "Nguồn"}}
    source = citation_payload("chunk", by_id, pdf.parent, output)
    assert source["href"] == "../sources/pdfs/LAW-DUONGBO-2024.pdf#page=14"
    assert pdf_href(output, pdf, 14) == source["href"]


def test_review_html_escapes_untrusted_gold_and_links_pdf(tmp_path: Path):
    output = tmp_path / "review.html"
    pdf = tmp_path / "DOC.pdf"
    pdf.write_bytes(b"%PDF-1.4")
    chunks = {"id1": {"chunk_id": "id1", "doc_id": "DOC", "page_start": 2, "text": "evidence"}}
    cases = [{"id": "q1", "status": "provisional_ai_generated", "question": "<script>alert(1)</script>", "expected_citations": ["id1"]}]
    page = build_html(cases, chunks, tmp_path, output, {"DOC": pdf})
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in page
    assert 'href="DOC.pdf#page=2"' in page
    assert "provisional_ai_generated" in page
