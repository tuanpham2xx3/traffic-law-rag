import hashlib
import json
from pathlib import Path

import pytest

from tools.eval.current_law_coverage import (
    build_inventory, certificate_gate, initialize, merge_manifests, render_html, snapshot_sources,
    validate_url,
)


def test_only_known_split_aliases_merge_and_symbol_must_agree():
    rows = [dict(doc_id="LAW-TTATGTDB-2024-P1", official_symbol="36/2024/QH15"),
            dict(doc_id="LAW-TTATGTDB-2024-P2", official_symbol="36/2024/QH15"),
            dict(doc_id="08-VBHN-BTC-2023", official_symbol="08/VBHN-BTC-2023")]
    result = build_inventory(rows, "2026-10-13")
    assert len(result) == 2
    assert result[0]["document_role"] == "consolidation"
    assert result[1]["physical_doc_ids"] == [r["doc_id"] for r in rows[:2]]
    rows[1]["official_symbol"] = "35/2024/QH15"
    with pytest.raises(ValueError, match="symbol"):
        build_inventory(rows, "2026-10-13")


def test_missing_table_metadata_and_approved_form_split_inherit_identity_only():
    rows = [{"doc_id": "08-VBHN-BTC-2023", "official_symbol": "08/VBHN-BTC-2023"},
            {"doc_id": "08-VBHN-BTC-2023"},
            {"doc_id": "TT-13-2025-BCA-P1", "official_symbol": "13/2025/TT-BCA"},
            {"doc_id": "TT-13-2025-BCA-P2"}]
    result = build_inventory(rows, "2026-10-13")
    assert result[0]["missing_symbol_chunk_count"] == 1
    assert result[1]["unanchored_physical_doc_ids"] == ["TT-13-2025-BCA-P2"]
    assert result[1]["current_applicability"] == "unknown"
    assert result[1]["symbol_inheritance_scope"] == "identity_only_not_legal_validity"


def test_allmissing_identity_or_unapproved_split_cannot_inherit():
    with pytest.raises(ValueError, match="symbol"):
        build_inventory([{"doc_id": "TT-13-2025-BCA-P2"}], "2026-10-13")
    rows = [{"doc_id": "TT-47-2024-BGTVT-P1", "official_symbol": "47/2024/TT-BGTVT"},
            {"doc_id": "TT-47-2024-BGTVT-P2"}]
    with pytest.raises(ValueError, match="symbol"):
        build_inventory(rows, "2026-10-13")


@pytest.mark.parametrize("url", ["http://vbpl.vn/", "https://vbpl.vn.evil.com/", "https://user:pw@vbpl.vn/", "https://127.0.0.1/", "data:text/plain,x", "https://vbpl.vn:8080/", "https://vbpl.vn/a?api_key=secret"])
def test_unsafe_urls_rejected(url):
    with pytest.raises(ValueError):
        validate_url(url)


def test_primary_source_url_accepted():
    assert validate_url("https://vbpl.vn/TW/Pages/vbpq-toanvan.aspx?ItemID=123")


def test_missing_history_boolean_or_model_cannot_approve():
    row = {"coverage_complete": True, "review_status": "pass", "model": "approved"}
    assert certificate_gate(row, []) == "STOP_NOT_MET_SOURCE_COVERAGE"


def test_snapshot_does_not_follow_unofficial_redirect(tmp_path):
    calls = []
    class Response:
        status = 302
        headers = {"Location": "https://example.com/evil"}
        def close(self): pass
    def fetch(url, timeout):
        calls.append(url)
        return Response()
    manifest = snapshot_sources([{"source_id": "one", "canonical_legal_id": "A", "url": "https://vbpl.vn/a", "role": "history"}], tmp_path / "snapshots", fetch=fetch)
    assert calls == ["https://vbpl.vn/a"]
    assert manifest["sources"][0]["error"]
    assert manifest["sources"][0]["sha256"] is None


def test_snapshot_records_rawbytes_hash_and_size_limit(tmp_path):
    class Response:
        status = 200
        headers = {"Content-Type": "text/html"}
        def read(self, n): return b"<p>official</p>"[:n]
        def close(self): pass
    entries = [{"source_id": "one", "canonical_legal_id": "A", "url": "https://vbpl.vn/a", "role": "history"}]
    result = snapshot_sources(entries, tmp_path / "ok", fetch=lambda *args: Response())
    row = result["sources"][0]
    assert row["sha256"] == hashlib.sha256(b"<p>official</p>").hexdigest()
    assert (tmp_path / "ok" / row["archive_path"]).read_bytes() == b"<p>official</p>"
    result = snapshot_sources(entries, tmp_path / "big", fetch=lambda *args: Response(), max_bytes=4)
    assert "size" in result["sources"][0]["error"]


