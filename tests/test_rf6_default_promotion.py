import hashlib
import json
from pathlib import Path

from traffic_eval.gates import rf6_default_promotion_gate as decision_gate
from traffic_eval.gates import rf6_post_promotion_smoke_gate as smoke_gate
from traffic_eval.gates import rf6_pre_promotion_gate as preflight_gate
from traffic_rag.runtime.framework_default_promotion import (
    build_observation_row,
    build_router_access_row,
    config_snapshot,
    post_promotion_state,
    pre_promotion_state,
    promotion_action_report,
    promotion_config_diff,
    rollback_rehearsal_report,
    route_query,
    validate_owner_approval,
    validate_rollback_report,
    validate_smoke_rows,
)


SCENARIO_QUERY = "Toi di xe may re phai khi den do thi bi phat the nao?"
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


def _approval(**overrides) -> dict:
    payload = {
        "campaign": "RF6",
        "candidate_route": "framework_scenario_candidate",
        "decision_requested": "explicit_default_promotion_action",
        "approved_by": "owner",
        "approved_at": "2026-07-08T09:00:00Z",
        "approval_scope": [
            "promote_framework_scenario_candidate_for_eligible_natural_scenario_traffic",
            "preserve_exact_validity_route",
            "preserve_bm25_safe_router_rollback",
            "post_promotion_live_smoke",
            "rollback_execution_if_needed",
        ],
        "explicit_constraints": [
            "exact_citation_must_not_route_to_framework",
            "validity_query_must_not_route_to_framework_unless_safe_scenario_validity",
            "ambiguous_citation_must_fail_closed",
            "bm25_safe_router_must_remain_rollback",
            "langgraph_not_enabled",
            "graphiti_not_enabled",
        ],
        "explicit_non_approval": [
            "unbounded_framework_catch_all",
            "removing_bm25_safe_router",
            "changing_exact_validity_route",
            "langgraph_enablement",
            "graphiti_enablement",
            "corpus_rebuild",
            "answer_hygiene_relaxation",
        ],
        "rollback_authorized": True,
        "notes": "Owner approves explicit default promotion only for eligible natural scenario traffic.",
    }
    payload.update(overrides)
    return payload


def _fixtures(tmp_path: Path, *, dirty_smoke: bool = False) -> dict[str, Path]:
    before = pre_promotion_state()
    after = post_promotion_state()
    rf5_source = _write_json(tmp_path / "rf5" / "decision" / "report.json", {"campaign": "RF5", "decision": "default_promotion_ready"})
    rf5_freeze = _write_json(
        tmp_path / "rf6" / "freeze" / "rf5_artifact_manifest.json",
        {"campaign": "RF6", "artifacts": [{"path": str(rf5_source), "exists": True, "sha256": hashlib.sha256(rf5_source.read_bytes()).hexdigest()}]},
    )
    rf5_decision = _write_json(tmp_path / "rf6" / "freeze" / "rf5_decision_snapshot.json", {"campaign": "RF6", "decision": "default_promotion_ready"})
    owner = _write_json(tmp_path / "rf6" / "owner_approval" / "rf6_default_promotion_owner_approval.json", _approval())
    pre_config = _write_json(tmp_path / "rf6" / "promotion_config" / "pre_promotion_config_snapshot.json", config_snapshot(state=before, snapshot_type="pre_promotion"))
    diff = _write_json(tmp_path / "rf6" / "promotion_config" / "promotion_config_diff.json", promotion_config_diff(before, after))
    post_config = _write_json(tmp_path / "rf6" / "promotion_config" / "post_promotion_config_snapshot.json", config_snapshot(state=after, snapshot_type="post_promotion"))
    action = _write_json(tmp_path / "rf6" / "promotion_action" / "promotion_action_report.json", promotion_action_report(applied_by="owner", before=before, after=after))
    queries = [SCENARIO_QUERY, "Toi vua re phai vua khong doi mu bao hiem thi sao?", EXACT_QUERY, VALIDITY_QUERY, AMBIGUOUS_QUERY]
    observations = [build_observation_row(request_id=f"rf6-smoke-{index}", query=query, state=after, latency_ms=80 + index) for index, query in enumerate(queries)]
    routers = [build_router_access_row(request_id=f"rf6-smoke-{index}", query=query, state=after) for index, query in enumerate(queries)]
    if dirty_smoke:
        observations[0]["providerPayload"] = {"rawQuery": "secret"}
    observation_log = _write_jsonl(tmp_path / "rf6" / "post_promotion" / "post_promotion_observation_log.jsonl", observations)
    router_log = _write_jsonl(tmp_path / "rf6" / "post_promotion" / "post_promotion_router_access_log.jsonl", routers)
    rollback = _write_json(tmp_path / "rf6" / "rollback" / "rollback_rehearsal_report.json", rollback_rehearsal_report())
    return {
        "rf5_freeze": rf5_freeze,
        "rf5_decision": rf5_decision,
        "owner": owner,
        "pre_config": pre_config,
        "diff": diff,
        "post_config": post_config,
        "action": action,
        "observation_log": observation_log,
        "router_log": router_log,
        "rollback": rollback,
    }


