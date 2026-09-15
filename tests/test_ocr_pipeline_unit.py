"""Unit tests for the OCR routing compatibility layer."""

from pathlib import Path

from traffic_corpus.ingestion import cli
from traffic_corpus.ingestion.benchmark import compare_artifacts, render_markdown
from traffic_corpus.ingestion import extract as extract_mod
from traffic_corpus.ingestion import mineru as mineru_mod
from traffic_corpus.ingestion import ocr as ocr_mod
from traffic_corpus.ingestion.quality import evaluate_text_layer_quality, is_text_layer_good, text_layer_route_reasons
from traffic_corpus.ingestion.schema import ExtractBlock, ExtractedDocument
from traffic_corpus.ingestion.render import document_to_markdown
from traffic_corpus.ingestion.safe_ocr_fixer import apply_safe_ocr_fixes
from traffic_corpus.ingestion.vietnamese_ocr_checker import find_ocr_issues


def _doc(text: str, *, method: str = "pdfplumber", page: int = 1) -> ExtractedDocument:
    doc = ExtractedDocument(
        source_file="dummy.pdf",
        method=method,  # type: ignore[arg-type]
        blocks=[
            ExtractBlock(
                text=text,
                page=page,
                method=method,  # type: ignore[arg-type]
            )
        ],
        markdown=text,
    )
    doc.quality = evaluate_text_layer_quality(doc)
    return doc


def test_safe_ocr_fixes_normalize_inverted_bang_point_i_markers():
    fixed, audit = apply_safe_ocr_fixes("điểm h, điểm ¡ khoản 3\n¡) Không giảm tốc độ")
    assert fixed == "điểm h, điểm i khoản 3\ni) Không giảm tốc độ"
    assert {row.fix_id for row in audit} >= {
        "point_i_inverted_bang",
        "point_marker_i_inverted_bang",
    }


def test_quality_gate_accepts_clean_text_layer():
    text = "\u0110i\u1ec1u 1. Ph\u1ea1m vi \u0111i\u1ec1u ch\u1ec9nh\n" + ("N\u1ed9i dung h\u1ee3p l\u1ec7. " * 30)
    doc = _doc(text)
    assert is_text_layer_good(doc)
    assert text_layer_route_reasons(doc.quality) == []


def test_quality_gate_rejects_empty_text_layer():
    doc = ExtractedDocument(source_file="dummy.pdf", method="pdfplumber", blocks=[], markdown="")
    doc.quality = evaluate_text_layer_quality(doc)
    reasons = text_layer_route_reasons(doc.quality)
    assert not is_text_layer_good(doc)
    assert "empty_text_layer" in reasons


def test_page_renderer_keeps_marker_for_empty_page():
    doc = ExtractedDocument(
        source_file="dummy.pdf",
        method="tesseract",
        blocks=[
            ExtractBlock(text="", page=1, method="tesseract"),
            ExtractBlock(text="Nội dung", page=2, method="tesseract"),
        ],
    )
    body = document_to_markdown(doc)
    assert "<!-- tc_page: 1 method: tesseract -->" in body
    assert "<!-- tc_page_empty -->" in body
    assert "<!-- tc_page: 2 method: tesseract -->" in body


def test_quality_gate_accepts_sparse_bad_markers_in_long_text():
    text = "\u0110i\u1ec1u 1. Test\n" + ("N\u1ed9i dung h\u1ee3p l\u1ec7. " * 1000) + "\ufffd"
    doc = _doc(text)
    assert doc.quality["bad_char_count"] == 1
    assert is_text_layer_good(doc)


def test_quality_counts_mineru_diu_article_variant():
    doc = _doc("\u0110iu 1. Test\n" + ("N\u1ed9i dung h\u1ee3p l\u1ec7. " * 30))
    assert doc.quality["article_heading_count"] == 1
    assert is_text_layer_good(doc)


