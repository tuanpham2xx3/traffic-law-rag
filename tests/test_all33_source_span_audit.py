from tools.data.all33_answer_units import extract_source, sha_bytes
from tools.data.all33_source_span_audit import audit_spans


def fixture_units(tmp_path):
    text = "<!-- tc_page: 1 -->\nĐiều 1. Quy định chung\n1. Người lái xe phải chấp hành quy định này.\n"
    raw = text.encode()
    (tmp_path / "law.md").write_bytes(raw)
    source = {"source_id": "LAW", "instrument_id": "LAW", "markdown_path": "law.md",
              "markdown_sha256": sha_bytes(raw), "pdf_bindings": [{"page_count": 1}]}
    return extract_source(source, text)


def test_detects_changed_source_bytes(tmp_path):
    units = fixture_units(tmp_path)
    (tmp_path / "law.md").write_bytes(b"changed")
    report = audit_spans(units, tmp_path)
    assert report["passed"] is False
    assert "source_hash_mismatch" in report["error_types"]


def test_detects_missing_substantive_span(tmp_path):
    units = fixture_units(tmp_path)
    report = audit_spans(units[:-1], tmp_path)
    assert report["passed"] is False
    assert "unaccounted_source_content_after_last_span" in report["error_types"]


def test_exact_source_and_page_bounds_pass(tmp_path):
    units = fixture_units(tmp_path)
    assert audit_spans(units, tmp_path)["passed"] is True
    next(row for row in units if row["disposition"] == "eligible")["physical_pages"] = [2]
    assert audit_spans(units, tmp_path)["passed"] is False
