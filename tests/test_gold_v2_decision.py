from traffic_eval.gold_v2.decision import compare_reports


def metrics(all_recall, chunk_recall, doc_recall, mrr, latency=10.0):
    return {
        "all_recall_at_10": all_recall,
        "mean_relevant_chunk_recall_at_10": chunk_recall,
        "mean_supporting_doc_recall_at_10": doc_recall,
        "mrr_at_10": mrr,
        "empty_result_rate": 0.0,
        "latency_ms_avg": latency,
    }


def test_phase4_must_beat_true_best_baseline_not_only_safe_router():
    baseline = {
        "case_count": 105,
        "summary": {
            "bm25_baseline": metrics(0.74, 0.79, 0.97, 0.65),
            "bm25_safe_router": metrics(0.68, 0.72, 0.85, 0.56),
        },
    }
    phase4 = {
        "summary": {
            "bm25_safe_router": metrics(0.68, 0.72, 0.85, 0.56),
            "graph_candidate": metrics(0.73, 0.78, 0.92, 0.58),
        }
    }
    report = compare_reports(baseline, phase4)
    assert report["true_baseline"] == "bm25_baseline"
    assert report["best_phase4_candidate"] == "graph_candidate"
    assert report["phase4_beats_true_baseline"] is False
    assert report["decision"] == "keep_bm25_baseline"

