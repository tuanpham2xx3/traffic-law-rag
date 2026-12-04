import json
from pathlib import Path

import pytest

from tools.data import question_pool_coverage_execution_v3_4 as coverage


def test_extracted_disposition_may_have_null_reason_without_editing_raw_receipt():
    root = Path.cwd()
    packet = next(
        item
        for item in coverage._read(coverage.SOURCE_V33 / "packets.json")
        if item["id"] == "ND-236-2026::dieu_17::coverage_batch_1"
    )
    raw_path = coverage.RAW_V33 / "api-369-7a4ffa8ab94c07c5.json"
    before = coverage.sha(raw_path)
    raw = coverage._read(raw_path)

    assert coverage.v32.v2_validation(coverage.v32.projection(packet), raw) == [
        "invalid_body_disposition"
    ]
    assert coverage.validation(coverage.v32.projection(packet), raw) == []
    assert coverage.sha(raw_path) == before
    assert [item["reason"] for item in raw["response"]["body_dispositions"]] == [
        None,
        None,
        None,
    ]


def test_null_reason_is_not_accepted_for_non_extracted_disposition():
    packet = {
        "id": "job_test",
        "canonical_family": "x",
        "bodies": [{"unit_id": "sourcebody:x", "text": "x"}],
        "parent_locators": [],
        "dependency_context": [],
        "dependency_context_complete": True,
        "source_hash": "test",
    }
    raw = {
        "ok": True,
        "model": coverage.MODEL,
        "response": {
            "id": "job_test",
            "source_hash": "test",
            "units": [],
            "body_dispositions": [
                {"source_unit_id": "b1", "status": "uncertain", "reason": None}
            ],
        },
    }

    assert "invalid_body_disposition" in coverage.validation(packet, raw)


def test_v34_preflight_is_bounded_and_resumes_only_remaining_packets(tmp_path):
    preflight = coverage.prepare_resume(Path.cwd(), tmp_path / "v34")

    assert preflight["carryover_success_count"] == 76
    assert preflight["failed_attempt_count"] == 1
    assert preflight["pending_packet_count"] == 26
    assert preflight["planned_calls"] == 26
    assert preflight["pilot_then_remaining"]["remaining_if_root_gate_passes"] == 26
    assert preflight["feasible"] is True
    assert preflight["train_admitted"] is False
