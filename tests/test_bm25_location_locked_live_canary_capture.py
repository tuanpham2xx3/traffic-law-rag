import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from traffic_eval.gates.bm25_location_locked_canary_gate import default_canary_config
from traffic_eval.gates.bm25_location_locked_live_canary_capture import (
    DECISION_INVALID,
    DECISION_OBSERVED,
    DECISION_WAITING,
    main,
)
from traffic_eval.gates.bm25_location_locked_canary_observation_gate import (
    PHASE19_LIVE_CAPTURE_SOURCE,
    PHASE19_LIVE_SCHEMA_VERSION,
    PHASE19_ROLLBACK_SCHEMA_VERSION,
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


def _stamp(index: int, total: int) -> str:
    start = datetime(2026, 7, 6, tzinfo=timezone.utc)
    return (start + timedelta(minutes=30 * index / max(1, total - 1))).isoformat().replace("+00:00", "Z")


def _live_rows(*, candidates: int = 5, controls: int = 95) -> list[dict]:
    config = default_canary_config()
    rows = []
    total = candidates + controls
    for index in range(candidates):
        rows.append(
            {
                "schema_version": PHASE19_LIVE_SCHEMA_VERSION,
                "capture_source": PHASE19_LIVE_CAPTURE_SOURCE,
                "observation_window_id": "phase20-window",
                "request_id": f"candidate-{index}",
                "case_id": f"candidate-{index}",
                "query_type": "exact_citation_lookup" if index % 2 == 0 else "validity_lookup",
                "query_hash": f"{index:064x}",
                "served_variant": "candidate",
                "served_retriever": RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
                "canary_enabled": True,
                "candidate_percentage": 5.0,
                "bucket": index,
                "assignment_reason": "canary_bucket_candidate",
                "subject_sha256": f"{index + 1:064x}",
                "config_fingerprint": config.fingerprint,
                "timestamp": _stamp(index, total),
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
                "observation_window_id": "phase20-window",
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
                "timestamp": _stamp(absolute, total),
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
            }
        )
    return rows


def _router_rows(live_rows: list[dict]) -> list[dict]:
    rows = []
    for row in live_rows:
        rows.append(
            {
                "evidence_source": "live_canary_router_access_log",
                "runtime_answer_observed": True,
                "production_default_retriever": RETRIEVER_BM25_SAFE_ROUTER,
                "rollback_retriever": RETRIEVER_BM25_SAFE_ROUTER,
                "request_id": row["request_id"],
                "observation_window_id": row["observation_window_id"],
                "served_variant": row["served_variant"],
                "served_retriever": row["served_retriever"],
                "subject_sha256": row["subject_sha256"],
                "config_fingerprint": row["config_fingerprint"],
                "bucket": row["bucket"],
                "assignment_reason": row["assignment_reason"],
                "timestamp": row["timestamp"],
            }
        )
    return rows


def _rollback(path: Path) -> Path:
    config = default_canary_config()
    _write_json(
        path,
        {
            "schema_version": PHASE19_ROLLBACK_SCHEMA_VERSION,
            "observation_window_id": "phase20-window",
            "config_fingerprint": config.fingerprint,
            "rollback_retriever": RETRIEVER_BM25_SAFE_ROUTER,
            "candidate_retriever": RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
            "events": [
                {
                    "event_type": "pre_rollback_candidate_probe",
                    "timestamp": "2026-07-06T00:00:00Z",
                    "rollback_test_id": "phase20-rollback",
                    "config_fingerprint": config.fingerprint,
                    "served_retriever": RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
                },
                {
                    "event_type": "kill_switch",
                    "timestamp": "2026-07-06T00:01:00Z",
                    "rollback_test_id": "phase20-rollback",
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
                    "rollback_test_id": "phase20-rollback",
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


def _base_args(tmp_path: Path, out_dir: Path) -> list[str]:
    readiness = _readiness(tmp_path / "readiness.json")
    comparison = tmp_path / "comparison.jsonl"
    _write_jsonl(comparison, [])
    return ["--out-dir", str(out_dir), "--readiness-report", str(readiness), "--comparison-rows", str(comparison)]


def test_phase20_waits_without_live_inputs(tmp_path):
    out_dir = tmp_path / "capture"

    assert main([*_base_args(tmp_path, out_dir), "--ci"]) == 1

    report = json.loads((out_dir / "report.json").read_text(encoding="utf-8"))
    assert report["decision"] == DECISION_WAITING
    assert report["checks"]["live_inputs_present"] is False
    assert report["scope"]["production_default_changed"] is False


def test_phase20_observed_with_live_logs_and_router_access(tmp_path):
    out_dir = tmp_path / "capture"
    live = tmp_path / "live.jsonl"
    router = tmp_path / "router.jsonl"
    rollback = _rollback(tmp_path / "rollback.json")
    rows = _live_rows()
    _write_jsonl(live, rows)
    _write_jsonl(router, _router_rows(rows))

    assert (
        main(
            [
                *_base_args(tmp_path, out_dir),
                "--live-observation-log",
                str(live),
                "--live-rollback-log",
                str(rollback),
                "--router-access-log",
                str(router),
                "--minimum-candidate-eligible-requests",
                "5",
                "--minimum-control-eligible-requests",
                "95",
                "--ci",
            ]
        )
        == 0
    )

    report = json.loads((out_dir / "report.json").read_text(encoding="utf-8"))
    assert report["decision"] == DECISION_OBSERVED
    assert report["checks"]["router_access_join_pass"] is True
    assert report["metrics"]["phase18_decision"] == "phase18_location_locked_canary_observation_pass"


def test_phase20_valid_live_logs_without_router_access_do_not_observe(tmp_path):
    out_dir = tmp_path / "capture"
    live = tmp_path / "live.jsonl"
    rollback = _rollback(tmp_path / "rollback.json")
    _write_jsonl(live, _live_rows())

    assert (
        main(
            [
                *_base_args(tmp_path, out_dir),
                "--live-observation-log",
                str(live),
                "--live-rollback-log",
                str(rollback),
                "--minimum-candidate-eligible-requests",
                "5",
                "--minimum-control-eligible-requests",
                "95",
                "--ci",
            ]
        )
        == 1
    )

    report = json.loads((out_dir / "report.json").read_text(encoding="utf-8"))
    assert report["decision"] == DECISION_WAITING
    assert report["checks"]["router_access_log_present"] is False


def test_phase20_router_mismatch_invalidates_capture(tmp_path):
    out_dir = tmp_path / "capture"
    live = tmp_path / "live.jsonl"
    router = tmp_path / "router.jsonl"
    rollback = _rollback(tmp_path / "rollback.json")
    rows = _live_rows()
    router_rows = _router_rows(rows)
    router_rows[0]["served_retriever"] = RETRIEVER_BM25_SAFE_ROUTER
    _write_jsonl(live, rows)
    _write_jsonl(router, router_rows)

    assert (
        main(
            [
                *_base_args(tmp_path, out_dir),
                "--live-observation-log",
                str(live),
                "--live-rollback-log",
                str(rollback),
                "--router-access-log",
                str(router),
                "--minimum-candidate-eligible-requests",
                "5",
                "--minimum-control-eligible-requests",
                "95",
                "--ci",
            ]
        )
        == 1
    )

    report = json.loads((out_dir / "report.json").read_text(encoding="utf-8"))
    assert report["decision"] == DECISION_INVALID
    assert report["checks"]["router_access_join_pass"] is False


def test_phase20_duplicate_query_hash_invalidates_capture(tmp_path):
    out_dir = tmp_path / "capture"
    live = tmp_path / "live.jsonl"
    router = tmp_path / "router.jsonl"
    rollback = _rollback(tmp_path / "rollback.json")
    rows = _live_rows()
    rows[1]["query_hash"] = rows[0]["query_hash"]
    _write_jsonl(live, rows)
    _write_jsonl(router, _router_rows(rows))

    assert (
        main(
            [
                *_base_args(tmp_path, out_dir),
                "--live-observation-log",
                str(live),
                "--live-rollback-log",
                str(rollback),
                "--router-access-log",
                str(router),
                "--minimum-candidate-eligible-requests",
                "5",
                "--minimum-control-eligible-requests",
                "95",
                "--ci",
            ]
        )
        == 1
    )

    report = json.loads((out_dir / "report.json").read_text(encoding="utf-8"))
    assert report["decision"] == DECISION_INVALID
    assert any(
        failure["reason"] == "duplicate_observation_query_sha256"
        for failure in report["router_evidence"]["failures"]
    )
