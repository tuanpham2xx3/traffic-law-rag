"""RF6 pre-promotion gate for explicit framework_scenario_candidate default action."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any, Iterable, Mapping

from traffic_rag.config import ConfigError, ProductionConfig
from traffic_rag.runtime.framework_default_promotion import (
    CAMPAIGN,
    post_promotion_state,
    pre_promotion_state,
    promotion_config_diff,
    route_query,
    scan_artifacts,
    validate_owner_approval,
)
from traffic_rag.runtime.retriever import (
    RETRIEVER_BM25_SAFE_ROUTER,
    RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
    RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
)


DEFAULT_RF5_FREEZE = Path("data/laws/eval/rf6/freeze/rf5_artifact_manifest.json")
DEFAULT_RF5_DECISION = Path("data/laws/eval/rf6/freeze/rf5_decision_snapshot.json")
DEFAULT_OWNER_APPROVAL = Path("data/laws/eval/rf6/owner_approval/rf6_default_promotion_owner_approval.json")
DEFAULT_PRE_CONFIG = Path("data/laws/eval/rf6/promotion_config/pre_promotion_config_snapshot.json")
DEFAULT_PROMOTION_DIFF = Path("data/laws/eval/rf6/promotion_config/promotion_config_diff.json")
DEFAULT_OUT_DIR = Path("data/laws/eval/rf6/preflight")

DECISION_PASS = "rf6_preflight_pass"
DECISION_BLOCKED = "default_promotion_blocked"


def load_json(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def write_jsonl(path: Path, rows: Iterable[Mapping[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in rows), encoding="utf-8")


def sha256_file(path: Path) -> str | None:
    if not path.is_file():
        return None
    return hashlib.sha256(path.read_bytes()).hexdigest()


def input_artifact(path: Path) -> dict[str, Any]:
    payload = load_json(path) if path.suffix.casefold() == ".json" else {}
    return {"path": str(path), "exists": path.is_file(), "sha256": sha256_file(path), "campaign": payload.get("campaign"), "decision": payload.get("decision")}


def rf5_freeze_valid(payload: Mapping[str, Any]) -> bool:
    artifacts = payload.get("artifacts")
    return isinstance(artifacts, list) and bool(artifacts) and all(
        isinstance(row, Mapping) and row.get("exists") is True and isinstance(row.get("sha256"), str) and bool(row.get("sha256"))
        for row in artifacts
    )


def runtime_guard_pass() -> bool:
    try:
        ProductionConfig().validate()
    except ConfigError:
        return False
    try:
        ProductionConfig(default_retriever=RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE).validate()
    except ConfigError:
        return True
    return False


def dry_run_checks() -> dict[str, bool]:
    state = post_promotion_state()
    exact = route_query("diem b khoan 1 Dieu 32 Nghi dinh 168 quy dinh gi", state=state)
    validity = route_query("Dieu 99 Nghi dinh 168 con hieu luc khong?", state=state)
    scenario = route_query("Toi di xe may re phai khi den do thi bi phat the nao?", state=state)
    ambiguous = route_query("Phat sao?", state=state)
    rollback = route_query("Toi di xe may re phai khi den do thi bi phat the nao?", state=pre_promotion_state())
    return {
        "exact_citation_bypass_dry_run_pass": exact["served_route"] == RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
        "validity_route_dry_run_pass": validity["served_route"] == RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
        "ambiguous_citation_fail_closed_dry_run_pass": ambiguous["served_route"] == RETRIEVER_BM25_SAFE_ROUTER,
        "scenario_default_dry_run_pass": scenario["served_route"] == RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
        "rollback_route_reachable": rollback["served_route"] == RETRIEVER_BM25_SAFE_ROUTER,
    }


def failure_rows(checks: Mapping[str, bool]) -> list[dict[str, Any]]:
    return [{"check": key, "code": "rf6_preflight_check_failed"} for key, value in sorted(checks.items()) if value is not True]


def evaluate_preflight(
    *,
    rf5_freeze: Mapping[str, Any],
    rf5_decision: Mapping[str, Any],
    owner_approval: Mapping[str, Any],
    pre_config: Mapping[str, Any],
    promotion_diff: Mapping[str, Any],
    redaction_scan: Mapping[str, Any],
) -> dict[str, Any]:
    owner = validate_owner_approval(owner_approval)
    expected_diff = promotion_config_diff(pre_promotion_state(), post_promotion_state())
    checks = {
        "rf5_freeze_valid": rf5_freeze_valid(rf5_freeze),
        "rf5_decision_is_default_promotion_ready": rf5_decision.get("decision") == "default_promotion_ready" or rf5_decision.get("rf5_decision") == "default_promotion_ready",
        "rf6_owner_approval_valid": owner.get("valid") is True,
        "rollback_authorized": owner_approval.get("rollback_authorized") is True,
        "pre_promotion_config_valid": pre_config.get("eligible_scenario_default_route") == RETRIEVER_BM25_SAFE_ROUTER
        and pre_config.get("rollback_route") == RETRIEVER_BM25_SAFE_ROUTER
        and pre_config.get("exact_validity_route") == RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE
        and pre_config.get("langgraph_enabled") is False
        and pre_config.get("graphiti_enabled") is False,
        "promotion_diff_valid": promotion_diff.get("promotion_diff_valid") is True and promotion_diff.get("config_fingerprint_after") == expected_diff["config_fingerprint_after"],
        "forbidden_config_change_count_zero": int(promotion_diff.get("forbidden_config_change_count") or 0) == 0,
        "runtime_current_default_guard_pass": runtime_guard_pass(),
        "redaction_scan_pass": redaction_scan.get("passed") is True,
        **dry_run_checks(),
    }
    decision = DECISION_PASS if all(checks.values()) else DECISION_BLOCKED
    return {
        "campaign": CAMPAIGN,
        "gate": "rf6_pre_promotion",
        "decision": decision,
        "checks": checks,
        "owner_approval": owner,
        "redaction_scan": redaction_scan,
        "failures": failure_rows(checks),
    }


def build_report(args: argparse.Namespace) -> dict[str, Any]:
    paths = [args.rf5_freeze, args.rf5_decision, args.owner_approval, args.pre_config, args.promotion_diff]
    report = evaluate_preflight(
        rf5_freeze=load_json(args.rf5_freeze),
        rf5_decision=load_json(args.rf5_decision),
        owner_approval=load_json(args.owner_approval),
        pre_config=load_json(args.pre_config),
        promotion_diff=load_json(args.promotion_diff),
        redaction_scan=scan_artifacts([path for path in paths if path.exists()]),
    )
    report["inputs"] = {name: input_artifact(path) for name, path in {
        "rf5_freeze": args.rf5_freeze,
        "rf5_decision": args.rf5_decision,
        "owner_approval": args.owner_approval,
        "pre_config": args.pre_config,
        "promotion_diff": args.promotion_diff,
    }.items()}
    return report


def write_artifacts(out_dir: Path, report: dict[str, Any]) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    write_json(out_dir / "preflight_report.json", report)
    write_jsonl(out_dir / "preflight_failures.jsonl", report["failures"])
    lines = ["# RF6 Pre-promotion Gate", "", f"Decision: `{report['decision']}`", "", "## Checks", ""]
    for key, value in report["checks"].items():
        lines.append(f"- `{key}`: `{value}`")
    (out_dir / "preflight_summary.md").write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--rf5-freeze", type=Path, default=DEFAULT_RF5_FREEZE)
    parser.add_argument("--rf5-decision", type=Path, default=DEFAULT_RF5_DECISION)
    parser.add_argument("--owner-approval", type=Path, default=DEFAULT_OWNER_APPROVAL)
    parser.add_argument("--pre-config", type=Path, default=DEFAULT_PRE_CONFIG)
    parser.add_argument("--promotion-diff", type=Path, default=DEFAULT_PROMOTION_DIFF)
    parser.add_argument("--ci", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    report = build_report(args)
    write_artifacts(args.out_dir, report)
    output_scan = scan_artifacts([args.out_dir])
    report["redaction_scan"] = {
        **report["redaction_scan"],
        "output_scan": output_scan,
        "passed": bool(report["redaction_scan"].get("passed")) and bool(output_scan.get("passed")),
        "failures": list(report["redaction_scan"].get("failures") or []) + list(output_scan.get("failures") or []),
    }
    report["checks"]["redaction_scan_pass"] = report["redaction_scan"]["passed"]
    if not report["redaction_scan"]["passed"]:
        report["decision"] = DECISION_BLOCKED
    report["failures"] = failure_rows(report["checks"])
    write_artifacts(args.out_dir, report)
    print(json.dumps({"decision": report["decision"], "out_dir": str(args.out_dir)}, ensure_ascii=False, sort_keys=True))
    if args.ci and report["decision"] == DECISION_BLOCKED:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
