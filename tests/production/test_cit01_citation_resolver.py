import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from traffic_rag.api import create_fastapi_app
from traffic_rag.auth.security import TurnstileVerifier
from traffic_rag.config import API_HOST, ProductionConfig
from traffic_rag.corpus_release import build_manifest, write_manifest
from traffic_rag.runtime import create_runtime
from traffic_rag.runtime.citations import CitationResolver, MalformedCitationId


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
        "content_hash": "sha256:testhash",
        "source_md": "data/laws/preprocessed/private/LAW-TEST.md",
    }
    (path / "corpus_v1_chunks.jsonl").write_text(json.dumps(chunk, ensure_ascii=False) + "\n", encoding="utf-8")
    (path / "corpus_v1_bm25.json").write_text("{}", encoding="utf-8")
    (path / "corpus_v1_lookup.json").write_text("{}", encoding="utf-8")
    write_manifest(path, build_manifest(path, corpus_version="corpus-test-20260701"))
    return path


def test_citation_resolver_returns_safe_public_detail(tmp_path):
    resolver = CitationResolver(_write_release(tmp_path / "corpus"))

    detail = resolver.resolve("LAW-TEST-2026::dieu_6::0001")

    assert detail is not None
    payload = detail.as_dict()
    assert payload["title"] == "Luật kiểm thử"
    assert payload["official_symbol"] == "01/2026/QH-TEST"
    assert payload["provision"] == "Chương I Điều 6 khoản 5 điểm d"
    assert payload["text"] == "Điểm d khoản 5 Điều 6 quy định nội dung kiểm thử."
    assert payload["corpus_version"] == "corpus-test-20260701"
    serialized = json.dumps(payload, ensure_ascii=False)
    assert "source_md" not in serialized
    assert "data/laws" not in serialized
    assert "preprocessed" not in serialized


def test_citation_resolver_rejects_path_like_ids(tmp_path):
    resolver = CitationResolver(_write_release(tmp_path / "corpus"))

    with pytest.raises(MalformedCitationId):
        resolver.resolve("../secret")


def test_citation_api_resolves_batch_without_requiring_answer_text(tmp_path):
    corpus = _write_release(tmp_path / "corpus")
    config = ProductionConfig(corpus_dir=corpus, sqlite_path=tmp_path / "runtime.sqlite3", dry_run_auth=True)
    runtime = create_runtime(config)
    app = create_fastapi_app(
        config,
        runtime=runtime,
        session_secret="test-session-secret-must-be-at-least-32-chars",
        turnstile=TurnstileVerifier(test_mode=True),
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