def test_pdf_to_raw_markdown_keeps_pdfplumber_path(monkeypatch):
    text = "\u0110i\u1ec1u 1. Test\n" + ("N\u1ed9i dung. " * 30)
    pdf_doc = _doc(text)
    called = {"mineru": False}

    def fake_pdfplumber(path: str) -> ExtractedDocument:
        return pdf_doc

    def fake_mineru(path: str) -> ExtractedDocument:
        called["mineru"] = True
        raise AssertionError("MinerU should not be called for clean text")

    monkeypatch.setattr(extract_mod, "extract_with_pdfplumber", fake_pdfplumber)
    monkeypatch.setattr(extract_mod, "extract_with_mineru", fake_mineru)

    raw, pages, warnings = extract_mod.pdf_to_raw_markdown("dummy.pdf")
    assert raw == text.strip()
    assert pages == 1
    assert warnings == []
    assert called["mineru"] is False


def test_pdf_to_raw_markdown_falls_back_to_tesseract_when_empty(monkeypatch):
    empty_doc = ExtractedDocument(
        source_file="dummy.pdf",
        method="pdfplumber",
        blocks=[ExtractBlock(text="", page=1, method="pdfplumber")],
        markdown="",
        quality={"page_count": 1, "chars_total": 0, "empty_page_ratio": 1.0},
    )
    ocr_doc = _doc("\u0110i\u1ec1u 1. OCR", method="tesseract")

    def fake_pdfplumber(path: str) -> ExtractedDocument:
        return empty_doc

    def fake_mineru(path: str, **kwargs) -> ExtractedDocument:
        raise RuntimeError("mineru unavailable")

    monkeypatch.setattr(extract_mod, "extract_with_pdfplumber", fake_pdfplumber)
    monkeypatch.setattr(extract_mod, "extract_with_mineru", fake_mineru)
    monkeypatch.setattr("traffic_corpus.ingestion.ocr.extract_with_tesseract", lambda path, **kwargs: ocr_doc)

    raw, pages, warnings = extract_mod.pdf_to_raw_markdown("dummy.pdf")
    assert raw == "\u0110i\u1ec1u 1. OCR"
    assert pages == 1
    assert "ocr_fallback_used" in warnings
    assert "mineru_fallback_error:RuntimeError" in warnings


def test_auto_backend_selects_tesseract_when_mineru_quality_is_worse(monkeypatch):
    empty_doc = ExtractedDocument(
        source_file="dummy.pdf",
        method="pdfplumber",
        blocks=[ExtractBlock(text="", page=1, method="pdfplumber")],
        markdown="",
        quality={"page_count": 1, "chars_total": 0, "empty_page_ratio": 1.0},
    )
    mineru_doc = _doc(("kho\u00e0n " * 40) + "\u0110iu 1. MinerU", method="mineru")
    tesseract_doc = _doc("\u0110i\u1ec1u 1. Tesseract\n" + ("N\u1ed9i dung h\u1ee3p l\u1ec7. " * 20), method="tesseract")

    monkeypatch.setattr(extract_mod, "extract_with_pdfplumber", lambda path: empty_doc)
    monkeypatch.setattr(extract_mod, "extract_with_mineru", lambda path, **kwargs: mineru_doc)
    monkeypatch.setattr("traffic_corpus.ingestion.ocr.extract_with_tesseract", lambda path, **kwargs: tesseract_doc)

    doc = extract_mod.extract_document("dummy.pdf", backend="auto")
    assert doc.method == "tesseract"
    assert any(w.startswith("ocr_quality_selected:tesseract") for w in doc.warnings)


