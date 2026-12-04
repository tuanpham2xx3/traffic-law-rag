import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from traffic_rag.api import create_fastapi_app
from traffic_rag.config import API_HOST, ProductionConfig
from traffic_rag.corpus_release import build_manifest, write_manifest
from traffic_rag.runtime import create_runtime
from traffic_rag.runtime.citations import CitationResolver, MalformedCitationId, validate_citation_id


def _write_release(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    chunk = {
        "chunk_id": "LAW-TEST-2026::dieu_6::0001",
        "doc_id": "LAW-TEST-2026",
        "title": "Luật kiểm thử",
        "official_symbol": "01/2026/QH-TEST",
        "article_path": {
            "chapter": "Chương I",
            "article": "Điều 6",
            "clause": "5",
            "point": "d",
        },
        "heading_chain": ["Chương I", "Điều 6. Quy định kiểm thử"],
        "text": "Điểm d khoản 5 Điều 6 quy định nội dung kiểm thử.",
        "effective_date": "2026-01-01",
        "effective_date_verified": True,
        "content_hash": "sha256:testhash",
        "page_start": 12,
        "page_end": 13,
        "source_md": "data/laws/preprocessed/private/LAW-TEST.md",
    }
    (path / "corpus_v1_chunks.jsonl").write_text(json.dumps(chunk, ensure_ascii=False) + "\n", encoding="utf-8")
    (path / "corpus_v1_bm25.json").write_text("{}", encoding="utf-8")
    (path / "corpus_v1_lookup.json").write_text("{}", encoding="utf-8")
    write_manifest(path, build_manifest(path, corpus_version="corpus-test-20260701"))
    return path


def test_citation_resolver_returns_safe_public_detail(tmp_path, monkeypatch):
    monkeypatch.setenv("TRAFFIC_RAG_PDF_BASE_URL", "https://pdf.example.test/laws/pdfs")
    resolver = CitationResolver(_write_release(tmp_path / "corpus"))

    detail = resolver.resolve("LAW-TEST-2026::dieu_6::0001")

    assert detail is not None
    payload = detail.as_dict()
    assert payload["title"] == "Luật kiểm thử"
    assert payload["official_symbol"] == "01/2026/QH-TEST"
    assert payload["provision"] == "Điều 6 khoản 5 điểm d"
    assert payload["effective_date_verified"] is True
    assert payload["page_start"] == 12
    assert payload["page_end"] == 13
    assert payload["pdf_url"] is None
    assert payload["pdf_page_url"] is None
    assert payload["text"] == "Điểm d khoản 5 Điều 6 quy định nội dung kiểm thử."
    assert payload["corpus_version"] == "corpus-test-20260701"
    serialized = json.dumps(payload, ensure_ascii=False)
    assert "source_md" not in serialized
    assert "data/laws" not in serialized
    assert "preprocessed" not in serialized


def test_citation_resolver_replaces_generic_english_corpus_title_with_doc_id(tmp_path):
    corpus = _write_release(tmp_path / "corpus")
    chunks_path = corpus / "corpus_v1_chunks.jsonl"
    row = json.loads(chunks_path.read_text(encoding="utf-8"))
    row["chunk_id"] = "ND-168-2024::dieu_7::khoan_7::diem_c::0164"
    row["doc_id"] = "ND-168-2024"
    row["title"] = "Decree 168 administrative sanctions TTATGTDB points GPLX"
    row["official_symbol"] = "168/2024/Nd-CP"
    chunks_path.write_text(json.dumps(row, ensure_ascii=False) + "\n", encoding="utf-8")
    write_manifest(corpus, build_manifest(corpus, corpus_version="corpus-test-20260701"))

    detail = CitationResolver(corpus).resolve("ND-168-2024::dieu_7::khoan_7::diem_c::0164")

    assert detail is not None
    assert detail.as_dict()["title"] == "ND-168-2024"


@pytest.mark.parametrize(
    ("doc_id", "expected_file"),
    [
        ("LAW-TTATGTDB-2024-P1", "LAW-TTATGTDB-2024__phan1.pdf"),
        ("LAW-TTATGTDB-2024-P2", "LAW-TTATGTDB-2024__phan2.pdf"),
    ],
)
def test_citation_resolver_maps_split_law_documents_to_their_source_pdf(
    tmp_path, monkeypatch, doc_id, expected_file
):
    monkeypatch.setenv("TRAFFIC_RAG_PDF_BASE_URL", "https://pdf.example.test/laws/pdfs")
    corpus = _write_release(tmp_path / "corpus")
    chunks_path = corpus / "corpus_v1_chunks.jsonl"
    row = json.loads(chunks_path.read_text(encoding="utf-8"))
    row["chunk_id"] = f"{doc_id}::dieu_27::khoan_1::0018"
    row["doc_id"] = doc_id
    row["source_md"] = f"data/laws/preprocessed/{doc_id}.clean.md"
    chunks_path.write_text(json.dumps(row, ensure_ascii=False) + "\n", encoding="utf-8")
    write_manifest(corpus, build_manifest(corpus, corpus_version="corpus-test-20260701"))

    detail = CitationResolver(corpus).resolve(row["chunk_id"])

    assert detail is not None
    assert detail.pdf_url == (
        "https://pdf.example.test/laws/pdfs/LAW-TTATGTDB-2024_bundle/"
        f"{expected_file}"
    )
    assert detail.pdf_page_url == f"{detail.pdf_url}#page=12"


def test_citation_resolver_rejects_path_like_ids(tmp_path):
    resolver = CitationResolver(_write_release(tmp_path / "corpus"))

    with pytest.raises(MalformedCitationId):
        resolver.resolve("../secret")


@pytest.mark.parametrize('doc_id,key', [
    ('TT-13-2025-BCA-P1', 'amendments/TT-13-2025-BCA__phan1.pdf'),
    ('TT-13-2025-BCA-P2', 'amendments/TT-13-2025-BCA__phan2.pdf'),
    ('08-VBHN-BTC-2023', 'fees/08-VBHN-BTC-2023.pdf'),
    ('TT-11-2024-BGTVT', 'fees/TT-11-2024-BGTVT.pdf'),
    ('TT-238-2016-TT-BTC', 'fees/TT-238-2016-TT-BTC.pdf'),
    ('TT-40-2025-BXD', 'fees/TT-40-2025-BXD.pdf'),
    ('TT-55-2022-TT-BTC', 'fees/TT-55-2022-TT-BTC.pdf'),
])
def test_citation_resolver_maps_split_tt13_and_fee_source_documents(tmp_path, monkeypatch, doc_id, key):
    monkeypatch.setenv('TRAFFIC_RAG_PDF_BASE_URL', 'https://pdf.example.test/laws/pdfs/')
    corpus = _write_release(tmp_path / 'corpus')
    chunks_path = corpus / 'corpus_v1_chunks.jsonl'
    row = json.loads(chunks_path.read_text(encoding='utf-8'))
    row['chunk_id'] = f'{doc_id}::dieu_1::0001'
    row['doc_id'] = doc_id
    chunks_path.write_text(json.dumps(row, ensure_ascii=False) + '\n', encoding='utf-8')
    write_manifest(corpus, build_manifest(corpus, corpus_version='corpus-test-20260701'))
    detail = CitationResolver(corpus).resolve(row['chunk_id'])
    assert detail is not None
    assert detail.pdf_url == f'https://pdf.example.test/laws/pdfs/{key}'
    assert detail.pdf_page_url == f'{detail.pdf_url}#page=12'


@pytest.mark.parametrize('doc_id', ['TT-13-2025-BCA-P1', 'TT-13-2025-BCA-P2'])
def test_citation_resolver_table_alias_uses_its_actual_split_source(tmp_path, monkeypatch, doc_id):
    monkeypatch.setenv('TRAFFIC_RAG_PDF_BASE_URL', 'https://pdf.example.test/laws/pdfs')
    corpus = _write_release(tmp_path / 'corpus')
    chunks_path = corpus / 'corpus_v1_chunks.jsonl'
    row = json.loads(chunks_path.read_text(encoding='utf-8'))
    row['chunk_id'] = f'table::{doc_id}::p2::t1::schema'
    row['doc_id'] = doc_id
    chunks_path.write_text(json.dumps(row, ensure_ascii=False) + '\n', encoding='utf-8')
    write_manifest(corpus, build_manifest(corpus, corpus_version='corpus-test-20260701'))
    detail = CitationResolver(corpus).resolve(row['chunk_id'])
    assert detail is not None
    suffix = 'phan1' if doc_id.endswith('P1') else 'phan2'
    assert detail.pdf_url == f'https://pdf.example.test/laws/pdfs/amendments/TT-13-2025-BCA__{suffix}.pdf'


@pytest.mark.parametrize('url', ['https://trusted.example.test/source.pdf', 'http://trusted.example.test/source.pdf'])
def test_pdf_mapping_preserves_existing_explicit_source_precedence(monkeypatch, url):
    from traffic_rag.runtime.citations import _pdf_url_for_chunk
    monkeypatch.setenv('TRAFFIC_RAG_PDF_BASE_URL', 'https://pdf.example.test/laws/pdfs')
    assert _pdf_url_for_chunk({'doc_id': 'TT-40-2025-BXD', 'pdf_url': url}) == url


@pytest.mark.parametrize('doc_id,key', [
    ('ND-168-2024', 'LAW-TTATGTDB-2024_bundle/ND-168-2024.pdf'),
    ('TT-13-2025-BCA', 'amendments/TT-13-2025-BCA__phan1.pdf'),
    ('TT-51-2025-BCA', 'amendments/TT-51-2025-BCA.pdf'),
    ('ND-165-2024', 'ND-165-2024/ND-165-2024.pdf'),
])
def test_existing_pdf_mappings_remain_unchanged(monkeypatch, doc_id, key):
    from traffic_rag.runtime.citations import _pdf_url_for_chunk
    monkeypatch.setenv('TRAFFIC_RAG_PDF_BASE_URL', 'https://pdf.example.test/laws/pdfs')
    assert _pdf_url_for_chunk({'doc_id': doc_id}) == f'https://pdf.example.test/laws/pdfs/{key}'


def test_pdf_mapping_does_not_guess_unknown_document_or_missing_base(monkeypatch):
    from traffic_rag.runtime.citations import _pdf_url_for_chunk
    monkeypatch.setenv('TRAFFIC_RAG_PDF_BASE_URL', 'https://pdf.example.test/laws/pdfs')
    assert _pdf_url_for_chunk({'doc_id': 'UNKNOWN-DOC'}) is None
    monkeypatch.delenv('TRAFFIC_RAG_PDF_BASE_URL')
    assert _pdf_url_for_chunk({'doc_id': 'TT-40-2025-BXD'}) is None


def test_citation_id_accepts_generated_appendix_table_row_ids():
    citation_id = "table::TT-13-2025-BCA-P2::p2::t1::(1)"

    assert validate_citation_id(citation_id) == citation_id


def test_citation_resolver_does_not_infer_date_verification(tmp_path):
    corpus = _write_release(tmp_path / "corpus")
    chunks_path = corpus / "corpus_v1_chunks.jsonl"
    row = json.loads(chunks_path.read_text(encoding="utf-8"))
    row.pop("effective_date_verified")
    chunks_path.write_text(json.dumps(row, ensure_ascii=False) + "\n", encoding="utf-8")
    write_manifest(corpus, build_manifest(corpus, corpus_version="corpus-test-20260701"))

    detail = CitationResolver(corpus).resolve("LAW-TEST-2026::dieu_6::0001")

    assert detail is not None
    assert detail.as_dict()["effective_date_verified"] is False
    assert detail.as_dict()["verifier_status"] == "passed"


def test_compact_provision_uses_appendix_table_before_heading_fallback():
    from traffic_rag.runtime.citations import _provision_label

    assert _provision_label({"appendix": "Phụ lục I", "table": "Bảng 2"}, [], fallback="id") == "Phụ lục I Bảng 2"
    assert _provision_label({}, ["Chương I", "Điều khoản cuối"], fallback="id") == "Điều khoản cuối"


def test_citation_api_resolves_batch_without_requiring_answer_text(tmp_path):
    corpus = _write_release(tmp_path / "corpus")
    config = ProductionConfig(corpus_dir=corpus, sqlite_path=tmp_path / "runtime.sqlite3", dry_run_auth=True)
    runtime = create_runtime(config)
    app = create_fastapi_app(
        config,
        runtime=runtime,
        session_secret="test-session-secret-must-be-at-least-32-chars",
    )

    with TestClient(app, base_url=f"https://{API_HOST}") as client:
        response = client.post(
            "/v1/citations/resolve",
            json={"citation_ids": ["LAW-TEST-2026::dieu_6::0001", "LAW-TEST-2026::missing"]},
        )

    assert response.status_code == 200
    payload = response.json()
    assert payload["citations"][0]["id"] == "LAW-TEST-2026::dieu_6::0001"
    assert payload["citations"][0]["text"] == "Điểm d khoản 5 Điều 6 quy định nội dung kiểm thử."
    assert payload["missing"] == ["LAW-TEST-2026::missing"]
    assert "answer" not in payload
