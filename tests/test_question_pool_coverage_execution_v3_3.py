import hashlib
import json
from pathlib import Path

import pytest

from tools.data import question_pool_coverage_execution_v3_3 as coverage
from tools.data.question_pool_source_rebind import verify_manifest


def test_v33_uses_longer_bounded_timeout_and_new_revision():
    assert coverage.REQUEST_TIMEOUT_SECONDS == 300
    assert coverage.REVISION == "question-pool-coverage-execution-v3.3-timeout-resume"


def test_resume_execution_passes_300_second_timeout_to_sender_and_restores_v32(monkeypatch, tmp_path):
    folder = tmp_path / "raw"
    folder.mkdir()
    (folder / "attempt.request.json").write_text(
        json.dumps({"model": coverage.MODEL, "prompt": "exact prompt"}), encoding="utf-8"
    )
    seen = {}

    def fake_post(_folder, _prompt, _name, *, model=coverage.MODEL, timeout_seconds):
        seen["timeout"] = timeout_seconds
        return {"ok": False, "model": model, "error": "TimeoutError", "detail": "simulated"}

    def fake_run(*_args, **_kwargs):
        return coverage.v32.coverage_safe_sender(folder)("exact prompt", "attempt")

    monkeypatch.setattr(coverage.v32, "_post_router", fake_post)
    monkeypatch.setattr(coverage.v32, "run", fake_run)
    before = coverage.v32.REQUEST_TIMEOUT_SECONDS

    coverage._run_v32_with_resume_timeout(Path.cwd(), tmp_path, tmp_path, execute=True)

    assert seen["timeout"] == 300
    assert coverage.v32.REQUEST_TIMEOUT_SECONDS == before


def test_resume_partition_carries_only_verified_successes_and_retains_failed_attempt():
    packets = [{"id": f"p{i}"} for i in range(5)]
    attempts = [
        {"packet_id": "p0", "identity_valid": True, "validation_errors": []},
        {"packet_id": "p1", "identity_valid": True, "validation_errors": []},
        {
            "packet_id": "p2",
            "identity_valid": None,
            "identity_status": "unverified",
            "provider_error": "TimeoutError",
            "wire_sha256": None,
            "validation_errors": ["provider_identity_unverified:TimeoutError"],
        },
    ]

    carried, failed, pending = coverage.partition_resume_attempts(packets, attempts)

    assert [a["packet_id"] for a in carried] == ["p0", "p1"]
    assert [a["packet_id"] for a in failed] == ["p2"]
    assert [p["id"] for p in pending] == ["p2", "p3", "p4"]


def test_resume_partition_fails_closed_on_unverified_or_duplicate_attempts():
    packets = [{"id": "p0"}, {"id": "p1"}]
    with pytest.raises(ValueError, match="resume_failure_not_retryable"):
        coverage.partition_resume_attempts(
            packets,
            [
                {"packet_id": "p0", "identity_valid": None, "identity_status": "unverified", "provider_error": "TimeoutError", "wire_sha256": None, "validation_errors": ["provider_identity_unverified:TimeoutError"]},
                {"packet_id": "p1", "identity_valid": False, "identity_status": "mismatch", "provider_error": "provider_model_identity_mismatch", "wire_sha256": "wire-hash", "validation_errors": ["provider_model_identity_mismatch"]},
            ],
        )
    with pytest.raises(ValueError, match="resume_duplicate_packet_attempt"):
        coverage.partition_resume_attempts(
            packets,
            [
                {"packet_id": "p0", "identity_valid": True, "validation_errors": []},
                {"packet_id": "p0", "identity_valid": True, "validation_errors": []},
            ],
        )


def test_live_v32_resume_preflight_has_exact_49_pending_packets_and_keeps_raw_immutable(tmp_path):
    root = Path.cwd()
    budget_root = root / "reports/question-pool-semantic-review-v1"
    baseline = budget_root / "coverage-full92-v9-execution-v3_2"
    before = {}
    raw_dir = baseline / "execution/c6674f9a0c7eab99332389b98de78d4e82bcdafa20d70fc4412d693cc7074633/raw"
    for path in raw_dir.glob("*"):
        if path.is_file():
            before[path] = hashlib.sha256(path.read_bytes()).hexdigest()

    preflight = coverage.prepare_resume(root, tmp_path / "resume", budget_root)
    output = tmp_path / "resume"

    assert preflight["packets"] == 102
    assert preflight["carryover_success_count"] == 53
    assert preflight["failed_attempt_count"] == 1
    assert preflight["planned_calls"] == 49
    assert preflight["pending_packet_count"] == 49
    assert preflight["failed_packet_ids"] == ["ND-156-2024::dieu_9::coverage_batch_1"]
    assert preflight["request_timeout_seconds"] == 300
    assert preflight["feasible"] is True

    assert verify_manifest(root, output) == []
    runtime = output / "execution" / coverage.sha(output / "preflight.json")
    state = coverage._read(runtime / "state.json")
    failure_history = coverage._read(output / "failed-attempts.json")
    assert len(state["attempts"]) == 53
    assert len(failure_history) == 1
    assert failure_history[0]["packet_id"] not in {a["packet_id"] for a in state["attempts"]}
    assert coverage._read(output / "pending-packets.json")[0]["id"] == "ND-156-2024::dieu_9::coverage_batch_1"

    for path, expected_hash in before.items():
        assert hashlib.sha256(path.read_bytes()).hexdigest() == expected_hash


def test_resume_budget_drift_rejected_before_execution(tmp_path):
    preflight_path = tmp_path / "preflight.json"
    preflight_path.write_text(json.dumps({"feasible": True}), encoding="utf-8")
    with pytest.raises(RuntimeError, match="STOP_EXPLICIT_EXECUTE_REQUIRED"):
        coverage.v32.authorize_execution(preflight_path, coverage.sha(preflight_path), execute=False)
    with pytest.raises(RuntimeError, match="STOP_PREFLIGHT_HASH_MISMATCH"):
        coverage.v32.authorize_execution(preflight_path, "0" * 64, execute=True)


def test_no_duplicate_retry_is_created_by_resume_partition():
    packets = [{"id": "failed"}, {"id": "never-sent"}]
    attempts = [
        {"packet_id": "failed", "identity_valid": None, "identity_status": "unverified", "provider_error": "TimeoutError", "wire_sha256": None, "validation_errors": ["provider_identity_unverified:TimeoutError"]},
    ]
    _, failures, pending = coverage.partition_resume_attempts(packets, attempts)
    assert len(failures) == 1
    assert [p["id"] for p in pending] == ["failed", "never-sent"]
