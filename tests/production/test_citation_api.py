import json

from fastapi.testclient import TestClient

from traffic_rag.api import create_fastapi_app
from traffic_rag.config import API_HOST, ProductionConfig
from traffic_rag.corpus_release import build_manifest, write_manifest


class _ReadyRuntime:
    ready = True

    def warm(self):
        return None

    def health(self):
        return {"ready": True}

    def answer(self, payload):
        return {"ok": True, "answer": "ok", "citations": []}


def _write_corpus(tmp_path, *, corrupt_manifest: bool = False, first_text: str | None = None):
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    chunks = [
        {
            "chunk_id": "LAW-TTATGTDB-2024::dieu_6::khoan_5::diem_d::0001",
            "doc_id": "LAW-TTATGTDB-2024",
            "title": "Luật Trật tự, an toàn giao thông đường bộ",
            "official_symbol": "36/2024/QH15",
            "article_path": {"article": "Điều 6", "clause": "5", "point": "d"},
            "heading_chain": ["Chương I", "Điều 6. Chính sách của Nhà nước"],
            "text": "d) Nguyên văn điểm d dùng để kiểm tra nguồn công khai.",
            "effective_date": "2025-01-01",
            "effective_date_verified": True,
            "content_hash": "sha256:test-content",
            "source_md": "data/laws/preprocessed/_pilot/local.md",
        },
        {
            "chunk_id": "LAW-TTATGTDB-2024::dieu_7::0002",
            "doc_id": "LAW-TTATGTDB-2024",
            "title": "Luật Trật tự, an toàn giao thông đường bộ",
            "official_symbol": "36/2024/QH15",
            "article_path": {"article": "Điều 7"},
            "heading_chain": ["Chương I", "Điều 7"],
            "text": "Điều 7 fixture.",
            "content_hash": "sha256:test-content-2",
        },
    ]
    if first_text is not None:
        chunks[0]["text"] = first_text
    (corpus / "corpus_v1_chunks.jsonl").write_text(
        "\n".join(json.dumps(row, ensure_ascii=False) for row in chunks) + "\n",
        encoding="utf-8",
    )
    (corpus / "corpus_v1_bm25.json").write_text("{}", encoding="utf-8")
    (corpus / "corpus_v1_lookup.json").write_text("{}", encoding="utf-8")
    (corpus / "corpus_v1_stats.json").write_text("{}", encoding="utf-8")
    manifest = build_manifest(corpus, corpus_version="corpus-v1-test")
    if corrupt_manifest:
        manifest["files"][0]["sha256"] = "bad"
    write_manifest(corpus, manifest)
    return corpus


def _client(corpus, tmp_path, *, source_pdf_dir=None):
    config = ProductionConfig(
        corpus_dir=corpus,
        source_pdf_dir=source_pdf_dir or tmp_path / "missing-pdfs",
        sqlite_path=tmp_path / "runtime.sqlite3",
        dry_run_auth=True,
    )
    app = create_fastapi_app(
        config,
        runtime=_ReadyRuntime(),
        session_secret="test-session-secret-must-be-at-least-32-chars",
    )
    return TestClient(app, base_url=f"https://{API_HOST}")


def test_single_citation_resolves_without_local_path_leakage(tmp_path):
    citation_id = "LAW-TTATGTDB-2024::dieu_6::khoan_5::diem_d::0001"
    with _client(_write_corpus(tmp_path), tmp_path) as client:
        response = client.get(f"/v1/citations/{citation_id}", headers={"host": API_HOST})

    assert response.status_code == 200
    payload = response.json()
    assert payload["id"] == citation_id
    assert payload["official_symbol"] == "36/2024/QH15"
    assert payload["provision"] == "Điều 6 khoản 5 điểm d"
    assert payload["effective_date_verified"] is True
    assert "Nguyên văn điểm d" in payload["text"]
    serialized = json.dumps(payload, ensure_ascii=False)
    assert "source_md" not in serialized
    assert "data/laws" not in serialized
    assert "local.md" not in serialized


