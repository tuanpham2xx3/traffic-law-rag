import json
from pathlib import Path

from tools.data.question_pool_train_v1_controller import (
    build_controller,
    load_jsonl,
    summarize_controller,
)


ROOT = Path(__file__).resolve().parents[1]
QUEUE = ROOT / "reports/question-pool-source-universe-reconciliation-v1/train-candidate-review-queue-v1.jsonl"


def test_controller_selects_exact_fast_lane_scope():
    rows = build_controller(load_jsonl(QUEUE))

    assert len(rows) == 120
    assert len({row["source_unit_id"] for row in rows}) == 120
    assert all(row["source_candidate_kind"] == "substantive_body_candidate" for row in rows)
    assert all(row["bounded_silver_match"] is False for row in rows)
    assert all(row["state"] == "pending" for row in rows)
    assert all(row["train_admitted"] is False for row in rows)
    assert all(row["provider_calls"] == 0 for row in rows)


def test_controller_builds_twelve_stable_batches_of_ten():
    source = load_jsonl(QUEUE)
    first = build_controller(source)
    second = build_controller(list(reversed(source)))

    assert first == second
    batches = {}
    for row in first:
        batches.setdefault(row["batch_id"], []).append(row)
    assert list(batches) == [f"fast-lane-{i:03d}" for i in range(1, 13)]
    assert [len(rows) for rows in batches.values()] == [10] * 12
    assert [row["ordinal"] for row in first] == list(range(1, 121))


def test_summary_uses_verified_body_denominator_and_fixed_checkpoints():
    rows = build_controller(load_jsonl(QUEUE))
    summary = summarize_controller(rows)

    assert summary["scope_body_count"] == 120
    assert summary["verified_body_count"] == 0
    assert summary["progress_percent"] == 0.0
    assert summary["batch_size"] == 10
    assert summary["batch_count"] == 12
    assert summary["checkpoint_targets"] == [20, 60, 120]
    assert summary["throughput_gate_after_verified"] == 20
    assert summary["minimum_throughput_bodies_per_hour"] == 15
    assert summary["provider_calls"] == 0
    assert summary["train_ready"] is False


def test_controller_rejects_source_queue_drift():
    source = load_jsonl(QUEUE)
    source[0] = {**source[0], "bounded_silver_match": "false"}

    try:
        build_controller(source)
    except ValueError as exc:
        assert "bounded_silver_match_must_be_boolean" in str(exc)
    else:
        raise AssertionError("string boolean must not enter the fast-lane controller")
