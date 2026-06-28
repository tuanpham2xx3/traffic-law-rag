import json
from pathlib import Path

import pytest
import yaml

from traffic_eval.retrieval.phase4_targeted_rerank import (
    PRODUCTION_CONTROL,
    build_gate,
    lexical_score,
    location_score,
    phrase_score,
    routed_intent_scorer,
    should_route_rerank,
    run_benchmark,
    run_variant,
    main,
)
from traffic_corpus.chunking.bm25 import build_bm25_index


def _chunk(chunk_id: str, text: str, *, doc_id: str = "DOC", article: str = "Điều 1") -> dict:
    return {
        "chunk_id": chunk_id,
        "doc_id": doc_id,
        "official_symbol": "1/2026/TT",
        "title": "Doc",
        "topics": [],
        "article_path": {"article": article},
        "text": text,
        "enriched_text": text,
    }


def test_lexical_and_phrase_scores_prefer_matching_chunk():
    good = _chunk("good", "Dừng xe là trạng thái đứng yên tạm thời của xe.")
    bad = _chunk("bad", "Xe ưu tiên gồm xe chữa cháy và xe quân sự.")
    query = "Dừng xe được định nghĩa như thế nào?"
    assert lexical_score(query, good) > lexical_score(query, bad)
    assert phrase_score("dừng xe là trạng thái", good) > phrase_score("dừng xe là trạng thái", bad)


def test_location_score_uses_doc_and_article_hints():
    chunk = _chunk("target", "Nội dung Điều 18.", doc_id="LAW-TTATGTDB-2024", article="Điều 18")
    query = "Theo Điều 18 Luật Trật tự, an toàn giao thông đường bộ thì sao?"
    assert location_score(query, chunk) >= 2.0


def test_rerank_variant_can_promote_lower_bm25_candidate():
    chunks = [
        _chunk("bad", "đường bộ đăng ký xe"),
        _chunk("good", "Dừng xe là trạng thái đứng yên tạm thời của xe."),
    ]
    index = build_bm25_index(chunks)
    rows, _filters = run_variant(
        variant="hybrid_lexical_location_rerank",
        query="Dừng xe được định nghĩa như thế nào?",
        index=index,
        chunks_by_id={chunk["chunk_id"]: chunk for chunk in chunks},
        top_k=1,
        candidate_k=2,
    )
    assert rows[0]["chunk_id"] == "good"


def test_round1_router_is_deterministic_and_bounded_to_explicit_intents():
    assert should_route_rerank("Theo Luat Duong bo, duong bo bao gom nhung gi?")
    assert should_route_rerank("Dung xe duoc dinh nghia nhu the nao?")
    assert not should_route_rerank("Muc phat la bao nhieu?")


def test_round2_intent_router_excludes_validity_and_selects_one_scorer():
    assert (
        routed_intent_scorer("Dung xe duoc dinh nghia nhu the nao?")
        == "location_field_boost_rerank"
    )
    assert (
        routed_intent_scorer("Thu tuc thu hoi chung nhan dang ky xe?")
        == "phrase_overlap_rerank"
    )
    assert routed_intent_scorer("Quy dinh chuyen tiep co hieu luc khi nao?") == ""


