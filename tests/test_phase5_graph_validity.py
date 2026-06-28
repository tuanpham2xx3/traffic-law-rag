import json
from pathlib import Path

import pytest
import yaml

from traffic_eval.retrieval.graph_validity import GraphValidityIndex, chunk_ref, extract_article_refs, merge_ranked_rows
from traffic_eval.retrieval.phase5_graph_validity import (
    DEFAULT_GOLD_PATHS,
    _merge_budgeted_rows,
    _is_typed_phase5_query,
    _select_budgeted_expansions,
    main,
    run_benchmark,
)


def test_chunk_ref_parses_article_clause_and_point():
    chunk = {
        "doc_id": "DOC",
        "article_path": {"article": "Điều 39", "clause": "1", "point": "đ"},
    }
    ref = chunk_ref(chunk)
    assert ref.doc_id == "DOC"
    assert ref.article == "39"
    assert ref.clause == "1"
    assert ref.point == "dd"


def test_extract_article_refs_from_query_text():
    refs = extract_article_refs("Theo điểm a khoản 2 Điều 57 và Điều 88 thì sao?")
    assert refs == {"57", "88"}


def test_same_article_neighbors_and_related_chunks():
    chunks = [
        {"chunk_id": "DOC::dieu_1::khoan_1::0001", "doc_id": "DOC", "article_path": {"article": "Điều 1", "clause": "1"}, "text": "a"},
        {"chunk_id": "DOC::dieu_1::khoan_2::0002", "doc_id": "DOC", "article_path": {"article": "Điều 1", "clause": "2"}, "text": "b"},
        {
            "chunk_id": "DOC::dieu_2::0003",
            "doc_id": "DOC",
            "article_path": {"article": "Điều 2"},
            "text": "c",
            "related_chunk_ids": ["DOC::dieu_1::khoan_1::0001"],
        },
    ]
    graph = GraphValidityIndex(chunks)
    assert graph.same_article_neighbors("DOC::dieu_1::khoan_1::0001") == ["DOC::dieu_1::khoan_2::0002"]
    assert graph.related_chunks("DOC::dieu_2::0003") == ["DOC::dieu_1::khoan_1::0001"]


def test_validity_expansion_requires_validity_query_hint():
    chunks = [
        {
            "chunk_id": "DOC::effective",
            "doc_id": "DOC",
            "article_path": {"article": "Điều 9"},
            "text": "có hiệu lực thi hành",
            "validity": {"effective_date": "2025-01-01"},
        }
    ]
    graph = GraphValidityIndex(chunks)
    assert graph.validity_expansion("Văn bản có hiệu lực khi nào?", ["DOC"]) == ["DOC::effective"]
    assert graph.validity_expansion("Mức phạt là bao nhiêu?", ["DOC"]) == []


def test_merge_ranked_rows_can_promote_keyword_expansion():
    chunks = [
        {
            "chunk_id": "DOC::seed",
            "doc_id": "DOC",
            "article_path": {"article": "Điều 1"},
            "text": "seed",
        },
        {
            "chunk_id": "DOC::target",
            "doc_id": "DOC",
            "article_path": {"article": "Điều 2"},
            "text": "nguồn gốc quyền sở hữu nghĩa vụ tài chính",
        },
    ]
    graph = GraphValidityIndex(chunks)
    rows = merge_ranked_rows(
        base_rows=[{"chunk_id": "DOC::seed", "doc_id": "DOC", "score": 1.0}],
        expansion_ids=[("DOC::target", "keyword")],
        graph=graph,
        query="nguồn gốc quyền sở hữu nghĩa vụ tài chính",
        top_k=1,
    )
    assert rows[0]["chunk_id"] == "DOC::target"


def test_budgeted_expansion_selects_and_inserts_at_most_two():
    chunks = [
        {"chunk_id": "seed", "doc_id": "DOC", "text": "seed"},
        {"chunk_id": "a", "doc_id": "DOC", "text": "hieu luc ngay mot"},
        {"chunk_id": "b", "doc_id": "DOC", "text": "hieu luc ngay hai"},
        {"chunk_id": "c", "doc_id": "DOC", "text": "unrelated"},
    ]
    graph = GraphValidityIndex(chunks)
    selected = _select_budgeted_expansions(
        expansions=[("a", "validity"), ("b", "validity"), ("c", "keyword")],
        graph=graph,
        query="hieu luc ngay nao",
        base_ids={"seed"},
        budget=2,
    )
    rows = _merge_budgeted_rows(
        seed_rows=[{"chunk_id": "seed", "doc_id": "DOC", "score": 1.0}],
        expansions=selected,
        graph=graph,
        top_k=3,
    )
    assert len(selected) == 2
    assert rows[-1]["chunk_id"] == "seed"


