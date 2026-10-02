from pathlib import Path

from traffic_rag.runtime.retriever import RuntimeRetriever, RuntimeRetrieverConfig


def test_truncated_legacy_corpus_redirects_to_current_release(tmp_path, monkeypatch):
    legacy = tmp_path / "data" / "laws" / "chunks"
    current = tmp_path / "data" / "laws" / "runtime" / "corpus" / "current"
    legacy.mkdir(parents=True)
    current.mkdir(parents=True)
    legacy_file = legacy / "corpus_v1_chunks.jsonl"
    current_file = current / "corpus_v1_chunks.jsonl"
    legacy_file.write_text('{"placeholder":true}\n', encoding="utf-8")
    current_file.write_text('{"chunk_id":"current-1","doc_id":"DOC-1","text":"current"}\n', encoding="utf-8")

    config = RuntimeRetrieverConfig(chunks_path=legacy_file)
    retriever = RuntimeRetriever(config)

    assert retriever.config.chunks_path == current_file
    assert retriever.chunks_by_id["current-1"]["chunk_id"] == "current-1"


def test_custom_small_fixture_is_not_redirected(tmp_path):
    fixture = tmp_path / "fixture.jsonl"
    fixture.write_text('{"chunk_id":"fixture-1"}\n', encoding="utf-8")

    retriever = RuntimeRetriever(RuntimeRetrieverConfig(chunks_path=fixture))

    assert retriever.config.chunks_path == fixture
