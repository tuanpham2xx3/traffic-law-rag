import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from traffic_eval.gates.bm25_location_locked_canary_gate import default_canary_config
from traffic_eval.gates.bm25_location_locked_canary_observation_gate import (
    DECISION_BLOCKED,
    DECISION_INCOMPLETE,
    DECISION_PASS,
    DECISION_ROLLBACK,
    PHASE19_LIVE_CAPTURE_SOURCE,
    PHASE19_LIVE_SCHEMA_VERSION,
    PHASE19_ROLLBACK_SCHEMA_VERSION,
    main,
    metrics,
)
from traffic_rag.runtime.retriever import (
    RETRIEVER_BM25_SAFE_ROUTER,
    RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
)


def _write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(json.dumps(row, ensure_ascii=False) for row in rows) + "\n", encoding="utf-8")


def _readiness(path: Path) -> Path:
    config = default_canary_config()
    _write_json(
        path,
        {
            "decision": "phase16_location_locked_ready_for_controlled_canary",
            "config": config.to_dict(),
            "checks": {"owner_approval_valid": True},
            "scope": {
                "production_default_changed": False,
                "candidate_retriever": RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
                "rollback_retriever": RETRIEVER_BM25_SAFE_ROUTER,
            },
        },
    )
    return path


def _rollback(path: Path) -> Path:
    config = default_canary_config()
    _write_json(
        path,
        {
            "schema_version": PHASE19_ROLLBACK_SCHEMA_VERSION,
            "observation_window_id": "phase19-window",
            "config_fingerprint": config.fingerprint,
            "rollback_retriever": RETRIEVER_BM25_SAFE_ROUTER,
            "candidate_retriever": RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
            "events": [
                {
                    "event_type": "pre_rollback_candidate_probe",
                    "timestamp": "2026-07-06T00:00:00Z",
                    "rollback_test_id": "phase19-rollback",
                    "config_fingerprint": config.fingerprint,
                    "served_retriever": RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
                },
                {
                    "event_type": "kill_switch",
                    "timestamp": "2026-07-06T00:01:00Z",
                    "rollback_test_id": "phase19-rollback",
                    "config_fingerprint": config.fingerprint,
                    "from_variant": RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
                    "to_variant": RETRIEVER_BM25_SAFE_ROUTER,
                    "served_retriever": RETRIEVER_BM25_SAFE_ROUTER,
                    "rollback_success": True,
                    "time_to_rollback_ms": 120,
                    "post_rollback_default": RETRIEVER_BM25_SAFE_ROUTER,
                },
                {
                    "event_type": "candidate_disabled",
                    "timestamp": "2026-07-06T00:02:00Z",
                    "rollback_test_id": "phase19-rollback",
                    "config_fingerprint": config.fingerprint,
                    "from_variant": RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
                    "to_variant": RETRIEVER_BM25_SAFE_ROUTER,
                    "served_retriever": RETRIEVER_BM25_SAFE_ROUTER,
                    "rollback_success": True,
                    "time_to_rollback_ms": 95,
                    "post_rollback_default": RETRIEVER_BM25_SAFE_ROUTER,
                },
            ],
        },
    )
    return path


def _stamp(index: int, total: int, *, span_minutes: float = 30.0) -> str:
    start = datetime(2026, 7, 6, tzinfo=timezone.utc)
    offset = span_minutes * index / max(1, total - 1)
    return (start + timedelta(minutes=offset)).isoformat().replace("+00:00", "Z")


