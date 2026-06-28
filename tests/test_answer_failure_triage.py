import json
from pathlib import Path

import yaml

from traffic_eval.answer.failure_triage import (
    classify_final_action,
    expected_rank_evidence,
    run_triage,
    write_reports,
)


def test_rank_evidence_tracks_top_k_top20_and_depth():
    evidence = expected_rank_evidence(
        ["a", "b", "missing"],
        {"x": 1, "a": 12, "b": 30},
        top_k=10,
        rank_depth=50,
    )
    assert evidence["expected_ranks_top_depth"] == {"a": 12, "b": 30}
    assert evidence["missing_expected_citations"] == ["missing"]
    assert evidence["best_expected_rank"] == 12
    assert evidence["expected_found_at_10"] is False
    assert evidence["expected_found_at_20"] is True
    assert evidence["expected_found_at_depth"] is True


def test_rerank_candidate_requires_expected_rank_outside_top_k_inside_depth():
    row = {
        "failure_buckets": ["missing_fact", "missing_citation", "over_refusal"],
        "answerable": True,
        "expected_citations": ["target"],
        "expected_found_at_10": False,
        "best_expected_rank": 12,
        "top_k": 10,
        "rank_depth": 50,
        "domain": "vehicle_registration",
        "reasoning_type": "single_hop",
    }
    assert classify_final_action(row)[0] == "phase4_rerank_candidate"


def test_missing_top_depth_is_retrieval_query_gap_not_rerank():
    row = {
        "failure_buckets": ["missing_fact", "missing_citation", "over_refusal"],
        "answerable": True,
        "expected_citations": ["target"],
        "expected_found_at_10": False,
        "best_expected_rank": None,
        "top_k": 10,
        "rank_depth": 50,
        "domain": "vehicle_registration",
        "reasoning_type": "single_hop",
    }
    assert classify_final_action(row)[0] == "retrieval_query_gap"


def test_forbidden_only_maps_to_gold_or_evaluator_review():
    row = {
        "failure_buckets": ["forbidden_claim"],
        "expected_citations": ["target"],
        "expected_found_at_10": True,
        "best_expected_rank": 1,
        "top_k": 10,
        "rank_depth": 50,
        "domain": "vehicle_registration",
        "reasoning_type": "single_hop",
    }
    assert classify_final_action(row)[0] == "gold_case_or_evaluator_review"


def test_correct_refusal_missing_fact_bucket_is_accepted_artifact():
    row = {
        "failure_buckets": ["missing_fact"],
        "answerable": False,
        "refusal_correct": True,
        "expected_citations": [],
        "expected_found_at_10": False,
        "best_expected_rank": None,
        "top_k": 10,
        "rank_depth": 50,
        "domain": "sanctions",
        "reasoning_type": "refusal",
    }
    action, reason = classify_final_action(row)
    assert action == "none"
    assert "accepted evaluator artifact" in reason


def test_phase5_shape_takes_precedence_for_complex_missing_support():
    row = {
        "failure_buckets": ["missing_fact", "missing_citation"],
        "answerable": True,
        "expected_citations": ["a", "b"],
        "expected_doc_ids": ["DOC-1", "DOC-2"],
        "expected_found_at_10": False,
        "best_expected_rank": 15,
        "top_k": 10,
        "rank_depth": 50,
        "domain": "validity_repeal",
        "reasoning_type": "multi_hop",
    }
    assert classify_final_action(row)[0] == "phase5_graph_validity_candidate"


def test_partial_top10_support_is_not_prompt_only():
    row = {
        "failure_buckets": ["missing_fact", "missing_citation"],
        "answerable": True,
        "expected_citations": ["a", "b"],
        "expected_found_at_10": True,
        "partial_expected_support_top10": True,
        "all_expected_support_top10": False,
        "best_expected_rank": 1,
        "top_k": 10,
        "rank_depth": 50,
        "domain": "validity_transition",
        "reasoning_type": "multi_hop",
    }
    action, reason = classify_final_action(row)
    assert action == "partial_top10_support"
    assert "partial expected support" in reason


def test_run_triage_smoke_writes_reports(tmp_path):
    chunks = tmp_path / "chunks.jsonl"
    chunks.write_text(
        "\n".join(
            [
                json.dumps(
                    {
                        "chunk_id": "DOC::a",
                        "doc_id": "DOC",
                        "official_symbol": "1/2026/TT",
                        "title": "Doc",
                        "topics": ["vehicle_registration"],
                        "article_path": {"article": "Điều 1"},
                        "text": "alpha target",
                        "enriched_text": "alpha target",
                    },
                    ensure_ascii=False,
                ),
                json.dumps(
                    {
                        "chunk_id": "DOC::b",
                        "doc_id": "DOC",
                        "official_symbol": "1/2026/TT",
                        "title": "Doc",
                        "topics": ["vehicle_registration"],
                        "article_path": {"article": "Điều 2"},
                        "text": "beta",
                        "enriched_text": "beta",
                    },
                    ensure_ascii=False,
                ),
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
                        "split": "dev",
                        "question": "alpha target",
                        "answerable": True,
                        "domain": "vehicle_registration",
                        "reasoning_type": "single_hop",
                        "expected_doc_ids": ["DOC"],
                        "expected_citations": ["DOC::a"],
                    }
                ]
            },
            allow_unicode=True,
        ),
        encoding="utf-8",
    )
    report_path = tmp_path / "answer_eval_report.json"
    report_path.write_text(
        json.dumps(
            {
                "results": [
                    {
                        "case_id": "case-1",
                        "split": "dev",
                        "domain": "vehicle_registration",
                        "reasoning_type": "single_hop",
                        "answerable": True,
                        "question": "alpha target",
                        "failure_buckets": [],
                        "suggested_next_action": "none",
                        "expected_citations": ["DOC::a"],
                        "actual_citations": ["DOC::a"],
                        "meta": {"retrieved_chunk_ids": ["DOC::a"]},
                    }
                ]
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    report = run_triage(gold_paths=[gold], report_path=report_path, chunks_path=chunks, top_k=1, rank_depth=2)
    out_dir = tmp_path / "triage"
    write_reports(report, out_dir)

    assert report["case_count"] == 1
    assert report["rows"][0]["final_action"] == "none"
    assert (out_dir / "triage_report.json").exists()
    assert (out_dir / "triage_summary.md").exists()
    assert (out_dir / "triage_cases.csv").exists()