def test_rankdepth_router_only_accepts_typed_phase5_intents():
    assert _is_typed_phase5_query("Van ban co hieu luc tu ngay nao?")
    assert _is_typed_phase5_query("Co quan kiem tra kien thuc phuc hoi diem?")
    assert not _is_typed_phase5_query("Muc phat vuot toc do la bao nhieu?")


def test_phase5_benchmark_smoke(tmp_path):
    chunks = tmp_path / "chunks.jsonl"
    chunks.write_text(
        "\n".join(
            json.dumps(row, ensure_ascii=False)
            for row in [
                {
                    "chunk_id": "DOC::dieu_1::0001",
                    "doc_id": "DOC",
                    "official_symbol": "1/2026/TT",
                    "title": "Doc",
                    "topics": [],
                    "article_path": {"article": "Điều 1"},
                    "text": "seed alpha",
                    "enriched_text": "seed alpha",
                },
                {
                    "chunk_id": "DOC::dieu_9::0002",
                    "doc_id": "DOC",
                    "official_symbol": "1/2026/TT",
                    "title": "Doc",
                    "topics": [],
                    "article_path": {"article": "Điều 9"},
                    "text": "văn bản có hiệu lực thi hành từ ngày 01 tháng 01 năm 2025",
                    "enriched_text": "văn bản có hiệu lực thi hành từ ngày 01 tháng 01 năm 2025",
                },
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
                        "question": "Văn bản có hiệu lực từ ngày nào?",
                        "expected_doc_ids": ["DOC"],
                        "relevant_chunk_ids": ["DOC::dieu_9::0002"],
                        "category": "validity_effective_date",
                        "difficulty": "easy",
                    }
                ]
            },
            allow_unicode=True,
        ),
        encoding="utf-8",
    )
    metadata = tmp_path / "validity.yaml"
    metadata.write_text("documents: {}\nchunks: {}\n", encoding="utf-8")
    report = run_benchmark(
        chunks_path=chunks,
        gold_paths=[gold],
        metadata_path=metadata,
        triage_path=None,
        top_k=1,
        candidate_k=2,
    )
    assert report["case_count"] == 1
    assert "bm25_graph_validity_combo" in report["summary"]
    assert report["gate"]["baseline_variant"] == "bm25_safe_router"
    assert report["gate"]["research_reference_variant"] == "bm25_baseline"
    assert report["control_corpus"] == "raw_chunks_without_validity_overrides"
    assert report["expansion_noise"]["provenance_complete"] is True


def test_default_split_discipline_excludes_legacy_test():
    assert [path.as_posix() for path in DEFAULT_GOLD_PATHS] == [
        "evals/gold/dev.yaml",
        "evals/gold/validation.yaml",
    ]


def test_legacy_test_requires_explicit_diagnostics_opt_in(tmp_path):
    with pytest.raises(ValueError, match="diagnostics-only"):
        run_benchmark(
            chunks_path=tmp_path / "unused.jsonl",
            gold_paths=[Path("evals/gold/test.yaml")],
            metadata_path=tmp_path / "unused.yaml",
            triage_path=None,
            top_k=10,
            candidate_k=50,
        )


