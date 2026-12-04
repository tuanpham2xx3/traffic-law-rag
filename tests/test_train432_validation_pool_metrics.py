from tools.data.summarize_train432_validation_pool_metrics import summarize


def test_validation_metrics_use_fixed_candidate_order_and_never_aggregate_test():
    pool = {
        "query_id": "v3-val-001",
        "required_facts": [{"fact": "A"}, {"fact": "B"}],
        "candidates": [
            {"chunk_id": "c1"}, {"chunk_id": "c2"}, {"chunk_id": "c3"},
        ],
    }
    rows = [
        {"query_id": "v3-val-001", "candidate_chunk_id": "c1", "verdict": "SUPPORTS_PARTIAL", "supported_fact_indices": [0]},
        {"query_id": "v3-val-001", "candidate_chunk_id": "c2", "verdict": "SUPPORTS_ALL", "supported_fact_indices": [0, 1]},
        {"query_id": "v3-val-001", "candidate_chunk_id": "c3", "verdict": "ZERO_FACT", "supported_fact_indices": []},
        {"query_id": "v3-test-001", "candidate_chunk_id": "hidden", "verdict": "SUPPORTS_ALL", "supported_fact_indices": [0]},
    ]
    pool["query_id"] = "v3-val-001"
    pool_rows = [pool]
    # Pad the fixture to the required 70 rows/50 candidates so the query-level
    # scoring logic remains guarded by the production shape checks.
    for i in range(2, 71):
        qid = f"v3-val-{i:03}"
        pool_rows.append({"query_id": qid, "required_facts": [{"fact": "x"}],
                          "candidates": [{"chunk_id": f"{qid}-{j}"} for j in range(50)]})
        rows.extend({"query_id": qid, "candidate_chunk_id": f"{qid}-{j}", "verdict": "ZERO_FACT",
                     "supported_fact_indices": []} for j in range(50))
    # The first query uses a three-candidate fixture; pad it with zero judgments.
    for j in range(3, 50):
        pool["candidates"].append({"chunk_id": f"c{j+1}"})
        rows.append({"query_id": "v3-val-001", "candidate_chunk_id": f"c{j+1}",
                     "verdict": "ZERO_FACT", "supported_fact_indices": []})
    result = summarize(pool_rows, rows)
    first = result["per_query"][0]
    assert result["queries"] == 70
    assert result["locked_test_aggregated"] is False
    assert first["all_required_facts_found_by_k"]["10"] is True
    assert first["mrr10_first_candidate_touching_any_required_fact"] == 1.0
    assert result["ndcg10_gain_2powgrade_minus1"] > 0