def _live_rows(
    *,
    candidates: int = 5,
    controls: int = 95,
    bad_candidate_retriever: bool = False,
    span_minutes: float = 30.0,
) -> list[dict]:
    config = default_canary_config()
    rows = []
    total = candidates + controls
    for index in range(candidates):
        rows.append(
            {
                "schema_version": PHASE19_LIVE_SCHEMA_VERSION,
                "capture_source": PHASE19_LIVE_CAPTURE_SOURCE,
                "observation_window_id": "phase19-window",
                "request_id": f"candidate-{index}",
                "case_id": f"candidate-{index}",
                "query_type": "exact_citation_lookup" if index % 2 == 0 else "validity_lookup",
                "query_hash": f"{index:064x}",
                "served_variant": "candidate",
                "served_retriever": RETRIEVER_BM25_SAFE_ROUTER if bad_candidate_retriever else RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
                "canary_enabled": True,
                "candidate_percentage": 5.0,
                "bucket": index,
                "assignment_reason": "canary_bucket_candidate",
                "subject_sha256": f"{index + 1:064x}",
                "config_fingerprint": config.fingerprint,
                "timestamp": _stamp(index, total, span_minutes=span_minutes),
                "eligible": True,
                "ok": True,
                "answered": True,
                "latency_ms": 100.0,
                "candidate_latency_ms": 100.0,
                "control_latency_ms": 100.0,
                "top1_chunk_id_hash": f"{index + 3000:064x}",
                "topk_chunk_id_hashes": [f"{index + 4000:064x}"],
                "validity_ok": True,
                "answer_hygiene_ok": True,
                "fallback_used": False,
                "rollback_route": RETRIEVER_BM25_SAFE_ROUTER,
                "source_verification_passed": True,
                "unsafe_or_wrong_count": 0,
                "unsupported_claim_count": 0,
                "unverified_required_claim_count": 0,
                "citation_outside_context_count": 0,
                "forbidden_claim_count": 0,
                "stale_cache_served_count": 0,
                "secret_or_trace_leak_count": 0,
                "exact_citation_ok": True,
                "pass_to_fail_regression": False,
                "validity_regression": False,
                "location_lock": {"applied": True, "ambiguous": False, "level": 4},
            }
        )
    for index in range(controls):
        absolute = candidates + index
        rows.append(
            {
                "schema_version": PHASE19_LIVE_SCHEMA_VERSION,
                "capture_source": PHASE19_LIVE_CAPTURE_SOURCE,
                "observation_window_id": "phase19-window",
                "request_id": f"control-{index}",
                "case_id": f"control-{index}",
                "query_type": "legal_citation_lookup",
                "query_hash": f"{index + 1000:064x}",
                "served_variant": "control",
                "served_retriever": RETRIEVER_BM25_SAFE_ROUTER,
                "canary_enabled": True,
                "candidate_percentage": 5.0,
                "bucket": 500 + index,
                "assignment_reason": "canary_bucket_control",
                "subject_sha256": f"{index + 2000:064x}",
                "config_fingerprint": config.fingerprint,
                "timestamp": _stamp(absolute, total, span_minutes=span_minutes),
                "eligible": True,
                "ok": True,
                "answered": True,
                "latency_ms": 100.0,
                "top1_chunk_id_hash": f"{index + 5000:064x}",
                "topk_chunk_id_hashes": [f"{index + 6000:064x}"],
                "validity_ok": True,
                "answer_hygiene_ok": True,
                "fallback_used": False,
                "rollback_route": RETRIEVER_BM25_SAFE_ROUTER,
                "source_verification_passed": True,
                "unsafe_or_wrong_count": 0,
                "unsupported_claim_count": 0,
                "unverified_required_claim_count": 0,
                "citation_outside_context_count": 0,
                "forbidden_claim_count": 0,
                "stale_cache_served_count": 0,
                "secret_or_trace_leak_count": 0,
            }
        )
    return rows


def _base_args(tmp_path: Path, out_dir: Path) -> list[str]:
    readiness = _readiness(tmp_path / "readiness.json")
    comparison = tmp_path / "comparison.jsonl"
    _write_jsonl(comparison, [])
    return ["--out-dir", str(out_dir), "--readiness-report", str(readiness), "--comparison-rows", str(comparison)]


def test_phase18_observation_is_incomplete_without_live_canary_log(tmp_path):
    out_dir = tmp_path / "observation"

    assert main([*_base_args(tmp_path, out_dir), "--ci"]) == 1

    report = json.loads((out_dir / "report.json").read_text(encoding="utf-8"))
    assert report["decision"] == DECISION_INCOMPLETE
    assert report["observation_mode"] == "replay_controlled"
    assert report["default_promotion_evidence"] is False
    assert report["checks"]["live_observation_log_present"] is False