def test_validity_overrides_do_not_mutate_control_or_reference(tmp_path):
    chunks = tmp_path / "chunks.jsonl"
    chunks.write_text(
        "\n".join(
            [
                json.dumps(
                    {
                        "chunk_id": "DOC::control",
                        "doc_id": "DOC",
                        "text": "ordinary text",
                        "enriched_text": "ordinary text",
                        "topics": [],
                    }
                ),
                json.dumps(
                    {
                        "chunk_id": "DOC::candidate",
                        "doc_id": "DOC",
                        "text": "unrelated",
                        "enriched_text": "unrelated",
                        "topics": [],
                    }
                ),
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    gold = tmp_path / "validation.yaml"
    gold.write_text(
        yaml.safe_dump(
            {
                "cases": [
                    {
                        "id": "case",
                        "question": "hieu luc unique override token",
                        "expected_doc_ids": ["DOC"],
                        "relevant_chunk_ids": ["DOC::candidate"],
                    }
                ]
            }
        ),
        encoding="utf-8",
    )
    metadata = tmp_path / "validity.yaml"
    metadata.write_text(
        yaml.safe_dump(
            {
                "documents": {},
                "chunks": {"DOC::candidate": {"validity_note": "hieu luc unique override token"}},
            }
        ),
        encoding="utf-8",
    )

    report = run_benchmark(
        chunks_path=chunks,
        gold_paths=[gold],
        metadata_path=metadata,
        triage_path=None,
        top_k=1,
        candidate_k=2,
    )
    rows = {(row["variant"], row["id"]): row for row in report["results"]}
    assert rows[("bm25_baseline", "case")]["matched_chunk_ids"] == []
    assert rows[("bm25_safe_router", "case")]["matched_chunk_ids"] == []
    assert rows[("bm25_plus_validity_effective", "case")]["matched_chunk_ids"] == ["DOC::candidate"]
    assert report["metadata"]["chunks"] == 1


def test_gate_includes_mrr_zero_regression_and_noise_provenance(tmp_path, monkeypatch):
    report = _minimal_report_with_forced_candidate_regression(tmp_path, monkeypatch)
    assert report["gate"]["overall_mrr_not_lower"] is False
    assert report["gate"]["new_regression_count"] == 1
    assert report["gate"]["zero_new_regressions"] is False
    assert report["gate"]["phase5_passed"] is False
    assert {"edge_type", "confidence", "provenance"} <= set(
        report["expansion_noise"]["selected_expansions"][0]
    )


def test_ci_mode_returns_nonzero_on_failed_gate(tmp_path, monkeypatch):
    monkeypatch.setattr(
        "traffic_eval.retrieval.phase5_graph_validity.run_benchmark",
        lambda **_kwargs: {
            "case_count": 1,
            "best_candidate_variant": "candidate",
            "gate": {"phase5_passed": False},
        },
    )
    monkeypatch.setattr("traffic_eval.retrieval.phase5_graph_validity.write_reports", lambda *_args: None)
    assert main(["--ci", "--out-dir", str(tmp_path)]) == 1
    assert main(["--out-dir", str(tmp_path)]) == 0


def _minimal_report_with_forced_candidate_regression(tmp_path, monkeypatch):
    chunks = tmp_path / "chunks.jsonl"
    chunks.write_text(
        json.dumps(
            {
                "chunk_id": "DOC::relevant",
                "doc_id": "DOC",
                "text": "relevant",
                "enriched_text": "relevant",
                "topics": [],
            }
        )
        + "\n",
        encoding="utf-8",
    )
    gold = tmp_path / "validation.yaml"
    gold.write_text(
        yaml.safe_dump(
            {
                "cases": [
                    {
                        "id": "case",
                        "question": "relevant",
                        "expected_doc_ids": ["DOC"],
                        "relevant_chunk_ids": ["DOC::relevant"],
                    }
                ]
            }
        ),
        encoding="utf-8",
    )
    metadata = tmp_path / "validity.yaml"
    metadata.write_text("documents: {}\nchunks: {}\n", encoding="utf-8")

    def fake_run_variant(*, variant, **_kwargs):
        if variant in {"bm25_baseline", "bm25_safe_router"}:
            return [{"chunk_id": "DOC::relevant", "doc_id": "DOC", "score": 1.0}], {}
        return [], {
            "phase5": {
                "routed": True,
                "selected_expansion_count": 1,
                "selected_expansions": [
                    {
                        "chunk_id": "DOC::missing",
                        "edge_type": ["validity"],
                        "confidence": 1.0,
                        "provenance": {"source": "graph_validity_index"},
                    }
                ],
            }
        }

    monkeypatch.setattr("traffic_eval.retrieval.phase5_graph_validity.run_variant", fake_run_variant)
    return run_benchmark(
        chunks_path=chunks,
        gold_paths=[gold],
        metadata_path=metadata,
        triage_path=None,
        top_k=1,
        candidate_k=1,
    )
