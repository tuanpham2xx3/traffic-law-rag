from pathlib import Path
from types import SimpleNamespace

import pytest

from traffic_rag.runtime.temporal_release_composition import compose_temporal_release
from traffic_rag.runtime.temporal_runtime_adapter import TemporalRuntimeAdapter


CORPUS = Path("reports/production-candidate-20261010/P4/source-corpus.jsonl")


def test_release_temporal_composition_default_off_returns_base_unchanged(monkeypatch):
    monkeypatch.delenv("TRAFFIC_RAG_TEMPORAL_SOURCE_RELATIVE_ENABLED", raising=False)
    base = object()
    assert compose_temporal_release(base) is base


def test_release_temporal_composition_optin_loads_reviewed_pinned_registries(monkeypatch):
    monkeypatch.setenv("TRAFFIC_RAG_TEMPORAL_SOURCE_RELATIVE_ENABLED", "true")
    base = SimpleNamespace(config=SimpleNamespace(chunks_path=CORPUS))
    adapter = compose_temporal_release(base)
    assert isinstance(adapter, TemporalRuntimeAdapter)
    assert adapter._base is base
    assert adapter._dates.records
    assert adapter._relations.records
    assert len(adapter._corpus) == 5612


def test_release_temporal_composition_rejects_changed_corpus(monkeypatch, tmp_path):
    monkeypatch.setenv("TRAFFIC_RAG_TEMPORAL_SOURCE_RELATIVE_ENABLED", "true")
    path = tmp_path / "changed.jsonl"
    path.write_text('{}\n', encoding="utf-8")
    base = SimpleNamespace(config=SimpleNamespace(chunks_path=path))
    with pytest.raises(ValueError, match="temporal_corpus_hash_mismatch"):
        compose_temporal_release(base)


def test_release_temporal_composition_rejects_changed_review_hash(monkeypatch):
    import traffic_rag.runtime.temporal_release_composition as composition
    monkeypatch.setenv("TRAFFIC_RAG_TEMPORAL_SOURCE_RELATIVE_ENABLED", "true")
    monkeypatch.setattr(composition, "DATE_REPORT_SHA256", "0" * 64)
    base = SimpleNamespace(config=SimpleNamespace(chunks_path=CORPUS))
    with pytest.raises(ValueError, match="report_file_hash_mismatch"):
        compose_temporal_release(base)