def test_auto_backend_keeps_mineru_when_quality_is_better(monkeypatch):
    empty_doc = ExtractedDocument(
        source_file="dummy.pdf",
        method="pdfplumber",
        blocks=[ExtractBlock(text="", page=1, method="pdfplumber")],
        markdown="",
        quality={"page_count": 1, "chars_total": 0, "empty_page_ratio": 1.0},
    )
    mineru_doc = _doc("\u0110iu 1. MinerU\n" + ("N\u1ed9i dung h\u1ee3p l\u1ec7. " * 20), method="mineru")
    tesseract_doc = _doc("", method="tesseract")

    monkeypatch.setattr(extract_mod, "extract_with_pdfplumber", lambda path: empty_doc)
    monkeypatch.setattr(extract_mod, "extract_with_mineru", lambda path, **kwargs: mineru_doc)
    monkeypatch.setattr("traffic_corpus.ingestion.ocr.extract_with_tesseract", lambda path, **kwargs: tesseract_doc)

    doc = extract_mod.extract_document("dummy.pdf", backend="auto")
    assert doc.method == "mineru"
    assert any(w.startswith("ocr_quality_selected:mineru") for w in doc.warnings)


def test_explicit_mineru_backend_raises_when_unconfigured():
    try:
        extract_mod.pdf_to_raw_markdown("dummy.pdf", backend="mineru")
    except Exception as exc:
        assert "MinerU command is not configured" in str(exc)
    else:  # pragma: no cover
        raise AssertionError("expected explicit MinerU backend to fail when unconfigured")


def test_mineru_subprocess_reads_markdown_output(monkeypatch, tmp_path):
    pdf = tmp_path / "source.pdf"
    pdf.write_bytes(b"%PDF-1.4")

    class Completed:
        returncode = 0
        stdout = ""
        stderr = ""

    calls = []

    def fake_run(argv, **kwargs):
        calls.append((argv, kwargs))
        out_dir = Path(argv[-1])
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "result.md").write_text("\u0110i\u1ec1u 1. MinerU", encoding="utf-8")
        return Completed()

    monkeypatch.setattr(mineru_mod.subprocess, "run", fake_run)

    doc = mineru_mod.extract_with_mineru_subprocess(
        pdf,
        command="mineru {pdf} {out_dir}",
        work_dir=tmp_path / "mineru_raw",
        timeout_seconds=5,
    )

    assert doc.method == "mineru"
    assert doc.markdown == "\u0110i\u1ec1u 1. MinerU"
    assert doc.raw_path
    raw_path = Path(doc.raw_path)
    assert raw_path.parent.name == "mineru_raw"
    assert (raw_path / "command.json").is_file()
    assert (raw_path / "stdout.log").is_file()
    assert calls
    assert calls[0][1]["timeout"] == 5


def test_tesseract_uses_repo_tessdata_when_ready(monkeypatch, tmp_path):
    tessdata = tmp_path / "tessdata"
    tessdata.mkdir()
    (tessdata / "vie.traineddata").write_bytes(b"vie")
    (tessdata / "eng.traineddata").write_bytes(b"eng")
    monkeypatch.setattr(ocr_mod, "_LOCAL_TESSDATA", tessdata)
    monkeypatch.delenv("TESSDATA_PREFIX", raising=False)

    assert ocr_mod._use_repo_tessdata_if_ready() is True
    assert ocr_mod.os.environ["TESSDATA_PREFIX"] == str(tessdata)


def test_process_one_pdf_preserves_markdown_frontmatter(monkeypatch, tmp_path):
    text = "\u0110i\u1ec1u 1. Test\nN\u1ed9i dung."
    extracted = _doc(text, method="pdfplumber")
    extracted.quality["page_count"] = 2
    extracted.warnings.append("w1")

    monkeypatch.setattr(cli, "extract_document", lambda path, **kwargs: extracted)

    out_md = tmp_path / "out.md"
    entry = cli.ManifestEntry(
        relative_path="source.pdf",
        doc_id="DOC-1",
        official_symbol="1/TEST",
        title="Test",
        issuer="Issuer",
    )
    record = cli.process_one_pdf(
        pdf_path=Path("source.pdf"),
        entry=entry,
        out_md=out_md,
        dry_run=False,
    )

    body = out_md.read_text(encoding="utf-8")
    assert record["status"] == "ok"
    assert record["pages"] == 2
    assert record["warnings"] == ["w1"]
    assert record["extract_method"] == "pdfplumber"
    assert "ocr_issues" in record
    assert "doc_id: DOC-1" in body
    assert "source_pdf: source.pdf" in body
    assert "extract_method: pdfplumber" in body
    assert "page_count: 2" in body
    assert "quality_report: _runs/ocr_quality_report.json" in body
    assert "<!-- tc_page: 1 method: pdfplumber -->" in body
    assert "## \u0110i\u1ec1u 1. Test" in body