def test_phase4_benchmark_smoke(tmp_path):
    chunks = tmp_path / "chunks.jsonl"
    chunks.write_text(
        "\n".join(
            json.dumps(row, ensure_ascii=False)
            for row in [
                _chunk("DOC::dieu_1::0001", "seed alpha"),
                _chunk("DOC::dieu_2::0002", "target beta"),
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    gold = tmp_path / "gold.yaml"
    gold.write_text(
        yaml.safe_dump(
            {
                "cases": [
                    {
                        "id": "case-1",
                        "question": "target beta",
                        "expected_doc_ids": ["DOC"],
                        "relevant_chunk_ids": ["DOC::dieu_2::0002"],
                        "category": "traffic_rules",
                        "difficulty": "easy",
                    }
                ]
            },
            allow_unicode=True,
        ),
        encoding="utf-8",
    )
    report = run_benchmark(chunks_path=chunks, gold_paths=[gold], triage_path=None, top_k=1, candidate_k=2)
    assert report["case_count"] == 1
    assert "hybrid_lexical_location_rerank" in report["summary"]
    assert report["controls"]["production_promotion"] == "bm25_safe_router"
    assert report["controls"]["research_reference_only"] == "bm25_baseline"
    assert report["gate"]["baseline_variant"] == PRODUCTION_CONTROL
    assert report["split_discipline"]["test_loaded"] is False
    assert report["run_metadata"]["input_sha256"][str(chunks)]


def test_phase4_benchmark_blocks_test_without_explicit_diagnostics(tmp_path):
    chunks = tmp_path / "chunks.jsonl"
    chunks.write_text(json.dumps(_chunk("one", "target")) + "\n", encoding="utf-8")
    gold = tmp_path / "test.yaml"
    gold.write_text("cases: []\n", encoding="utf-8")

    with pytest.raises(ValueError, match="test/holdout Gold is blocked"):
        run_benchmark(
            chunks_path=chunks,
            gold_paths=[gold],
            triage_path=None,
            top_k=1,
            candidate_k=1,
        )


def test_legacy_test_diagnostics_are_excluded_from_gate(tmp_path):
    chunks = tmp_path / "chunks.jsonl"
    chunks.write_text(json.dumps(_chunk("one", "target")) + "\n", encoding="utf-8")
    gold = tmp_path / "test.yaml"
    gold.write_text(
        yaml.safe_dump(
            {
                "cases": [
                    {
                        "id": "case-1",
                        "question": "target",
                        "expected_doc_ids": ["DOC"],
                        "relevant_chunk_ids": ["one"],
                    }
                ]
            }
        ),
        encoding="utf-8",
    )
    report = run_benchmark(
        chunks_path=chunks,
        gold_paths=[gold],
        triage_path=None,
        top_k=1,
        candidate_k=1,
        allow_test=True,
    )

    assert report["split_discipline"]["test_promotion_eligible"] is False
    assert report["gate"]["promotion_eligible_cases"] == 0
    assert report["gate"]["diagnostic_test_cases_excluded"] == 1
    assert report["gate"]["phase4_passed"] is False


def test_ci_mode_returns_nonzero_when_gate_fails(monkeypatch, tmp_path):
    monkeypatch.setattr(
        "traffic_eval.retrieval.phase4_targeted_rerank.run_benchmark",
        lambda **kwargs: {
            "case_count": 1,
            "best_candidate_variant": "candidate",
            "gate": {"phase4_passed": False},
        },
    )
    monkeypatch.setattr("traffic_eval.retrieval.phase4_targeted_rerank.write_reports", lambda report, out_dir: None)

    assert main(["--ci", "--out-dir", str(tmp_path)]) == 1


def test_zero_regression_gate_includes_mrr_and_new_regressions():
    def row(variant, case_id, passed, rank):
        return {
            "variant": variant,
            "dataset": "validation",
            "id": case_id,
            "all_relevant_at_10": passed,
        }

    metrics = {
        "all_recall_at_10": 1.0,
        "mean_relevant_chunk_recall_at_10": 1.0,
        "mean_supporting_doc_recall_at_10": 1.0,
        "mrr_at_10": 1.0,
        "empty_result_rate": 0.0,
    }
    candidate_metrics = {**metrics, "all_recall_at_10": 0.5, "mrr_at_10": 0.5}
    summary = {
        "bm25_safe_router": metrics,
        "candidate": candidate_metrics,
    }
    subset = {
        "bm25_safe_router": {"mean_relevant_chunk_recall_at_10": 0.0},
        "candidate": {"mean_relevant_chunk_recall_at_10": 1.0},
    }
    gate = build_gate(
        results=[
            row("bm25_safe_router", "case-1", True, 1),
            row("bm25_safe_router", "case-2", True, 1),
            row("candidate", "case-1", False, None),
            row("candidate", "case-2", True, 2),
        ],
        summary=summary,
        candidate_variant="candidate",
        candidate_summary=subset,
        candidate_ids={"case-1"},
    )

    assert gate["overall_mrr_not_lower"] is False
    assert gate["new_regression_count"] == 1
    assert gate["new_regression_cases"] == ["validation::case-1"]
    assert gate["zero_new_regressions"] is False
    assert gate["phase4_passed"] is False