def test_batch_citation_resolution_preserves_order_and_lists_missing(tmp_path):
    ids = [
        "LAW-TTATGTDB-2024::dieu_7::0002",
        "LAW-TTATGTDB-2024::missing::9999",
        "LAW-TTATGTDB-2024::dieu_6::khoan_5::diem_d::0001",
    ]
    with _client(_write_corpus(tmp_path), tmp_path) as client:
        response = client.post(
            "/v1/citations/resolve",
            headers={"host": API_HOST},
            json={"citation_ids": ids},
        )

    assert response.status_code == 200
    payload = response.json()
    assert [item["id"] for item in payload["citations"]] == [ids[0], ids[2]]
    assert payload["missing"] == [ids[1]]


def test_source_pdf_endpoint_serves_known_document_inline(tmp_path):
    corpus = _write_corpus(tmp_path)
    pdfs = tmp_path / "pdfs"
    pdfs.mkdir()
    content = b"%PDF-1.4\nfixture"
    (pdfs / "LAW-TTATGTDB-2024.pdf").write_bytes(content)
    with _client(corpus, tmp_path, source_pdf_dir=pdfs) as client:
        response = client.get(
            "/v1/documents/LAW-TTATGTDB-2024/pdf",
            headers={"host": API_HOST},
        )

    assert response.status_code == 200
    assert response.content == content
    assert response.headers["content-type"] == "application/pdf"
    assert response.headers["content-disposition"].startswith("inline;")


def test_source_pdf_endpoint_does_not_serve_unknown_or_traversal_paths(tmp_path):
    corpus = _write_corpus(tmp_path)
    pdfs = tmp_path / "pdfs"
    pdfs.mkdir()
    with _client(corpus, tmp_path, source_pdf_dir=pdfs) as client:
        unknown = client.get("/v1/documents/UNKNOWN/pdf", headers={"host": API_HOST})
        traversal = client.get("/v1/documents/%2E%2E%5Csecret/pdf", headers={"host": API_HOST})

    assert unknown.status_code == 404
    assert traversal.status_code in {400, 404}


def test_citation_api_rejects_malformed_ids(tmp_path):
    with _client(_write_corpus(tmp_path), tmp_path) as client:
        response = client.post(
            "/v1/citations/resolve",
            headers={"host": API_HOST},
            json={"citation_ids": ["../secret"]},
        )

    assert response.status_code == 400


def test_citation_api_fails_closed_when_manifest_checksum_is_invalid(tmp_path):
    citation_id = "LAW-TTATGTDB-2024::dieu_6::khoan_5::diem_d::0001"
    with _client(_write_corpus(tmp_path, corrupt_manifest=True), tmp_path) as client:
        response = client.get(f"/v1/citations/{citation_id}", headers={"host": API_HOST})

    assert response.status_code == 503


def test_citation_api_allows_multiline_legal_text(tmp_path):
    citation_id = "LAW-TTATGTDB-2024::dieu_6::khoan_5::diem_d::0001"
    corpus = _write_corpus(tmp_path, first_text="Dong mot.\nDong hai.")
    with _client(corpus, tmp_path) as client:
        response = client.get(f"/v1/citations/{citation_id}", headers={"host": API_HOST})

    assert response.status_code == 200
    assert response.json()["text"] == "Dong mot.\nDong hai."


def test_citation_api_still_rejects_real_local_path_leakage(tmp_path):
    citation_id = "LAW-TTATGTDB-2024::dieu_6::khoan_5::diem_d::0001"
    corpus = _write_corpus(tmp_path, first_text=r"Leaked C:\secret\keys.env")
    with _client(corpus, tmp_path) as client:
        response = client.get(f"/v1/citations/{citation_id}", headers={"host": API_HOST})

    assert response.status_code == 503
