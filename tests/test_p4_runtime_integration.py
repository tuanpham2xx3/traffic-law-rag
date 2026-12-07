"""Integration tests for P4 Claim-Wise Evidence Union and Article->Clause pull in RuntimeRetriever."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace
import time

import numpy as np
import pytest

from traffic_rag.config import ProductionConfig
from traffic_rag.runtime.onnx_reranker import OnnxCrossEncoderReranker, rerank_with_claim_union_fallback
from traffic_rag.runtime.retriever import RuntimeRetriever, RuntimeRetrieverConfig, config_from_env


def _write_chunks(tmp_path: Path, chunks: list[dict]) -> Path:
    path = tmp_path / "corpus_v1_chunks.jsonl"
    path.write_text("".join(json.dumps(c, ensure_ascii=False) + "\n" for c in chunks), encoding="utf-8")
    return path


def _chunk(
    chunk_id: str,
    text: str,
    *,
    doc_id: str = "ND-158-2024",
    article: str | None = None,
    clause: str | None = None,
    appendix: str | None = None,
) -> dict:
    return {
        "chunk_id": chunk_id,
        "doc_id": doc_id,
        "text": text,
        "enriched_text_lite": text,
        "title": chunk_id,
        "article_path": {"article": article, "clause": clause, "appendix": appendix},
    }


class _FakeScorerReranker:
    def __init__(self, score_fn) -> None:
        self._score_fn = score_fn
        self.calls: list[str] = []

    def score(self, query: str, texts: list[str]) -> list[float]:
        self.calls.append(query)
        return self._score_fn(query, texts)

    def rerank(self, query: str, rows: list[dict], chunks_by_id: dict[str, dict], *, top_k: int) -> list[dict]:
        cands = [dict(r) for r in rows]
        texts = [str((chunks_by_id.get(str(r["chunk_id"])) or {}).get("text") or "") for r in cands]
        scores = self.score(query, texts)
        for idx, (row, sc) in enumerate(zip(cands, scores, strict=True), start=1):
            row.update(source_rank=idx, reranker_score=sc)
        cands.sort(key=lambda r: (-float(r["reranker_score"]), int(r["source_rank"])))
        return cands[:top_k]


def test_p4_env_config_defaults_and_overrides(tmp_path: Path) -> None:
    cfg_default = config_from_env({})
    assert cfg_default.claim_evidence_union_enabled is False
    assert cfg_default.article_clause_expansion_enabled is False
    assert cfg_default.article_clause_pull_max_per_article == 3

    cfg_on = config_from_env(
        {
            "TRAFFIC_RAG_CLAIM_EVIDENCE_UNION_ENABLED": "true",
            "TRAFFIC_RAG_ARTICLE_CLAUSE_EXPANSION_ENABLED": "1",
            "TRAFFIC_RAG_ARTICLE_CLAUSE_PULL_MAX": "4",
        }
    )
    assert cfg_on.claim_evidence_union_enabled is True
    assert cfg_on.article_clause_expansion_enabled is True
    assert cfg_on.article_clause_pull_max_per_article == 4

    prod_default = ProductionConfig.from_env({})
    assert prod_default.claim_evidence_union_enabled is False
    assert prod_default.article_clause_expansion_enabled is False
    assert prod_default.article_clause_pull_max_per_article == 3

    prod_on = ProductionConfig.from_env(
        {
            "TRAFFIC_RAG_CLAIM_EVIDENCE_UNION_ENABLED": "yes",
            "TRAFFIC_RAG_ARTICLE_CLAUSE_EXPANSION_ENABLED": "on",
            "TRAFFIC_RAG_ARTICLE_CLAUSE_PULL_MAX": "5",
        },
    )
    assert prod_on.claim_evidence_union_enabled is True
    assert prod_on.article_clause_expansion_enabled is True
    assert prod_on.article_clause_pull_max_per_article == 5


def test_default_disabled_preserves_backward_compatible_output(tmp_path: Path) -> None:
    chunks_path = _write_chunks(
        tmp_path,
        [
            _chunk("c1", "Mức phạt vượt đèn đỏ xe máy 4 đến 6 triệu đồng", doc_id="ND-168-2024", article="Điều 7", clause="1"),
            _chunk("c2", "Mức phạt đội mũ bảo hiểm xe máy", doc_id="ND-168-2024", article="Điều 7", clause="2"),
        ],
    )
    fake = _FakeScorerReranker(lambda q, ts: [0.9 if "đèn đỏ" in t else 0.1 for t in ts])
    retriever = RuntimeRetriever(
        RuntimeRetrieverConfig(
            chunks_path=chunks_path,
            top_k=2,
            reranker_enabled=True,
            claim_evidence_union_enabled=False,
            article_clause_expansion_enabled=False,
        ),
        reranker=fake,
    )
    res = retriever.retrieve("Vượt đèn đỏ xe máy phạt bao nhiêu?")
    assert res["reranker"]["applied"] is True
    assert res["claim_evidence_union"]["enabled"] is False
    assert res["claim_evidence_union"]["applied"] is False
    assert "article_clause_pull" not in res["candidate_pool_metadata"]["filters_applied"]
    assert all("p4_selection_reason" not in c for c in res["ranked_chunks"])


def test_single_claim_passthrough_calls_scorer_once(tmp_path: Path) -> None:
    chunks_path = _write_chunks(
        tmp_path,
        [
            _chunk("c1", "Quy định tốc độ khu dân cư 50 km/h", doc_id="TT-38-2024-BGTVT", article="Điều 6", clause="1"),
            _chunk("c2", "Quy định tốc độ ngoài khu dân cư 80 km/h", doc_id="TT-38-2024-BGTVT", article="Điều 7", clause="1"),
        ],
    )
    fake = _FakeScorerReranker(lambda q, ts: [0.2 if "50" in t else 0.9 for t in ts])
    retriever = RuntimeRetriever(
        RuntimeRetrieverConfig(
            chunks_path=chunks_path,
            top_k=2,
            reranker_enabled=True,
            claim_evidence_union_enabled=True,
        ),
        reranker=fake,
    )
    res = retriever.retrieve("Tốc độ tối đa ngoài khu dân cư là bao nhiêu?")
    assert len(fake.calls) == 1
    assert res["claim_evidence_union"]["applied"] is True
    assert res["claim_evidence_union"]["is_multi_claim"] is False
    assert res["retrieved_chunk_ids"] == ["c2", "c1"]


def test_multi_claim_union_rescues_complementary_clause_into_top3(tmp_path: Path) -> None:
    chunks_path = _write_chunks(
        tmp_path,
        [
            _chunk("ND-158-2024::phu_luc_xiii::1701", "Phu luc XIII mau 11 phu hieu xe bon banh cho hang", appendix="Phụ lục XIII"),
            _chunk("ND-158-2024::phu_luc_xiii::1702", "Phu luc XIII mau 12 phu hieu xe bon banh cho hang", appendix="Phụ lục XIII"),
            _chunk("ND-158-2024::dieu_10::khoan_4::0106", "Dieu 10 khoan 4 xe bon banh cho hang phai dan phu hieu XE CHO HANG", article="Điều 10", clause="4"),
            _chunk("ND-158-2024::dieu_10::khoan_1::0103", "Dieu 10 khoan 1 giay phep kinh doanh van tai xe bon banh cho hang", article="Điều 10", clause="1"),
        ],
    )

    def scorer(query: str, texts: list[str]) -> list[float]:
        ql = query.lower()
        out = []
        for t in texts:
            tl = t.lower()
            if "giấy phép kinh doanh vận tải" in ql and "phù hiệu" not in ql:
                out.append(9.5 if "khoan 1" in tl else 1.0)
            elif "phù hiệu" in ql and "giấy phép" not in ql:
                out.append(9.0 if "khoan 4" in tl else (8.0 if "phu luc" in tl else 0.5))
            else:
                if "khoan 4" in tl:
                    out.append(8.5)
                elif "mau 11" in tl:
                    out.append(7.5)
                elif "mau 12" in tl:
                    out.append(7.4)
                else:
                    out.append(2.0)
        return out

    fake = _FakeScorerReranker(scorer)
    retriever = RuntimeRetriever(
        RuntimeRetrieverConfig(
            chunks_path=chunks_path,
            top_k=4,
            reranker_enabled=True,
            claim_evidence_union_enabled=True,
        ),
        reranker=fake,
    )
    q = (
        "Muốn dùng xe bốn bánh có gắn động cơ kinh doanh chở hàng, "
        "giấy phép kinh doanh vận tải của đơn vị phải có nội dung gì? Xe phải dán phù hiệu nào?"
    )
    res = retriever.retrieve(q)
    assert res["claim_evidence_union"]["is_multi_claim"] is True
    assert len(res["claim_evidence_union"]["claims"]) == 2
    assert "ND-158-2024::dieu_10::khoan_1::0103" in res["retrieved_chunk_ids"][:3]
    assert "ND-158-2024::dieu_10::khoan_4::0106" in res["retrieved_chunk_ids"][:3]
    assert res["claim_evidence_union"]["claim_to_citations"]["claim_1"]
    assert res["claim_evidence_union"]["claim_to_citations"]["claim_2"]


def test_article_clause_pull_injects_missing_sibling_clause_for_reranker(tmp_path: Path) -> None:
    # BM25 for "bằng cũ đổi ngay" hits dieu_89::khoan_3 ("đổi bằng cũ") + noise,
    # while dieu_89::khoan_1 has zero exact overlap with "đổi ngay" ("sử dụng theo thời hạn ghi trên giấy phép").
    chunks_path = _write_chunks(
        tmp_path,
        [
            _chunk(
                "LAW-TTATGTDB-2024-P2::dieu_89::khoan_3::0625",
                "Khoản 3 Điều 89 quy định đổi bằng cũ cấp trước ngày luật có hiệu lực khi có nhu cầu đổi ngay",
                doc_id="LAW-TTATGTDB-2024",
                article="Điều 89",
                clause="3",
            ),
            _chunk(
                "LAW-TTATGTDB-2024-P2::dieu_89::khoan_1::0623",
                "Khoản 1 Điều 89 quy định tiếp tục sử dụng theo thời hạn ghi trên văn bản",
                doc_id="LAW-TTATGTDB-2024",
                article="Điều 89",
                clause="1",
            ),
            _chunk(
                "LAW-TTATGTDB-2024-P2::dieu_10::khoan_1::0010",
                "Điều 10 quy định chung về bằng cũ cần đổi ngay trong trường hợp khác",
                doc_id="LAW-TTATGTDB-2024",
                article="Điều 10",
                clause="1",
            ),
        ],
    )
    fake = _FakeScorerReranker(lambda q, ts: [9.5 if "Khoản 1 Điều 89" in t else 3.0 for t in ts])
    retriever = RuntimeRetriever(
        RuntimeRetrieverConfig(
            chunks_path=chunks_path,
            top_k=3,
            candidate_k=2,
            reranker_enabled=True,
            reranker_candidate_k=2,
            claim_evidence_union_enabled=True,
            article_clause_expansion_enabled=True,
            article_clause_pull_max_per_article=3,
        ),
        reranker=fake,
    )
    res = retriever.retrieve("bằng cũ có cần đổi ngay ko?")
    pull_meta = res["candidate_pool_metadata"]["filters_applied"]["article_clause_pull"]
    assert pull_meta["applied"] is True
    assert "LAW-TTATGTDB-2024-P2::dieu_89::khoan_1::0623" in pull_meta["added_chunk_ids"]
    assert res["retrieved_chunk_ids"][0] == "LAW-TTATGTDB-2024-P2::dieu_89::khoan_1::0623"


def test_rerank_with_claim_union_fallback_handles_timeout_and_exception() -> None:
    rows = [{"chunk_id": "c1", "doc_id": "ND-168-2024"}, {"chunk_id": "c2", "doc_id": "ND-168-2024"}]
    chunks = {"c1": {"chunk_id": "c1", "text": "A"}, "c2": {"chunk_id": "c2", "text": "B"}}

    class _ExplodingReranker:
        def score(self, q, ts):
            raise RuntimeError("boom")

        def rerank(self, q, r, c, *, top_k):
            return r[:top_k]

    ranked, meta, union_meta = rerank_with_claim_union_fallback(
        query="Phạt tiền và trừ điểm?",
        rows=rows,
        chunks_by_id=chunks,
        reranker=_ExplodingReranker(),
        top_k=2,
        max_latency_ms=5000.0,
    )
    assert [r["chunk_id"] for r in ranked] == ["c1", "c2"]
    assert meta["applied"] is False
    assert meta["fallback"] == "RuntimeError"
    assert union_meta["applied"] is False

    class _SlowReranker:
        def score(self, q, ts):
            time.sleep(0.05)
            return [0.1, 0.9]

        def rerank(self, q, r, c, *, top_k):
            return r[:top_k]

    ranked2, meta2, union_meta2 = rerank_with_claim_union_fallback(
        query="Phạt tiền và trừ điểm?",
        rows=rows,
        chunks_by_id=chunks,
        reranker=_SlowReranker(),
        top_k=2,
        max_latency_ms=5.0,
    )
    assert [r["chunk_id"] for r in ranked2] == ["c1", "c2"]
    assert meta2["applied"] is False
    assert meta2["fallback"] == "latency_budget_exceeded"
    assert union_meta2["fallback"] == "latency_budget_exceeded"


def test_onnx_reranker_score_pairs_dedup_and_dynamic_length_batching() -> None:
    class _FakeTokenizer:
        def __init__(self) -> None:
            self.calls: list[list[tuple[str, str]]] = []

        def encode_batch(self, pairs: list[tuple[str, str]]) -> list[SimpleNamespace]:
            self.calls.append(list(pairs))
            encs = []
            for a, b in pairs:
                n = max(1, len(f"{a} {b}".split()))
                encs.append(
                    SimpleNamespace(
                        ids=list(range(10, 10 + n)),
                        attention_mask=[1] * n,
                        type_ids=[0] * n,
                    )
                )
            return encs

    class _FakeSession:
        def __init__(self) -> None:
            self.batch_shapes: list[tuple[int, int]] = []

        def get_inputs(self) -> list[SimpleNamespace]:
            return [SimpleNamespace(name="input_ids"), SimpleNamespace(name="attention_mask")]

        def run(self, _outputs, feed: dict[str, np.ndarray]) -> list[np.ndarray]:
            ids = feed["input_ids"]
            mask = feed["attention_mask"]
            self.batch_shapes.append(tuple(ids.shape))
            # Score deterministically from unpadded token sum and effective length
            # (invariant to dynamic batch padding).
            scores = np.array([float(np.sum(ids[i] * mask[i])) for i in range(ids.shape[0])], dtype=np.float32)
            return [scores[:, None]]

    fake_tok = _FakeTokenizer()
    fake_sess = _FakeSession()
    reranker = OnnxCrossEncoderReranker(
        Path("fake.onnx"),
        batch_size=2,
        pad_id=1,
        tokenizer=fake_tok,
        session=fake_sess,
    )

    pairs = [
        ("q1", "a b c d e f g h i j"),  # len 11
        ("q1", "short"),                # len 2
        ("q1", "short"),                # duplicate -> deduped
        ("q2", "x"),                    # len 2
        ("q2", "1 2 3 4 5 6 7 8 9"),    # len 10
    ]
    scores = reranker.score_pairs(pairs, sort_by_length=True)
    assert len(scores) == 5
    assert scores[1] == scores[2]
    assert len(fake_tok.calls) == 1
    assert len(fake_tok.calls[0]) == 4  # 5 pairs -> 4 unique pairs
    # Length-sorted batches of size 2: [(len 2, len 2), (len 10, len 11)] -> max lens 2 and 11
    assert fake_sess.batch_shapes == [(2, 2), (2, 11)]

    # Unsorted score_pairs matches score() with exact order preservation
    single_texts = ["a b c d e f g h i j", "short", "x y z"]
    assert reranker.score("q1", single_texts) == reranker.score_pairs(
        [("q1", t) for t in single_texts],
        sort_by_length=False,
    )


def test_onnx_reranker_real_model_batched_pair_parity_and_speedup() -> None:
    model_path = Path("models/legal-reranker-int8/model-int8.onnx")
    if not model_path.is_file():
        pytest.skip("canonical ONNX model not present")

    reranker = OnnxCrossEncoderReranker(model_path, batch_size=4, intra_op_threads=2)
    query = (
        "Muốn dùng xe bốn bánh có gắn động cơ kinh doanh chở hàng, "
        "giấy phép kinh doanh vận tải của đơn vị phải có nội dung gì? Xe phải dán phù hiệu nào?"
    )
    passages = [
        "Điều 10 khoản 1 Nghị định 158/2024/NĐ-CP quy định giấy phép kinh doanh vận tải bằng xe bốn bánh có gắn động cơ phải ghi rõ loại hình kinh doanh chở hàng.",
        "Điều 10 khoản 4 Nghị định 158/2024/NĐ-CP quy định xe bốn bánh có gắn động cơ kinh doanh chở hàng phải niêm yết phù hiệu XE CHỞ HÀNG theo mẫu quy định.",
        *[
            (
                f"Điều {20 + i} Nghị định 158/2024/NĐ-CP quy định chung về hoạt động vận tải đường bộ số {i}. "
                + ("Quy định bổ sung về quản lý hồ sơ, lưu trữ dữ liệu hành trình, kiểm tra điều kiện an toàn kỹ thuật đối với phương tiện tham gia giao thông trên các tuyến đường được phép hoạt động. " * ((i % 4) + 1))
            )
            for i in range(18)
        ],
    ]
    rows = [
        {"chunk_id": f"ND-158-2024::dieu_10::khoan_1::0001", "doc_id": "ND-158-2024"},
        {"chunk_id": f"ND-158-2024::dieu_10::khoan_4::0004", "doc_id": "ND-158-2024"},
        *[{"chunk_id": f"ND-158-2024::dieu_{20 + i}::00{i:02d}", "doc_id": "ND-158-2024"} for i in range(18)],
    ]
    chunks_by_id = {row["chunk_id"]: {"chunk_id": row["chunk_id"], "doc_id": row["doc_id"], "text": p} for row, p in zip(rows, passages, strict=True)}

    # Warm up ORT session
    reranker.score("khởi động", ["văn bản mẫu"])

    # Unsorted score_pairs must match sequential score() bit-for-bit
    seq_scores = reranker.score(query, passages)
    unsorted_pair_scores = reranker.score_pairs([(query, p) for p in passages], sort_by_length=False)
    assert max(abs(a - b) for a, b in zip(seq_scores, unsorted_pair_scores, strict=True)) == pytest.approx(0.0, abs=1e-6)

    # Measure sequential per-claim scoring vs batched claim union
    class _SequentialOnlyWrapper:
        def score(self, q_text: str, texts: list[str]) -> list[float]:
            return reranker.score(q_text, texts)

        def rerank(self, q_text: str, r: list[dict], c: dict[str, dict], *, top_k: int) -> list[dict]:
            return reranker.rerank(q_text, r, c, top_k=top_k)

    t0 = time.perf_counter()
    ranked_seq, meta_seq, union_seq = rerank_with_claim_union_fallback(
        query=query,
        rows=rows,
        chunks_by_id=chunks_by_id,
        reranker=_SequentialOnlyWrapper(),
        top_k=10,
        max_latency_ms=15000.0,
        enable_article_clause_expansion=True,
    )
    seq_ms = (time.perf_counter() - t0) * 1000.0

    t1 = time.perf_counter()
    ranked_bat, meta_bat, union_bat = rerank_with_claim_union_fallback(
        query=query,
        rows=rows,
        chunks_by_id=chunks_by_id,
        reranker=reranker,
        top_k=10,
        max_latency_ms=15000.0,
        enable_article_clause_expansion=True,
    )
    bat_ms = (time.perf_counter() - t1) * 1000.0

    assert meta_seq["applied"] is True and meta_seq["fallback"] is None
    assert meta_bat["applied"] is True and meta_bat["fallback"] is None
    assert union_bat["stats"]["scorer_calls"] == 1
    assert union_bat["stats"]["batched_pair_scoring"] is True
    assert union_seq["stats"]["scorer_calls"] == 3

    top2_seq = {row["chunk_id"] for row in ranked_seq[:2]}
    top2_bat = {row["chunk_id"] for row in ranked_bat[:2]}
    assert top2_bat == {"ND-158-2024::dieu_10::khoan_1::0001", "ND-158-2024::dieu_10::khoan_4::0004"}
    assert top2_seq == top2_bat
    assert bat_ms < seq_ms
