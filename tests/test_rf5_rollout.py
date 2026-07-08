import hashlib
import json
from dataclasses import replace
from pathlib import Path

from traffic_eval.gates import rf5_default_promotion_readiness_gate as decision_gate
from traffic_eval.gates import rf5_default_readiness_regression_gate as regression_gate
from traffic_eval.gates import rf5_rollout_observation_gate as observation_gate
from traffic_eval.gates import rf5_preflight_gate as preflight_gate
from traffic_rag.config import ConfigError, ProductionConfig
from traffic_rag.runtime.framework_rollout import (
    CAPTURE_MODE_LIVE_RUNTIME,
    FrameworkScenarioRolloutConfig,
    assign_rollout_request,
    build_observation_row,
    build_router_access_row,
    config_from_env,
    default_rollout_config,
    rollback_rehearsal,
    runtime_default_config_guard_pass,
    validate_observation_rows,
    validate_rollback_log,
    validate_router_access_join,
    validate_router_access_rows,
)


SCENARIO_QUERY = "Toi di xe may re phai khi den do nhung khong bat xi nhan thi bi phat the nao?"
EXACT_QUERY = "diem b khoan 1 Dieu 32 Nghi dinh 168 quy dinh gi"
VALIDITY_QUERY = "Dieu 99 Nghi dinh 168 con hieu luc khong?"
AMBIGUOUS_QUERY = "Phat sao?"


def _write_json(path: Path, payload: dict) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return path


def _write_jsonl(path: Path, rows: list[dict]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in rows), encoding="utf-8")
    return path


def _candidate_subject(config: FrameworkScenarioRolloutConfig, *, want_candidate: bool) -> str:
    for index in range(40_000):
        subject = f"subject-{index}"
        assignment = assign_rollout_request(
            query=SCENARIO_QUERY,
            request_id=f"scenario-{index}",
            subject_id=subject,
            config=config,
        )
        if assignment.framework_rollout_eligible and assignment.candidate_assigned is want_candidate:
            return subject
    raise AssertionError("no matching bucket found")


def _config() -> FrameworkScenarioRolloutConfig:
    return FrameworkScenarioRolloutConfig(
        rollout_enabled=True,
        mode="staging",
        stage="stage_2",
        percent=10.0,
        log_dir="data/laws/eval/rf5/live_capture",
        window_id="rf5-test-window",
    )


def _approval(config: FrameworkScenarioRolloutConfig, *, min_candidate: int = 1, min_control: int = 1, **overrides) -> dict:
    payload = {
        "campaign": "RF5",
        "candidate_route": "framework_scenario_candidate",
        "approval_type": "gradual_rollout_default_readiness_only",
        "decision_requested": "gradual_rollout_default_readiness",
        "approved_by": "owner",
        "owner_id": "runtime-owner",
        "rollback_owner": "retrieval-owner",
        "approved_at": "2026-07-08T09:00:00Z",
        "approval_scope": ["bounded_rollout", "live_runtime_capture", "rollback"],
        "explicit_non_approval": [
            "production_default_promotion",
            "unbounded_rollout",
            "langgraph_enablement",
            "graphiti_enablement",
            "removing_bm25_safe_router",
            "changing_rollback_route",
            "automatic_default_promotion",
        ],
        "bounded_exposure": {
            "allowed_subjects": "hashed_only",
            "max_candidate_percent": 10.0,
            "max_total_duration_minutes": 240,
            "stages": [
                {"stage": "stage_1", "candidate_percent": 5.0, "max_duration_minutes": 120, "min_candidate_observations": 1, "min_control_observations": 1},
                {"stage": "stage_2", "candidate_percent": 10.0, "max_duration_minutes": 120, "min_candidate_observations": min_candidate, "min_control_observations": min_control},
            ],
        },
        "rollout_config_fingerprint": config.fingerprint,
        "notes": "RF5 bounded gradual-rollout approval only.",
    }
    payload.update(overrides)
    return payload


