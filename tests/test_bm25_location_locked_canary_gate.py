import json
from pathlib import Path

from traffic_eval.gates.bm25_location_locked_canary_gate import (
    DECISION_BLOCKED,
    DECISION_KEEP_SHADOW,
    DECISION_READY,
    DECISION_ROLLBACK_REQUIRED,
    default_canary_config,
    main,
    rollback_rehearsal,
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


def _fixtures(tmp_path: Path, *, warm_p99_ratio: float = 1.06, denominator: float = 100.0, forbidden_key: bool = False) -> dict[str, Path]:
    root = tmp_path / "fixtures"
    shadow_report = root / "shadow" / "report.json"
    shadow_runs = root / "shadow" / "runs.jsonl"
    answer_report = root / "answer" / "report.json"
    ablation_report = root / "ablation" / "report.json"
    shadow = {
        "decision": "bm25_validity_shadow_keep_shadow",
        "scope": {"candidate_retriever": RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE},
        "checks": {
            "candidate_is_requested_variant": True,
            "control_served_in_shadow": True,
            "exact_no_wrong_top1": True,
            "owner_approval_present": False,
        },
        "metrics": {
            "control_recall_at_10": 0.8288288288288288,
            "candidate_recall_at_10": 0.972972972972973,
            "candidate_by_type": {
                "exact_citation_lookup": {"recall_at_10": 1.0},
                "validity_lookup": {"recall_at_10": 0.9705882352941176},
            },
            "control_by_type": {"validity_lookup": {"recall_at_10": 0.8823529411764706}},
            "wrong_top1_exact_citation_count": 0,
            "pass_to_fail_regression_count": 0,
            "validity_regression_count": 0,
            "source_verification_pass_rate": 1.0,
            "control_warm_latency_ms": {"p95": denominator, "p99": denominator},
            "candidate_warm_p95_control_ratio": 0.99,
            "candidate_warm_p99_control_ratio": warm_p99_ratio,
        },
    }
    answer = {
        "decision": "candidate_answer_hygiene_pass",
        "scope": {"forced_gate_retriever": RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE},
        "checks": {"candidate_route_forced_in_gate": True, "raw_query_not_in_artifacts": True},
    }
    if forbidden_key:
        answer["trace"] = {"provider_payload": {"unsafe": True}}
    ablation = {
        "metrics": {
            RETRIEVER_BM25_SAFE_ROUTER: {
                "recall_at_10": 0.8288288288288288,
                "wrong_top1_exact_citation_count": 78,
                "by_type": {
                    "exact_citation_lookup": {"recall_at_10": 0.8148148148148148},
                    "validity_lookup": {"recall_at_10": 0.8823529411764706},
                },
            },
            RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE: {
                "recall_at_10": 0.972972972972973,
                "wrong_top1_exact_citation_count": 0,
                "pass_to_fail_regression_count": 0,
                "validity_regression_count": 0,
                "source_verification_proxy": 0.972972972972973,
                "warm_latency_p99_control_ratio": 1.178,
                "warm_latency_ms": {"p95": 99.49, "p99": 141.36},
                "by_type": {
                    "exact_citation_lookup": {"recall_at_10": 1.0},
                    "validity_lookup": {"recall_at_10": 0.9705882352941176},
                },
            },
        }
    }
    runs = [
        {
            "case_id": "exact-1",
            "type": "exact_citation_lookup",
            "query_sha256": "a" * 64,
            "served_retriever": RETRIEVER_BM25_SAFE_ROUTER,
            "candidate_retriever": RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
            "control_rank": 4,
            "candidate_rank": 1,
            "control_passed_at_10": True,
            "candidate_passed_at_10": True,
            "pass_to_fail_regression": False,
            "validity_regression": False,
            "candidate_wrong_top1_exact_citation": False,
            "control_latency_ms": 20.0,
            "candidate_latency_ms": 1.0,
            "candidate_top1_chunk_id": "ND-168-2024::dieu_32::khoan_1::diem_b::0583",
            "candidate_filters": {"location_lock": {"applied": True, "level": 4}},
        }
    ]
    _write_json(shadow_report, shadow)
    _write_json(answer_report, answer)
    _write_json(ablation_report, ablation)
    _write_jsonl(shadow_runs, runs)
    return {
        "shadow_report": shadow_report,
        "shadow_runs": shadow_runs,
        "answer_report": answer_report,
        "ablation_report": ablation_report,
    }


def _args(paths: dict[str, Path], out_dir: Path) -> list[str]:
    return [
        "--out-dir",
        str(out_dir),
        "--shadow-report",
        str(paths["shadow_report"]),
        "--shadow-runs",
        str(paths["shadow_runs"]),
        "--answer-hygiene-report",
        str(paths["answer_report"]),
        "--ablation-report",
        str(paths["ablation_report"]),
    ]


def _owner_approval(path: Path) -> Path:
    config = default_canary_config()
    approval = {
        "candidate": RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
        "approval_type": "canary_only",
        "max_traffic_percent": 5.0,
        "observation_minutes": 30,
        "minimum_eligible_requests": 100,
        "rollback_retriever": RETRIEVER_BM25_SAFE_ROUTER,
        "rollback_owner": "retrieval-owner",
        "owner_id": "runtime-owner",
        "phase15_artifact_commit": "21c3d54",
        "canary_config_fingerprint": config.fingerprint,
    }
    _write_json(path, approval)
    return path


def test_phase16_canary_gate_keeps_shadow_without_owner_approval(tmp_path):
    paths = _fixtures(tmp_path)
    out_dir = tmp_path / "canary"

    assert main([*_args(paths, out_dir), "--ci"]) == 0

    report = json.loads((out_dir / "report.json").read_text(encoding="utf-8"))
    assert report["decision"] == DECISION_KEEP_SHADOW
    assert report["scope"]["production_default_changed"] is False
    assert report["checks"]["owner_approval_valid"] is False
    for name in (
        "canary_summary.md",
        "canary_metrics.json",
        "candidate_vs_control.jsonl",
        "regressions.jsonl",
        "latency.json",
        "rollback_check.json",
        "redaction_scan.json",
        "owner_approval.json",
        "canary_config.json",
        "report.json",
    ):
        assert (out_dir / name).exists()
    rows = [json.loads(line) for line in (out_dir / "candidate_vs_control.jsonl").read_text(encoding="utf-8").splitlines()]
    assert rows
    assert "query" not in rows[0]


def test_phase16_canary_gate_ready_with_valid_owner_approval(tmp_path):
    paths = _fixtures(tmp_path)
    out_dir = tmp_path / "canary"
    approval = _owner_approval(tmp_path / "approval.json")

    assert main([*_args(paths, out_dir), "--owner-approval", str(approval), "--ci"]) == 0

    report = json.loads((out_dir / "report.json").read_text(encoding="utf-8"))
    assert report["decision"] == DECISION_READY
    assert report["owner_approval"]["valid"] is True
    assert report["checks"]["production_candidate_not_promoted"] is True


def test_phase16_canary_gate_rejects_generic_owner_approval(tmp_path):
    paths = _fixtures(tmp_path)
    out_dir = tmp_path / "canary"
    approval = json.loads(_owner_approval(tmp_path / "approval.json").read_text(encoding="utf-8"))
    approval["runtime_default_candidate"] = True
    _write_json(tmp_path / "approval.json", approval)

    assert main([*_args(paths, out_dir), "--owner-approval", str(tmp_path / "approval.json"), "--ci"]) == 1

    report = json.loads((out_dir / "report.json").read_text(encoding="utf-8"))
    assert report["decision"] == DECISION_BLOCKED
    assert report["owner_approval"]["reason"] == "unknown_fields"


def test_phase16_canary_gate_blocks_for_recursive_redaction_failure(tmp_path):
    paths = _fixtures(tmp_path, forbidden_key=True)
    out_dir = tmp_path / "canary"

    assert main([*_args(paths, out_dir), "--ci"]) == 1

    report = json.loads((out_dir / "report.json").read_text(encoding="utf-8"))
    assert report["decision"] == DECISION_BLOCKED
    assert report["checks"]["source_artifact_redaction_pass"] is False
    assert report["redaction_scan"]["failures"][0]["key"] == "provider_payload"


def test_phase16_canary_gate_blocks_latency_regression(tmp_path):
    paths = _fixtures(tmp_path, warm_p99_ratio=1.6)
    out_dir = tmp_path / "canary"

    assert main([*_args(paths, out_dir), "--ci"]) == 1

    report = json.loads((out_dir / "report.json").read_text(encoding="utf-8"))
    assert report["decision"] == DECISION_BLOCKED
    assert report["checks"]["shadow_warm_p99_ratio_gate"] is False


def test_phase16_canary_gate_blocks_zero_control_latency_denominator(tmp_path):
    paths = _fixtures(tmp_path, denominator=0.0)
    out_dir = tmp_path / "canary"

    assert main([*_args(paths, out_dir), "--ci"]) == 1

    report = json.loads((out_dir / "report.json").read_text(encoding="utf-8"))
    assert report["decision"] == DECISION_BLOCKED
    assert report["checks"]["shadow_latency_denominators_present"] is False


def test_phase16_canary_rollback_rehearsal_routes_to_safe_router():
    rehearsal = rollback_rehearsal(default_canary_config())

    assert rehearsal["passed"] is True
    assert rehearsal["before"]["served_retriever"] == RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE
    assert rehearsal["after_kill_switch"]["served_retriever"] == RETRIEVER_BM25_SAFE_ROUTER
    assert rehearsal["after_candidate_disabled"]["served_retriever"] == RETRIEVER_BM25_SAFE_ROUTER


def test_phase16_canary_gate_blocks_when_candidate_cannot_be_served(tmp_path):
    paths = _fixtures(tmp_path)
    out_dir = tmp_path / "canary"

    assert main([*_args(paths, out_dir), "--candidate-disabled", "--ci"]) == 1

    report = json.loads((out_dir / "report.json").read_text(encoding="utf-8"))
    assert report["decision"] == DECISION_ROLLBACK_REQUIRED
    assert report["checks"]["rollback_rehearsal_pass"] is False
