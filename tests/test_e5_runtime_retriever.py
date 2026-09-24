import json

import numpy as np

from traffic_rag.config import ProductionConfig
from traffic_rag.runtime import ProductionRuntime
from traffic_rag.runtime.e5_retriever import RuntimeE5Retriever


class FakeModel:
    def encode(self, *_args, **_kwargs):
        return np.asarray([[1.0, 0.0]], dtype=np.float32)


def test_e5_runtime_uses_validated_cached_embeddings(tmp_path):
    chunks = [
        {"chunk_id": "a", "doc_id": "law-a"},
        {"chunk_id": "b", "doc_id": "law-b"},
    ]
    embeddings = tmp_path / "e5.npz"
    metadata = tmp_path / "e5.json"
    np.savez_compressed(embeddings, embeddings=np.asarray([[0.1, 0.0], [0.9, 0.0]], dtype=np.float32))
    metadata.write_text(
        json.dumps({"chunk_ids": ["a", "b"], "query_prefix": "query: "}),
        encoding="utf-8",
    )

    retriever = RuntimeE5Retriever(
        chunks=chunks,
        embeddings_path=embeddings,
        metadata_path=metadata,
        model_name="unused",
        model=FakeModel(),
    )

    assert [row["chunk_id"] for row in retriever.search("question", top_k=2)] == ["b", "a"]


def test_e5_runtime_rejects_mismatched_chunk_order(tmp_path):
    embeddings = tmp_path / "e5.npz"
    metadata = tmp_path / "e5.json"
    np.savez_compressed(embeddings, embeddings=np.asarray([[1.0, 0.0]], dtype=np.float32))
    metadata.write_text(json.dumps({"chunk_ids": ["wrong"]}), encoding="utf-8")

    try:
        RuntimeE5Retriever(
            chunks=[{"chunk_id": "actual"}],
            embeddings_path=embeddings,
            metadata_path=metadata,
            model_name="unused",
            model=FakeModel(),
        )
    except ValueError as exc:
        assert "chunk order" in str(exc)
    else:
        raise AssertionError("mismatched cache must be rejected")


def test_production_warm_preloads_dense_and_reranker_models():
    class Dense:
        calls = 0

        def search(self, query, *, top_k):
            assert query
            assert top_k == 1
            self.calls += 1
            return []

    class Retriever:
        config = type("Config", (), {"variant": "bm25_safe_router"})()
        chunks = []
        index = {}
        e5_retriever = Dense()
        reranker = object()

    retriever = Retriever()
    runtime = ProductionRuntime(
        ProductionConfig(hybrid_e5_enabled=True, reranker_enabled=True),
        retriever=retriever,
    )

    health = runtime.warm()

    assert retriever.e5_retriever.calls == 1
    assert health["ready"] is True
