import hashlib
import json
from pathlib import Path

from traffic_eval.gates import rf3_canary_package_gate as gate
from traffic_rag.runtime.framework_canary import (
    CAPTURE_MODE_LOCAL_REHEARSAL,
    FrameworkScenarioCanaryConfig,
    assign_framework_canary_request,
    build_observation_row,
    build_router_access_row,
    rollback_rehearsal,
)


SCENARIO_QUERY = "Tôi đi xe máy rẽ phải khi đèn đỏ nhưng không bật xi nhan thì bị phạt thế nào?"


def _write_json(path: Path, payload: dict) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path


def _write_jsonl(path: Path, rows: list[dict]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")
    return path


def _candidate_subject(config: FrameworkScenarioCanaryConfig) -> str:
    for index in range(20_000):
        subject = f"subject-{index}"
        assignment = assign_framework_canary_request(
            query=SCENARIO_QUERY,
            request_id=f"scenario-{index}",
            subject_id=subject,
            config=config,
        )
        if assignment.candidate_assigned:
            return subject
    raise AssertionError("no candidate bucket found")


def _approval(config: FrameworkScenarioCanaryConfig, **overrides) -> dict:
    payload = {
        "campaign": "RF3",
        "candidate_route": "framework_scenario_candidate",
        "approval_type": "canary_only",
        "decision_requested": "ready_for_controlled_canary",
        "approved_by": "owner",
        "owner_id": "runtime-owner",
        "rollback_owner": "retrieval-owner",
        "approved_at": "2026-07-08T09:00:00+07:00",
        "approval_scope": [
            "bounded_controlled_canary_preparation",
            "observability",
            "kill_switch",
            "rollback_rehearsal",
        ],
        "explicit_non_approval": [
            "production_default_promotion",
            "unbounded_live_rollout",
            "langgraph_enablement",
            "graphiti_enablement",
        ],
        "canary_config_fingerprint": config.fingerprint,
        "notes": "Owner approves preparing the controlled canary package only.",
    }
    payload.update(overrides)
    return payload


def _fixtures(tmp_path: Path, *, owner_override: dict | None = None, dirty_observation: bool = False) -> dict[str, Path]:
    config = FrameworkScenarioCanaryConfig(canary_enabled=True, percent=5.0, log_dir="data/laws/eval/rf3/canary_capture")
    rf2_source = _write_json(tmp_path / "rf2" / "decision" / "report.json", {"campaign": "rf2_decision_gate", "decision": "prepare_canary_package"})
    rf2_sha = hashlib.sha256(rf2_source.read_bytes()).hexdigest()
    rf2_freeze = _write_json(
        tmp_path / "rf3" / "freeze" / "rf2_artifact_manifest.json",
        {"campaign": "RF3", "artifacts": [{"path": str(rf2_source), "exists": True, "sha256": rf2_sha}]},
    )
    rf2_decision = _write_json(tmp_path / "rf3" / "freeze" / "rf2_decision_snapshot.json", {"decision": "prepare_canary_package"})
    route_baseline = _write_json(
        tmp_path / "rf3" / "freeze" / "route_baseline.json",
        {
            "production_default": "bm25_safe_router",
            "rollback_route": "bm25_safe_router",
            "exact_validity_candidate": "bm25_validity_location_locked_candidate",
            "scenario_candidate": "framework_scenario_candidate",
            "rf2_decision": "prepare_canary_package",
            "live_canary_started": False,
            "production_default_changed": False,
        },
    )
    approval = _approval(config, **(owner_override or {}))
    owner_path = _write_json(tmp_path / "rf3" / "owner_approval" / "framework_scenario_canary_owner_approval.json", approval)
    config_path = _write_json(tmp_path / "rf3" / "canary_capture" / "canary_config.json", config.to_dict())
    scenario = assign_framework_canary_request(
        query=SCENARIO_QUERY,
        request_id="scenario",
        subject_id=_candidate_subject(config),
        config=config,
    )
    exact = assign_framework_canary_request(
        query="diem b khoan 1 Dieu 32 Nghi dinh 168 quy dinh gi",
        request_id="exact",
        subject_id="exact-subject",
        config=config,
    )
    validity = assign_framework_canary_request(
        query="Dieu 99 Nghi dinh 168 con hieu luc khong?",
        request_id="validity",
        subject_id="validity-subject",
        config=config,
    )
    ambiguous = assign_framework_canary_request(
        query="Phạt sao?",
        request_id="ambiguous",
        subject_id="ambiguous-subject",
        config=config,
    )
    assignments = [scenario, exact, validity, ambiguous]
    observations = [
        build_observation_row(
            assignment,
            latency_ms=42.0,
            issue_count=2 if assignment.request_id == "scenario" else 0,
            supported_issue_count=2 if assignment.request_id == "scenario" else 0,
        )
        for assignment in assignments
    ]
    if dirty_observation:
        observations[0]["providerPayload"] = {"rawQuery": "secret"}
    routers = [build_router_access_row(assignment) for assignment in assignments]
    observation_path = _write_jsonl(tmp_path / "rf3" / "canary_capture" / "observation_log.jsonl", observations)
    router_path = _write_jsonl(tmp_path / "rf3" / "canary_capture" / "router_access_log.jsonl", routers)
    rollback_path = _write_json(tmp_path / "rf3" / "canary_capture" / "rollback_log.json", rollback_rehearsal(config)["log"])
    return {
        "rf2_freeze": rf2_freeze,
        "rf2_decision": rf2_decision,
        "route_baseline": route_baseline,
        "owner_approval": owner_path,
        "canary_config": config_path,
        "observation_log": observation_path,
        "router_access_log": router_path,
        "rollback_log": rollback_path,
    }


def _args(paths: dict[str, Path], out_dir: Path) -> list[str]:
    return [
        "--out-dir",
        str(out_dir),
        "--rf2-freeze",
        str(paths["rf2_freeze"]),
        "--rf2-decision",
        str(paths["rf2_decision"]),
        "--route-baseline",
        str(paths["route_baseline"]),
        "--owner-approval",
        str(paths["owner_approval"]),
        "--canary-config",
        str(paths["canary_config"]),
        "--observation-log",
        str(paths["observation_log"]),
        "--router-access-log",
        str(paths["router_access_log"]),
        "--rollback-log",
        str(paths["rollback_log"]),
    ]


def test_rf3_gate_ready_for_valid_local_rehearsal_package(tmp_path):
    paths = _fixtures(tmp_path)
    out_dir = tmp_path / "decision"

    assert gate.main([*_args(paths, out_dir), "--ci", "--require-ready-for-controlled-canary"]) == 0

    report = json.loads((out_dir / "report.json").read_text(encoding="utf-8"))
    assert report["decision"] == gate.DECISION_READY
    assert report["checks"]["router_access_join_pass"] is True
    assert report["checks"]["live_canary_not_started"] is True
    assert report["metrics"]["route_mismatch_count"] == 0
    for name in (
        "report.json",
        "metrics.json",
        "summary.md",
        "decision.md",
        "failures.jsonl",
        "input_artifacts.json",
        "canary_package_manifest.json",
        "redaction_scan.json",
        "route_audit.jsonl",
        "route_mismatches.jsonl",
        "canary_config.json",
        "rollback_check.json",
    ):
        assert (out_dir / name).exists()
    assert "does not start canary traffic" in (out_dir / "summary.md").read_text(encoding="utf-8")


def test_rf3_gate_blocks_unknown_owner_approval_field(tmp_path):
    paths = _fixtures(tmp_path, owner_override={"runtime_default_candidate": True})
    out_dir = tmp_path / "decision"

    assert gate.main([*_args(paths, out_dir), "--ci"]) == 1

    report = json.loads((out_dir / "report.json").read_text(encoding="utf-8"))
    assert report["decision"] == gate.DECISION_BLOCKED
    assert report["owner_approval"]["reason"] == "unknown_fields"


def test_rf3_gate_blocks_redaction_violation_after_output_scan(tmp_path):
    paths = _fixtures(tmp_path, dirty_observation=True)
    out_dir = tmp_path / "decision"

    assert gate.main([*_args(paths, out_dir), "--ci"]) == 1

    report = json.loads((out_dir / "report.json").read_text(encoding="utf-8"))
    assert report["decision"] == gate.DECISION_BLOCKED
    assert report["checks"]["redaction_scan_pass"] is False


def test_rf3_gate_does_not_treat_empty_logs_as_ready(tmp_path):
    paths = _fixtures(tmp_path)
    _write_jsonl(paths["observation_log"], [])
    _write_jsonl(paths["router_access_log"], [])

    report = gate.build_report(gate.build_parser().parse_args(_args(paths, tmp_path / "decision")))

    assert report["decision"] == gate.DECISION_BLOCKED
    assert report["checks"]["observation_schema_valid"] is False
    assert report["checks"]["router_access_join_pass"] is False
    assert report["scope"]["live_canary_started"] is False


def test_rf3_gate_does_not_treat_missing_config_as_ready(tmp_path):
    paths = _fixtures(tmp_path)
    paths["canary_config"].unlink()

    report = gate.build_report(gate.build_parser().parse_args(_args(paths, tmp_path / "decision")))

    assert report["decision"] == gate.DECISION_BLOCKED
    assert report["checks"]["canary_config_exists"] is False
    assert report["checks"]["canary_config_fingerprint_valid"] is False


def test_rf3_gate_blocks_tampered_canary_config_fingerprint(tmp_path):
    paths = _fixtures(tmp_path)
    config = json.loads(paths["canary_config"].read_text(encoding="utf-8"))
    config["fingerprint"] = "0" * 64
    _write_json(paths["canary_config"], config)

    report = gate.build_report(gate.build_parser().parse_args(_args(paths, tmp_path / "decision")))

    assert report["decision"] == gate.DECISION_BLOCKED
    assert report["checks"]["canary_config_exists"] is True
    assert report["checks"]["canary_config_fingerprint_valid"] is False
