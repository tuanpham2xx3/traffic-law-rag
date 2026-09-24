from pathlib import Path

import numpy as np

from traffic_rag.runtime.onnx_reranker import OnnxCrossEncoderReranker, rerank_with_fallback
from traffic_rag.runtime.retriever import RuntimeRetriever, RuntimeRetrieverConfig


class FakeTokenizer:
    def __call__(self, queries, texts, **kwargs):
        assert kwargs["padding"] is True
        assert kwargs["truncation"] is True
        assert kwargs["max_length"] == 384
        return {
            "input_ids": np.asarray([[index + 1, 2] for index in range(len(texts))], dtype=np.int64),
            "attention_mask": np.ones((len(texts), 2), dtype=np.int64),
        }


class FakeInput:
    def __init__(self, name):
        self.name = name


class FakeSession:
    def get_inputs(self):
        return [FakeInput("input_ids"), FakeInput("attention_mask")]

    def run(self, _outputs, inputs):
        scores = inputs["input_ids"][:, :1].astype(np.float32)
        return [scores]


def test_onnx_reranker_orders_candidates_by_model_score():
    reranker = OnnxCrossEncoderReranker(
        Path("unused.onnx"),
        tokenizer=FakeTokenizer(),
        session=FakeSession(),
        batch_size=3,
    )
    rows = [
        {"chunk_id": "a", "score": 10.0},
        {"chunk_id": "b", "score": 9.0},
        {"chunk_id": "c", "score": 8.0},
    ]
    chunks = {
        "a": {"chunk_id": "a", "text": "first"},
        "b": {"chunk_id": "b", "text": "second"},
        "c": {"chunk_id": "c", "text": "third"},
    }

    ranked = reranker.rerank("question", rows, chunks, top_k=2)

    assert [row["chunk_id"] for row in ranked] == ["c", "b"]
    assert ranked[0]["reranker_score"] == 3.0
    assert ranked[0]["source_rank"] == 3


def test_rerank_falls_back_to_original_order_when_model_fails():
    class BrokenReranker:
        def rerank(self, *args, **kwargs):
            raise RuntimeError("onnx unavailable")

    rows = [{"chunk_id": "a"}, {"chunk_id": "b"}, {"chunk_id": "c"}]
    ranked, metadata = rerank_with_fallback(
        query="question",
        rows=rows,
        chunks_by_id={},
        reranker=BrokenReranker(),
        top_k=2,
        max_latency_ms=1000,
    )

    assert ranked == rows[:2]
    assert metadata["applied"] is False
    assert metadata["fallback"] == "RuntimeError"
    assert "onnx unavailable" not in metadata["fallback"]


def test_rerank_rejects_late_result_and_preserves_original_order(monkeypatch):
    class SlowReranker:
        def rerank(self, *args, **kwargs):
            return [{"chunk_id": "b"}, {"chunk_id": "a"}]

    ticks = iter([10.0, 10.2])
    monkeypatch.setattr("traffic_rag.runtime.onnx_reranker.time.perf_counter", lambda: next(ticks))
    rows = [{"chunk_id": "a"}, {"chunk_id": "b"}]

    ranked, metadata = rerank_with_fallback(
        query="question",
        rows=rows,
        chunks_by_id={},
        reranker=SlowReranker(),
        top_k=2,
        max_latency_ms=100,
    )

    assert ranked == rows
    assert metadata["applied"] is False
    assert metadata["fallback"] == "latency_budget_exceeded"


def test_runtime_retriever_applies_injected_reranker_to_candidate_pool(tmp_path, monkeypatch):
    chunks_path = tmp_path / "chunks.jsonl"
    chunks_path.write_text(
        '\n'.join(
            [
                '{"chunk_id":"a","doc_id":"law","text":"first"}',
                '{"chunk_id":"b","doc_id":"law","text":"second"}',
                '{"chunk_id":"c","doc_id":"law","text":"third"}',
            ]
        ) + '\n',
        encoding="utf-8",
    )

    def fake_run_variant(**kwargs):
        rows = [
            {"chunk_id": "a", "doc_id": "law", "score": 3.0},
            {"chunk_id": "b", "doc_id": "law", "score": 2.0},
            {"chunk_id": "c", "doc_id": "law", "score": 1.0},
        ]
        return rows[: kwargs["top_k"]], {}

    class ReverseReranker:
        def rerank(self, query, rows, chunks_by_id, *, top_k):
            return list(reversed(rows))[:top_k]

    monkeypatch.setattr("traffic_rag.runtime.retriever.run_variant", fake_run_variant)
    retriever = RuntimeRetriever(
        RuntimeRetrieverConfig(
            chunks_path=chunks_path,
            top_k=2,
            candidate_k=3,
            reranker_enabled=True,
        ),
        reranker=ReverseReranker(),
    )

    result = retriever.retrieve("question")

    assert result["retrieved_chunk_ids"] == ["c", "b"]
    assert result["reranker"]["applied"] is True


def test_runtime_retriever_fuses_e5_candidates_before_reranking(tmp_path, monkeypatch):
    chunks_path = tmp_path / "chunks.jsonl"
    chunks_path.write_text(
        '\n'.join(
            [
                '{"chunk_id":"a","doc_id":"law","text":"first"}',
                '{"chunk_id":"b","doc_id":"law","text":"second"}',
                '{"chunk_id":"dense","doc_id":"law","text":"dense"}',
            ]
        ) + '\n',
        encoding="utf-8",
    )

    def fake_run_variant(**kwargs):
        return [
            {"chunk_id": "a", "doc_id": "law", "score": 2.0},
            {"chunk_id": "b", "doc_id": "law", "score": 1.0},
        ][: kwargs["top_k"]], {}

    class FakeE5:
        def search(self, query, *, top_k):
            return [{"chunk_id": "dense", "doc_id": "law", "score": 0.9, "retriever": "e5_base"}]

    class DenseFirstReranker:
        def rerank(self, query, rows, chunks_by_id, *, top_k):
            return sorted(rows, key=lambda row: row["chunk_id"] != "dense")[:top_k]

    monkeypatch.setattr("traffic_rag.runtime.retriever.run_variant", fake_run_variant)
    retriever = RuntimeRetriever(
        RuntimeRetrieverConfig(
            chunks_path=chunks_path,
            top_k=2,
            candidate_k=3,
            reranker_enabled=True,
            hybrid_e5_enabled=True,
        ),
        reranker=DenseFirstReranker(),
        e5_retriever=FakeE5(),
    )

    result = retriever.retrieve("question")

    assert result["retrieved_chunk_ids"][0] == "dense"
    assert result["hybrid_e5"] == {"enabled": True, "applied": True, "fallback": None}
