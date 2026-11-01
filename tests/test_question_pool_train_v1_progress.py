from datetime import datetime, timedelta, timezone

from tools.data.question_pool_train_v1_progress import compute_progress


def rows_with_states(count, state):
    return [{"source_unit_id": f"id-{i}", "state": state} for i in range(count)]


def test_progress_counts_only_final_dispositions():
    rows = rows_with_states(120, "pending")
    rows[0]["state"] = "verified"
    rows[1]["state"] = "blocked"
    result = compute_progress(rows, [])

    assert result["scope_body_count"] == 120
    assert result["reviewed_body_count"] == 2
    assert result["progress_percent"] == round(200 / 120, 2)
    assert result["checkpoint_status"]["20"] == "not_reached"


def test_checkpoint_20_throughput_under_15_stops_next_batch():
    start = datetime(2026, 11, 1, tzinfo=timezone.utc)
    receipts = [
        {"source_unit_id": f"id-{i}", "review_started_at": start.isoformat(), "reviewed_at": (start + timedelta(minutes=95)).isoformat()}
        for i in range(20)
    ]
    result = compute_progress(rows_with_states(120, "verified"), receipts)

    assert result["throughput_bodies_per_hour"] == 12.63
    assert result["throughput_gate"] == "STOP_NOT_MET_THROUGHPUT"
    assert result["next_batch_allowed"] is False


def test_checkpoint_20_throughput_at_15_or_more_allows_progress():
    start = datetime(2026, 11, 1, tzinfo=timezone.utc)
    receipts = [
        {"source_unit_id": f"id-{i}", "review_started_at": start.isoformat(), "reviewed_at": (start + timedelta(minutes=80)).isoformat()}
        for i in range(20)
    ]
    result = compute_progress(rows_with_states(120, "verified"), receipts)

    assert result["throughput_bodies_per_hour"] == 15.0
    assert result["throughput_gate"] == "PASS_THROUGHPUT"
    assert result["next_batch_allowed"] is True


def test_malformed_or_duplicate_receipt_times_do_not_pass_gate():
    rows = rows_with_states(120, "verified")
    receipts = [{"source_unit_id": f"id-{i}", "review_started_at": "not-a-time", "reviewed_at": "not-a-time"} for i in range(20)]
    result = compute_progress(rows, receipts)
    assert result["throughput_gate"] == "STOP_NOT_MET_INVALID_TIMESTAMPS"
    assert result["next_batch_allowed"] is False

    repeated = [{"source_unit_id": f"id-{i}", "review_started_at": "2026-11-01T00:00:00+00:00", "reviewed_at": "2026-11-01T00:00:00+00:00"} for i in range(20)]
    result = compute_progress(rows, repeated)
    assert result["throughput_gate"] == "STOP_NOT_MET_INVALID_TIMESTAMPS"