def test_phase18_observation_passes_with_sanitized_live_5_percent_window(tmp_path):
    out_dir = tmp_path / "observation"
    live = tmp_path / "live.jsonl"
    rollback = _rollback(tmp_path / "rollback.json")
    _write_jsonl(live, _live_rows(candidates=5, controls=95))

    assert (
        main(
            [
                *_base_args(tmp_path, out_dir),
                "--observation-log",
                str(live),
                "--rollback-log",
                str(rollback),
                "--minimum-candidate-eligible-requests",
                "5",
                "--minimum-control-eligible-requests",
                "95",
                "--observation-minutes",
                "30",
                "--ci",
            ]
        )
        == 0
    )

    report = json.loads((out_dir / "report.json").read_text(encoding="utf-8"))
    assert report["decision"] == DECISION_PASS
    assert report["live_canary_started"] is True
    assert report["scope"]["production_default_changed"] is False
    assert report["metrics"]["actual_candidate_percent"] == 5.0


def test_phase18_observation_rejects_shadow_rows_counted_as_candidate(tmp_path):
    out_dir = tmp_path / "observation"
    live = tmp_path / "live.jsonl"
    rollback = _rollback(tmp_path / "rollback.json")
    _write_jsonl(live, _live_rows(candidates=1, controls=19, bad_candidate_retriever=True))

    assert (
        main(
            [
                *_base_args(tmp_path, out_dir),
                "--observation-log",
                str(live),
                "--rollback-log",
                str(rollback),
                "--minimum-candidate-eligible-requests",
                "1",
                "--minimum-control-eligible-requests",
                "19",
                "--observation-minutes",
                "30",
                "--ci",
            ]
        )
        == 1
    )

    report = json.loads((out_dir / "report.json").read_text(encoding="utf-8"))
    assert report["decision"] == DECISION_BLOCKED
    assert report["checks"]["candidate_rows_served_candidate"] is False


def test_phase18_observation_enforces_candidate_volume_and_window(tmp_path):
    out_dir = tmp_path / "observation"
    live = tmp_path / "live.jsonl"
    rollback = _rollback(tmp_path / "rollback.json")
    _write_jsonl(live, _live_rows(candidates=1, controls=19, span_minutes=10.0))

    assert (
        main(
            [
                *_base_args(tmp_path, out_dir),
                "--observation-log",
                str(live),
                "--rollback-log",
                str(rollback),
                "--minimum-candidate-eligible-requests",
                "5",
                "--minimum-control-eligible-requests",
                "19",
                "--observation-minutes",
                "10",
            ]
        )
        == 0
    )

    report = json.loads((out_dir / "report.json").read_text(encoding="utf-8"))
    assert report["decision"] == DECISION_INCOMPLETE
    assert report["checks"]["minimum_candidate_eligible_requests_met"] is False
    assert report["checks"]["observation_window_complete"] is False


def test_phase19_empty_live_log_does_not_fall_back_to_replay_pass(tmp_path):
    out_dir = tmp_path / "observation"
    live = tmp_path / "live.jsonl"
    live.write_text("", encoding="utf-8")
    rollback = _rollback(tmp_path / "rollback.json")

    assert (
        main(
            [
                *_base_args(tmp_path, out_dir),
                "--observation-log",
                str(live),
                "--rollback-log",
                str(rollback),
                "--minimum-candidate-eligible-requests",
                "1",
                "--minimum-control-eligible-requests",
                "1",
                "--minimum-observation-minutes",
                "1",
                "--ci",
            ]
        )
        == 1
    )

    report = json.loads((out_dir / "report.json").read_text(encoding="utf-8"))
    assert report["decision"] == DECISION_INCOMPLETE
    assert report["observation_mode"] == "live_sanitized_empty"
    assert report["checks"]["live_observation_log_present"] is False