def _preflight_args(paths: dict[str, Path], out_dir: Path) -> list[str]:
    return [
        "--out-dir", str(out_dir),
        "--rf5-freeze", str(paths["rf5_freeze"]),
        "--rf5-decision", str(paths["rf5_decision"]),
        "--owner-approval", str(paths["owner"]),
        "--pre-config", str(paths["pre_config"]),
        "--promotion-diff", str(paths["diff"]),
    ]


def _smoke_args(paths: dict[str, Path], out_dir: Path) -> list[str]:
    return ["--out-dir", str(out_dir), "--observation-log", str(paths["observation_log"]), "--router-access-log", str(paths["router_log"])]


def _decision_args(paths: dict[str, Path], preflight_out: Path, smoke_out: Path, out_dir: Path) -> list[str]:
    return [
        "--out-dir", str(out_dir),
        "--rf5-freeze", str(paths["rf5_freeze"]),
        "--rf5-decision", str(paths["rf5_decision"]),
        "--owner-approval", str(paths["owner"]),
        "--preflight-report", str(preflight_out / "preflight_report.json"),
        "--pre-config", str(paths["pre_config"]),
        "--promotion-diff", str(paths["diff"]),
        "--post-config", str(paths["post_config"]),
        "--promotion-action", str(paths["action"]),
        "--post-smoke-report", str(smoke_out / "post_promotion_smoke_report.json"),
        "--rollback-report", str(paths["rollback"]),
    ]


def test_rf6_route_policy_promotes_only_eligible_scenarios():
    state = post_promotion_state()
    assert route_query(SCENARIO_QUERY, state=state)["served_route"] == "framework_scenario_candidate"
    assert route_query(EXACT_QUERY, state=state)["served_route"] == "bm25_validity_location_locked_candidate"
    assert route_query(VALIDITY_QUERY, state=state)["served_route"] == "bm25_validity_location_locked_candidate"
    assert route_query(AMBIGUOUS_QUERY, state=state)["served_route"] == "bm25_safe_router"


def test_rf6_approval_and_rollback_validation():
    assert validate_owner_approval(_approval())["valid"] is True
    assert validate_owner_approval(_approval(rollback_authorized=False))["valid"] is False
    report = rollback_rehearsal_report()
    assert validate_rollback_report(report)["valid"] is True
    wrong = dict(report, events=list(reversed(report["events"])))
    assert validate_rollback_report(wrong)["valid"] is False


def test_rf6_preflight_smoke_and_decision_default_promoted(tmp_path):
    paths = _fixtures(tmp_path)
    preflight_out = tmp_path / "preflight"
    smoke_out = tmp_path / "post_promotion"
    decision_out = tmp_path / "decision"
    assert preflight_gate.main([*_preflight_args(paths, preflight_out), "--ci"]) == 0
    assert smoke_gate.main([*_smoke_args(paths, smoke_out), "--ci"]) == 0
    assert decision_gate.main([*_decision_args(paths, preflight_out, smoke_out, decision_out), "--ci", "--require-default-promoted"]) == 0

    decision = json.loads((decision_out / "report.json").read_text(encoding="utf-8"))
    assert decision["decision"] == decision_gate.DECISION_PROMOTED
    assert decision["checks"]["exact_validity_route_after_preserved"] is True
    assert decision["scope"]["rollback_route"] == "bm25_safe_router"


def test_rf6_smoke_redaction_blocks(tmp_path):
    paths = _fixtures(tmp_path, dirty_smoke=True)
    smoke_out = tmp_path / "post_promotion"
    assert smoke_gate.main([*_smoke_args(paths, smoke_out), "--ci"]) == 1
    report = json.loads((smoke_out / "post_promotion_smoke_report.json").read_text(encoding="utf-8"))
    assert report["decision"] == smoke_gate.DECISION_BLOCKED
