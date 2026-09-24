import json

from scripts.benchmark_hybrid_onnx_reranker import load_unique_cases, metric_row, summarize


def test_load_unique_cases_deduplicates_variants(tmp_path):
    row = {
        "id": "case-1",
        "query": "question",
        "dataset": "gold",
        "relevant_chunk_ids": ["c1"],
        "expected_doc_ids": ["d1"],
    }
    path = tmp_path / "report.json"
    path.write_text(json.dumps({"datasets": {"a": {"results": [row, {**row, "variant": "b"}]}}}), encoding="utf-8")

    assert [case["id"] for case in load_unique_cases(path)] == ["case-1"]


def test_metric_row_separates_candidate_and_reranker_failures():
    case = {
        "id": "case-1",
        "query": "q",
        "dataset": "gold",
        "category": "x",
        "relevant_chunk_ids": ["good"],
    }
    candidate_miss = metric_row(case, [{"chunk_id": "bad"}], candidate_ids=["bad"])
    wrong_top = metric_row(
        case,
        [{"chunk_id": "bad"}, {"chunk_id": "good"}],
        candidate_ids=["bad", "good"],
    )

    assert candidate_miss["failure_bucket"] == "candidate_miss"
    assert wrong_top["failure_bucket"] == "reranker_wrong_top1"
    assert wrong_top["reciprocal_rank"] == 0.5


def test_summarize_reports_retrieval_metrics():
    rows = [
        {
            "reciprocal_rank": 1.0,
            "hit_at_1": True,
            "hit_at_5": True,
            "all_recall_at_10": True,
            "candidate_all_recall": True,
            "failure_bucket": "pass",
        },
        {
            "reciprocal_rank": 0.0,
            "hit_at_1": False,
            "hit_at_5": False,
            "all_recall_at_10": False,
            "candidate_all_recall": False,
            "failure_bucket": "candidate_miss",
        },
    ]

    result = summarize(rows, [10.0, 20.0])

    assert result["mrr_at_10"] == 0.5
    assert result["hit_at_1"] == 0.5
    assert result["candidate_all_recall"] == 0.5
    assert result["latency_p50_ms"] == 15.0