def test_invalid_manifest_url_is_not_archived_with_credentials(tmp_path):
    result = snapshot_sources([{"source_id": "one", "canonical_legal_id": "A", "url": "https://evil.com/?token=TOPSECRET", "role": "history"}], tmp_path / "invalid")
    assert "TOPSECRET" not in json.dumps(result)
    assert "TOPSECRET" not in (tmp_path / "invalid" / "source-snapshots-manifest.json").read_text(encoding="utf-8")


def test_snapshot_output_is_immutable(tmp_path):
    output = tmp_path / "existing"
    output.mkdir()
    with pytest.raises(FileExistsError):
        snapshot_sources([], output)


def test_external_candidate_source_rendered_under_target_without_approval():
    row = {"canonical_legal_id": "TT79", "physical_doc_ids": ["TT79"], "official_symbol": "79"}
    source = {"canonical_legal_id": "TT51", "candidate_target_ids": ["TT79"], "url": "https://vbpl.vn/a", "role": "original"}
    html = render_html([row], {"sources": [source]})
    assert "source TT51" in html
    assert "target mapping UNREVIEWED" in html
    assert "STOP_NOT_MET_SOURCE_COVERAGE" in html


def test_same_spa_placeholder_is_transport_success_not_document_evidence(tmp_path):
    payload = '<html><title>Trang chủ | CSDL quốc gia về pháp luật</title>Đang tải dữ liệu</html>'.encode("utf-8")
    class Response:
        status = 200
        headers = {"Content-Type": "text/html"}
        def read(self, n): return payload[:n]
        def close(self): pass
    entries = [{"source_id": f"s{i}", "canonical_legal_id": f"A{i}", "url": f"https://vbpl.vn/{i}", "role": "history"} for i in range(2)]
    result = snapshot_sources(entries, tmp_path / "spa", fetch=lambda *args: Response())
    for row in result["sources"]:
        assert row["status"] == 200 and row["error"] is None
        assert row["source_content_status"] == "SOURCE_CONTENT_UNVERIFIED"
        assert "SPA_OR_LOADING_PLACEHOLDER" in row["content_issues"]
        assert row["identical_payload_source_ids"] == ["s0", "s1"]


def test_pdf_url_returning_html_is_not_reported_as_pdf(tmp_path):
    class Response:
        status = 200
        headers = {"Content-Type": "text/html"}
        def read(self, n): return b"<html>Unavailable</html>"
        def close(self): pass
    entries = [{"source_id": "pdf", "canonical_legal_id": "A", "url": "https://vbpl.vn/original.pdf", "role": "original"}]
    row = snapshot_sources(entries, tmp_path / "wrong-media", fetch=lambda *args: Response())["sources"][0]
    assert row["source_content_status"] == "SOURCE_CONTENT_UNVERIFIED"
    assert "PDF_URL_RETURNED_HTML" in row["content_issues"]


def test_merge_rejects_tampered_raw_snapshot(tmp_path):
    directory = tmp_path / "source"
    directory.mkdir()
    (directory / "raw.bin").write_bytes(b"tampered")
    manifest = directory / "manifest.json"
    manifest.write_text(json.dumps({"schema": "official-source-snapshots-v1", "sources": [{"source_id": "x", "sha256": "0" * 64, "archive_path": "raw.bin"}]}), encoding="utf-8")
    with pytest.raises(ValueError, match="hash"):
        merge_manifests([manifest], tmp_path / "merged.json")
    assert not (tmp_path / "merged.json").exists()


def test_render_escapes_and_does_not_accept_javascript_url():
    html = render_html([{"canonical_legal_id": "<script>alert(1)</script>", "physical_doc_ids": ["A"], "official_symbol": "x"}], {"sources": [{"canonical_legal_id": "<script>alert(1)</script>", "url": "javascript:alert(1)", "role": "history"}]})
    assert "<script>" not in html
    assert "javascript:" not in html
    assert "&lt;script&gt;" in html
    assert "STOP_NOT_MET_SOURCE_COVERAGE" in html


def test_init_hash_mismatch_leaves_no_output(tmp_path):
    corpus = tmp_path / "corpus"
    corpus.write_text('{}\n', encoding="utf-8")
    with pytest.raises(ValueError, match="corpus hash"):
        initialize(corpus, corpus, corpus, {"artifacts": []}, tmp_path / "output", "2026-10-13")
    assert not (tmp_path / "output").exists()
