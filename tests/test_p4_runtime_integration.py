"""Integration tests for P4 Claim-Wise Evidence Union and Article->Clause pull in RuntimeRetriever."""

from __future__ import annotations

import json
from pathlib import Path
import time

from traffic_rag.config import ProductionConfig
from traffic_rag.runtime.onnx_reranker import rerank_with_claim_union_fallback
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