def test_process_one_pdf_applies_safe_ocr_fixes_before_quality_report(monkeypatch, tmp_path):
    text = "\u0110i\u00eau 1. S\u1eeda \u0111\u1ed7i\nA) N\u1ed9p gi\u00e2y khai, bi\u00ean s\u1ed1 xe."
    extracted = _doc(text, method="tesseract")
    extracted.quality["page_count"] = 1

    monkeypatch.setattr(cli, "extract_document", lambda path, **kwargs: extracted)

    out_md = tmp_path / "out.md"
    entry = cli.ManifestEntry(
        relative_path="source.pdf",
        doc_id="DOC-1",
        official_symbol="1/TEST",
        title="Test",
        issuer="Issuer",
    )
    record = cli.process_one_pdf(
        pdf_path=Path("source.pdf"),
        entry=entry,
        out_md=out_md,
        dry_run=False,
    )

    body = out_md.read_text(encoding="utf-8")
    assert "\u0110i\u1ec1u 1. S\u1eeda \u0111\u1ed5i" in body
    assert "a) N\u1ed9p gi\u1ea5y khai, bi\u1ec3n s\u1ed1 xe." in body
    assert record["ocr_safe_fixes"]
    assert any(w.startswith("ocr_safe_fixes:") for w in record["warnings"])
    assert not any(issue["original"] in {"\u0110i\u00eau", "bi\u00ean s\u1ed1"} for issue in record["ocr_issues"])


def test_vietnamese_ocr_checker_reports_without_mutating_text():
    text = "\u0110\u1ec9\u1ec1u 1. Test\nI. Noi dung"
    issues = find_ocr_issues(text, source_file="source.pdf", doc_id="DOC-1", extract_method="tesseract")
    assert text.startswith("\u0110\u1ec9\u1ec1u")
    assert any(issue["original"] == "\u0110\u1ec9\u1ec1u" and issue["suggestion"] == "\u0110i\u1ec1u" for issue in issues)
    assert any(issue["type"] == "suspect_clause_marker" for issue in issues)


def test_ocr_benchmark_compares_chunk_artifacts(tmp_path):
    baseline_chunks = tmp_path / "baseline.jsonl"
    candidate_chunks = tmp_path / "candidate.jsonl"
    baseline_chunks.write_text(
        "\n".join(
            [
                '{"chunk_id":"DOC::1","doc_id":"DOC","content_hash":"sha256:a","extract_method":"pdfplumber"}',
                '{"chunk_id":"DOC::2","doc_id":"DOC","content_hash":"sha256:b","extract_method":"pdfplumber"}',
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    candidate_chunks.write_text(
        "\n".join(
            [
                '{"chunk_id":"DOC::1","doc_id":"DOC","content_hash":"sha256:a","extract_method":"mineru","page_start":1,"page_end":1}',
                '{"chunk_id":"DOC::3","doc_id":"DOC","content_hash":"sha256:c","extract_method":"mineru","page_start":2,"page_end":2}',
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    quality = tmp_path / "quality.json"
    quality.write_text('{"issues":[{"type":"bad","severity":"warning"}]}', encoding="utf-8")

    report = compare_artifacts(
        baseline_chunks=baseline_chunks,
        candidate_chunks=candidate_chunks,
        candidate_quality_report=quality,
    )

    assert report["delta"]["chunks"] == 0
    assert report["delta"]["chunk_ids_added"] == ["DOC::3"]
    assert report["delta"]["chunk_ids_removed"] == ["DOC::2"]
    assert report["candidate"]["page_coverage"]["coverage_ratio"] == 1.0
    assert report["candidate"]["quality"]["issues_total"] == 1
    assert "| DOC | 2 | 2 | 0 |" in render_markdown(report)