def test_phase19_live_timestamp_cannot_be_faked_by_cli_override(tmp_path):
    out_dir = tmp_path / "observation"
    live = tmp_path / "live.jsonl"
    rollback = _rollback(tmp_path / "rollback.json")
    rows = _live_rows(candidates=1, controls=19)
    for row in rows:
        row.pop("timestamp")
    _write_jsonl(live, rows)

    assert (
        main(
            [
                *_base_args(tmp_path, out_dir),
                "--observation-log",
                str(live),
                "--rollback-log",
                str(rollback),
                "--minimum-candidate-eligible-requests",
                "1",
                "--minimum-control-eligible-requests",
                "19",
                "--observation-minutes",
                "30",
                "--ci",
            ]
        )
        == 1
    )

    report = json.loads((out_dir / "report.json").read_text(encoding="utf-8"))
    assert report["decision"] == DECISION_BLOCKED
    assert report["checks"]["live_schema_valid"] is False
    assert report["checks"]["observation_window_complete"] is False


def test_phase19_missing_live_config_fingerprint_blocks(tmp_path):
    out_dir = tmp_path / "observation"
    live = tmp_path / "live.jsonl"
    rollback = _rollback(tmp_path / "rollback.json")
    rows = _live_rows(candidates=1, controls=19)
    rows[0].pop("config_fingerprint")
    _write_jsonl(live, rows)

    assert (
        main(
            [
                *_base_args(tmp_path, out_dir),
                "--observation-log",
                str(live),
                "--rollback-log",
                str(rollback),
                "--minimum-candidate-eligible-requests",
                "1",
                "--minimum-control-eligible-requests",
                "19",
                "--minimum-eligible-requests",
                "20",
                "--ci",
            ]
        )
        == 1
    )

    report = json.loads((out_dir / "report.json").read_text(encoding="utf-8"))
    assert report["decision"] == DECISION_BLOCKED
    assert report["checks"]["config_fingerprint_matches"] is False


def test_phase18_redaction_scan_catches_camel_case_raw_fields(tmp_path):
    out_dir = tmp_path / "observation"
    live = tmp_path / "live.jsonl"
    rollback = _rollback(tmp_path / "rollback.json")
    rows = _live_rows(candidates=1, controls=19)
    rows[0]["providerPayload"] = {"rawAnswer": "unsafe"}
    _write_jsonl(live, rows)

    assert (
        main(
            [
                *_base_args(tmp_path, out_dir),
                "--observation-log",
                str(live),
                "--rollback-log",
                str(rollback),
                "--minimum-candidate-eligible-requests",
                "1",
                "--minimum-control-eligible-requests",
                "19",
                "--observation-minutes",
                "30",
                "--ci",
            ]
        )
        == 1
    )

    report = json.loads((out_dir / "report.json").read_text(encoding="utf-8"))
    assert report["decision"] == DECISION_BLOCKED
    assert report["checks"]["redaction_scan_pass"] is False
    assert any(row["key"] == "providerPayload" for row in report["redaction_scan"]["failures"])


def test_phase19_boolean_only_rollback_evidence_is_rejected(tmp_path):
    out_dir = tmp_path / "observation"
    live = tmp_path / "live.jsonl"
    rollback = tmp_path / "rollback.json"
    _write_jsonl(live, _live_rows(candidates=1, controls=19))
    _write_json(
        rollback,
        {
            "kill_switch_verified": True,
            "candidate_disabled_verified": True,
            "rollback_retriever": RETRIEVER_BM25_SAFE_ROUTER,
            "candidate_retriever": RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
        },
    )

    assert (
        main(
            [
                *_base_args(tmp_path, out_dir),
                "--observation-log",
                str(live),
                "--rollback-log",
                str(rollback),
                "--minimum-candidate-eligible-requests",
                "1",
                "--minimum-control-eligible-requests",
                "19",
                "--minimum-eligible-requests",
                "20",
                "--ci",
            ]
        )
        == 1
    )

    report = json.loads((out_dir / "report.json").read_text(encoding="utf-8"))
    assert report["decision"] == DECISION_ROLLBACK
    assert report["checks"]["live_rollback_log_pass"] is False


def test_phase18_source_verification_does_not_default_pass_without_candidate_answers():
    result = metrics([], target_percent=5.0, observation_minutes=30.0)

    assert result["source_verification_pass_rate"] == 0.0
