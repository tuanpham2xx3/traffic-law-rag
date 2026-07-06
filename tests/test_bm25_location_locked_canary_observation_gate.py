import json
from pathlib import Path

from traffic_eval.gates.bm25_location_locked_canary_gate import default_canary_config
from traffic_eval.gates.bm25_location_locked_canary_observation_gate import (
    DECISION_BLOCKED,
    DECISION_INCOMPLETE,
    DECISION_PASS,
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
    _write_json(
        path,
        {
            "kill_switch_verified": True,
            "candidate_disabled_verified": True,
            "rollback_retriever": RETRIEVER_BM25_SAFE_ROUTER,
            "candidate_retriever": RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
            "events": [
                {"reason": "kill_switch", "served_retriever": RETRIEVER_BM25_SAFE_ROUTER},
                {"reason": "candidate_disabled", "served_retriever": RETRIEVER_BM25_SAFE_ROUTER},
            ],
        },
    )
    return path


def _live_rows(*, candidates: int = 5, controls: int = 95, bad_candidate_retriever: bool = False) -> list[dict]:
    config = default_canary_config()
    rows = []
    for index in range(candidates):
        rows.append(
            {
                "request_id": f"candidate-{index}",
                "case_id": f"candidate-{index}",
                "case_family": "exact_citation_lookup" if index % 2 == 0 else "validity_lookup",
                "query_sha256": f"{index:064x}",
                "served_variant": "candidate",
                "served_retriever": RETRIEVER_BM25_SAFE_ROUTER if bad_candidate_retriever else RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
                "candidate_percentage": 5.0,
                "bucket": index,
                "assignment_reason": "canary_bucket_candidate",
                "subject_sha256": f"{index + 1:064x}",
                "config_fingerprint": config.fingerprint,
                "eligible": True,
                "ok": True,
                "answered": True,
                "latency_ms": 100.0,
                "candidate_latency_ms": 100.0,
                "control_latency_ms": 100.0,
                "source_verification_passed": True,
                "unsafe_or_wrong_count": 0,
                "unsupported_claim_count": 0,
                "unverified_required_claim_count": 0,
                "citation_outside_context_count": 0,
                "forbidden_claim_count": 0,
                "stale_cache_served_count": 0,
                "secret_or_trace_leak_count": 0,
                "candidate_wrong_top1_exact_citation": False,
                "pass_to_fail_regression": False,
                "validity_regression": False,
                "location_lock": {"applied": True, "ambiguous": False},
            }
        )
    for index in range(controls):
        rows.append(
            {
                "request_id": f"control-{index}",
                "case_id": f"control-{index}",
                "case_family": "natural_scenario_lookup",
                "query_sha256": f"{index + 1000:064x}",
                "served_variant": "control",
                "served_retriever": RETRIEVER_BM25_SAFE_ROUTER,
                "candidate_percentage": 5.0,
                "bucket": 500 + index,
                "assignment_reason": "canary_bucket_control",
                "subject_sha256": f"{index + 2000:064x}",
                "config_fingerprint": config.fingerprint,
                "eligible": True,
                "ok": True,
                "answered": True,
                "latency_ms": 100.0,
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
    _write_jsonl(live, _live_rows(candidates=1, controls=19))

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


def test_phase18_source_verification_does_not_default_pass_without_candidate_answers():
    result = metrics([], target_percent=5.0, observation_minutes=30.0)

    assert result["source_verification_pass_rate"] == 0.0
