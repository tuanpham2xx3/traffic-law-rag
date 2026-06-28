import json
from pathlib import Path

from traffic_rag.runtime.gemini import GeminiRuntime, MockGeminiProvider, config_from_env
from traffic_rag.config import ProductionConfig
from traffic_rag.runtime import create_runtime


class FakeRetriever:
    def __init__(self) -> None:
        self.calls = 0

    def retrieve(self, query: str, *, request_id: str | None = None) -> dict:
        self.calls += 1
        return {
            "retrieved_chunk_ids": ["chunk-1", "chunk-2"],
            "retriever_variant": "bm25_safe_router",
            "latency_ms": 1.0,
        }


def _write_manifest(corpus_dir: Path) -> None:
    corpus_dir.mkdir(parents=True)
    (corpus_dir / "corpus_v1_chunks.jsonl").write_text('{"chunk_id":"chunk-1","text":"x"}\n', encoding="utf-8")
    (corpus_dir / "corpus_v1_bm25.json").write_text("{}", encoding="utf-8")
    (corpus_dir / "corpus_v1_lookup.json").write_text("{}", encoding="utf-8")
    (corpus_dir / "corpus-manifest.json").write_text(
        json.dumps(
            {
                "schema_version": "corpus-v1",
                "required_files": ["corpus_v1_chunks.jsonl", "corpus_v1_bm25.json", "corpus_v1_lookup.json"],
            }
        ),
        encoding="utf-8",
    )


def test_runtime_uses_single_injected_retriever_and_rejects_unverified_citations(tmp_path: Path) -> None:
    corpus_dir = tmp_path / "corpus" / "current"
    _write_manifest(corpus_dir)
    retriever = FakeRetriever()
    gemini = GeminiRuntime(
        config=config_from_env({"GEMINI_PROVIDER": "mock", "GEMINI_API_KEYS": "mock"}),
        provider=MockGeminiProvider([{"answer": "bad", "citations": ["chunk-outside-context"]}]),
    )
    runtime = create_runtime(
        ProductionConfig(corpus_dir=corpus_dir, sqlite_path=tmp_path / "runtime.sqlite3"),
        retriever=retriever,
        gemini=gemini,
    )

    result = runtime.answer("mức phạt vượt đèn đỏ?")

    assert runtime.health()["retrieval_build_count"] == 1
    assert retriever.calls == 1
    assert result.refused is True
    assert result.source_verdict == "citation_rejected"


def test_runtime_returns_verified_answer_only_after_citation_check(tmp_path: Path) -> None:
    corpus_dir = tmp_path / "corpus" / "current"
    _write_manifest(corpus_dir)
    gemini = GeminiRuntime(
        config=config_from_env({"GEMINI_PROVIDER": "mock", "GEMINI_API_KEYS": "mock"}),
        provider=MockGeminiProvider([{"answer": "Câu trả lời đã kiểm chứng.", "citations": ["chunk-1"]}]),
    )
    runtime = create_runtime(
        ProductionConfig(corpus_dir=corpus_dir, sqlite_path=tmp_path / "runtime.sqlite3"),
        retriever=FakeRetriever(),
        gemini=gemini,
    )

    result = runtime.answer("mức phạt vượt đèn đỏ?")

    assert result.refused is False
    assert result.source_verdict == "verified"
    assert result.citations[0].chunk_id == "chunk-1"