def _assignments(config: FrameworkScenarioRolloutConfig):
    candidate_subject = _candidate_subject(config, want_candidate=True)
    control_subject = _candidate_subject(config, want_candidate=False)
    candidate = assign_rollout_request(query=SCENARIO_QUERY, request_id="scenario-candidate", subject_id=candidate_subject, config=config)
    control = assign_rollout_request(query=SCENARIO_QUERY, request_id="scenario-control", subject_id=control_subject, config=config)
    exact = assign_rollout_request(query=EXACT_QUERY, request_id="exact", subject_id="exact-subject", config=config)
    validity = assign_rollout_request(query=VALIDITY_QUERY, request_id="validity", subject_id="validity-subject", config=config)
    ambiguous = assign_rollout_request(query=AMBIGUOUS_QUERY, request_id="ambiguous", subject_id="ambiguous-subject", config=config)
    rollback_before = assign_rollout_request(query=SCENARIO_QUERY, request_id="rf5-rollback-before", subject_id=candidate_subject, config=config)
    rollback_kill = assign_rollout_request(
        query=SCENARIO_QUERY,
        request_id="rf5-rollback-kill",
        subject_id=candidate_subject,
        config=replace(config, kill_switch=True),
        config_fingerprint=config.fingerprint,
    )
    rollback_disabled = assign_rollout_request(
        query=SCENARIO_QUERY,
        request_id="rf5-rollback-disabled",
        subject_id=candidate_subject,
        config=replace(config, candidate_disabled=True),
        config_fingerprint=config.fingerprint,
    )
    return [candidate, control, exact, validity, ambiguous, rollback_before, rollback_kill, rollback_disabled], candidate_subject


def _fixtures(tmp_path: Path, *, dirty_observation: bool = False, min_candidate: int = 1, min_control: int = 1) -> dict[str, Path]:
    config = _config()
    rf4_source = _write_json(tmp_path / "rf4" / "decision" / "decision_report.json", {"campaign": "RF4", "decision": "controlled_canary_observed_pass"})
    rf4_sha = hashlib.sha256(rf4_source.read_bytes()).hexdigest()
    rf4_freeze = _write_json(tmp_path / "rf5" / "freeze" / "rf4_artifact_manifest.json", {"campaign": "RF5", "artifacts": [{"path": str(rf4_source), "exists": True, "sha256": rf4_sha}]})
    rf4_decision = _write_json(tmp_path / "rf5" / "freeze" / "rf4_decision_snapshot.json", {"decision": "controlled_canary_observed_pass"})
    route_baseline = _write_json(
        tmp_path / "rf5" / "freeze" / "route_baseline.json",
        {
            "production_default": "bm25_safe_router",
            "rollback_route": "bm25_safe_router",
            "exact_validity_route": "bm25_validity_location_locked_candidate",
            "scenario_candidate": "framework_scenario_candidate",
            "production_default_changed": False,
        },
    )
    owner = _write_json(tmp_path / "rf5" / "owner_approval" / "rf5_rollout_owner_approval.json", _approval(config, min_candidate=min_candidate, min_control=min_control))
    config_path = _write_json(tmp_path / "rf5" / "rollout_config" / "effective_rollout_config.json", config.to_dict())
    assignments, candidate_subject = _assignments(config)
    observations = [build_observation_row(assignment, latency_ms=42.0, issue_count=1, supported_issue_count=1) for assignment in assignments]
    if dirty_observation:
        observations[0]["providerPayload"] = {"rawQuery": "secret"}
    routers = [build_router_access_row(assignment) for assignment in assignments]
    observation_log = _write_jsonl(tmp_path / "rf5" / "live_capture" / "live_observation_log.jsonl", observations)
    router_log = _write_jsonl(tmp_path / "rf5" / "live_capture" / "router_access_log.jsonl", routers)
    rollback_log = _write_json(tmp_path / "rf5" / "live_capture" / "live_rollback_log.json", rollback_rehearsal(config, subject_id=candidate_subject, query=SCENARIO_QUERY)["log"])
    return {
        "rf4_freeze": rf4_freeze,
        "rf4_decision": rf4_decision,
        "route_baseline": route_baseline,
        "owner_approval": owner,
        "rollout_config": config_path,
        "observation_log": observation_log,
        "router_access_log": router_log,
        "rollback_log": rollback_log,
        "regression_report": _write_json(tmp_path / "rf5" / "regression" / "regression_report.json", {"decision": "rf5_regression_pass", "rf5_regression_pass": True, "full_suite_clean_or_waived": True}),
    }


def _preflight_args(paths: dict[str, Path], out_dir: Path) -> list[str]:
    return [
        "--out-dir", str(out_dir),
        "--rf4-freeze", str(paths["rf4_freeze"]),
        "--rf4-decision", str(paths["rf4_decision"]),
        "--route-baseline", str(paths["route_baseline"]),
        "--owner-approval", str(paths["owner_approval"]),
        "--rollout-config", str(paths["rollout_config"]),
    ]


def _observation_args(paths: dict[str, Path], preflight_out: Path, out_dir: Path) -> list[str]:
    return [
        "--out-dir", str(out_dir),
        "--preflight-report", str(preflight_out / "preflight_report.json"),
        "--observation-log", str(paths["observation_log"]),
        "--router-access-log", str(paths["router_access_log"]),
    ]


def _decision_args(paths: dict[str, Path], preflight_out: Path, observation_out: Path, out_dir: Path) -> list[str]:
    return [
        "--out-dir", str(out_dir),
        "--preflight-report", str(preflight_out / "preflight_report.json"),
        "--observation-report", str(observation_out / "observation_report.json"),
        "--regression-report", str(paths["regression_report"]),
        "--route-baseline", str(paths["route_baseline"]),
        "--rollback-log", str(paths["rollback_log"]),
        "--router-access-log", str(paths["router_access_log"]),
    ]


def test_rf5_rollout_defaults_off_and_env_isolated():
    default = default_rollout_config()
    assert default.rollout_enabled is False
    assert default.percent == 0.0

    config = _config()
    env = {
        "TRAFFIC_RAG_FRAMEWORK_SCENARIO_ROLLOUT_ENABLED": "true",
        "TRAFFIC_RAG_FRAMEWORK_SCENARIO_ROLLOUT_MODE": config.mode,
        "TRAFFIC_RAG_FRAMEWORK_SCENARIO_ROLLOUT_STAGE": config.stage,
        "TRAFFIC_RAG_FRAMEWORK_SCENARIO_ROLLOUT_PERCENT": str(config.percent),
        "TRAFFIC_RAG_FRAMEWORK_SCENARIO_ROLLOUT_LOG_DIR": config.log_dir,
        "TRAFFIC_RAG_FRAMEWORK_SCENARIO_ROLLOUT_WINDOW_ID": config.window_id,
        "TRAFFIC_RAG_FRAMEWORK_SCENARIO_ROLLOUT_CONFIG_FINGERPRINT": config.fingerprint,
    }
    assert config_from_env(env).fingerprint == config.fingerprint
    assert config_from_env({key: value for key, value in env.items() if not key.endswith("CONFIG_FINGERPRINT")}).config_error
    assert config_from_env({"TRAFFIC_RAG_FRAMEWORK_SCENARIO_CANARY_ENABLED": "true"}).rollout_enabled is False
    assert runtime_default_config_guard_pass() is True
    try:
        ProductionConfig(live_canary_candidate_retriever="framework_scenario_candidate").validate()
    except ConfigError:
        pass
    else:
        raise AssertionError("ProductionConfig must still reject framework_scenario_candidate live canary")


def test_rf5_routing_policy_preserves_protected_routes_and_rollback():
    config = _config()
    assignments, candidate_subject = _assignments(config)
    by_id = {assignment.request_id: assignment for assignment in assignments}
    assert by_id["scenario-candidate"].candidate_assigned is True
    assert by_id["scenario-candidate"].served_route == "framework_scenario_candidate"
    assert by_id["scenario-control"].control_assigned is True
    assert by_id["scenario-control"].served_route == "bm25_safe_router"
    assert by_id["exact"].protected_route_bypass is True
    assert by_id["exact"].served_route == "bm25_validity_location_locked_candidate"
    assert by_id["validity"].protected_route_bypass is True
    assert by_id["validity"].served_route == "bm25_validity_location_locked_candidate"
    assert by_id["ambiguous"].served_route == "bm25_safe_router"
    assert rollback_rehearsal(config, subject_id=candidate_subject, query=SCENARIO_QUERY)["passed"] is True


def test_rf5_live_capture_schema_join_and_redaction_rejects_replay_or_raw_payload():
    config = _config()
    assignments, _ = _assignments(config)
    observations = [build_observation_row(assignments[0], latency_ms=1.0)]
    routers = [build_router_access_row(assignments[0])]
    assert validate_observation_rows(observations, config_fingerprint=config.fingerprint, window_id=config.window_id)["valid"] is True
    assert validate_router_access_rows(routers, config_fingerprint=config.fingerprint, window_id=config.window_id)["valid"] is True
    assert validate_router_access_join(observations, routers)["valid"] is True

    dirty = [dict(observations[0], capture_mode="offline_replay", providerPayload={"rawQuery": "secret"})]
    assert validate_observation_rows(dirty, config_fingerprint=config.fingerprint, window_id=config.window_id)["valid"] is False


def test_rf5_rollback_schema_blocks_unknown_event_and_wrong_sequence():
    config = _config()
    subject = _candidate_subject(config, want_candidate=True)
    log = rollback_rehearsal(config, subject_id=subject, query=SCENARIO_QUERY)["log"]
    assert validate_rollback_log(log, config_fingerprint=config.fingerprint, window_id=config.window_id)["valid"] is True

    wrong = dict(log, events=list(reversed(log["events"])))
    assert validate_rollback_log(wrong, config_fingerprint=config.fingerprint, window_id=config.window_id)["valid"] is False

    unknown = dict(log, events=[*log["events"], {"event": "manual_boolean_only", "pass": True, "request_id": "x", "served_route": "bm25_safe_router", "timestamp": "2026-07-08T00:00:00Z"}])
    assert validate_rollback_log(unknown, config_fingerprint=config.fingerprint, window_id=config.window_id)["valid"] is False


def test_rf5_gates_observed_pass_and_write_artifacts(tmp_path):
    paths = _fixtures(tmp_path)
    preflight_out = tmp_path / "preflight"
    observation_out = tmp_path / "observation"
    decision_out = tmp_path / "decision"

    assert preflight_gate.main([*_preflight_args(paths, preflight_out), "--ci"]) == 0
    assert observation_gate.main([*_observation_args(paths, preflight_out, observation_out), "--ci"]) == 0
    assert decision_gate.main([*_decision_args(paths, preflight_out, observation_out, decision_out), "--ci", "--require-default-promotion-ready"]) == 0

    preflight = json.loads((preflight_out / "preflight_report.json").read_text(encoding="utf-8"))
    observation = json.loads((observation_out / "observation_report.json").read_text(encoding="utf-8"))
    decision = json.loads((decision_out / "decision_report.json").read_text(encoding="utf-8"))
    assert preflight["decision"] == preflight_gate.DECISION_PASS
    assert observation["decision"] == observation_gate.DECISION_PASS
    assert decision["decision"] == decision_gate.DECISION_DEFAULT_READY
    for name in ("report.json", "metrics.json", "decision_summary.md", "default_readiness_manifest.json", "rollback_check.json"):
        assert (decision_out / name).exists()


def test_rf5_observation_sparse_safe_evidence_keeps_shadow(tmp_path):
    paths = _fixtures(tmp_path, min_candidate=3, min_control=4)
    preflight_out = tmp_path / "preflight"
    observation_out = tmp_path / "observation"
    assert preflight_gate.main(_preflight_args(paths, preflight_out)) == 0
    assert observation_gate.main(_observation_args(paths, preflight_out, observation_out)) == 0
    report = json.loads((observation_out / "observation_report.json").read_text(encoding="utf-8"))
    assert report["decision"] == observation_gate.DECISION_KEEP


def test_rf5_redaction_violation_blocks(tmp_path):
    paths = _fixtures(tmp_path, dirty_observation=True)
    preflight_out = tmp_path / "preflight"
    observation_out = tmp_path / "observation"
    assert preflight_gate.main(_preflight_args(paths, preflight_out)) == 0
    assert observation_gate.main([*_observation_args(paths, preflight_out, observation_out), "--ci"]) == 1
    report = json.loads((observation_out / "observation_report.json").read_text(encoding="utf-8"))
    assert report["decision"] == observation_gate.DECISION_BLOCKED


