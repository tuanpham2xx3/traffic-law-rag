"""Phase 16 canary-readiness gate for the BM25 location-locked candidate."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import subprocess
from dataclasses import asdict, dataclass, replace
from pathlib import Path
from typing import Any, Iterable, Mapping

from traffic_rag.config import ProductionConfig
from traffic_rag.runtime.retriever import (
    RETRIEVER_BM25_SAFE_ROUTER,
    RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
)


CAMPAIGN = "bm25_location_locked_canary"
DEFAULT_OUT_DIR = Path("data/laws/eval/bm25_location_locked_canary")
DEFAULT_SHADOW_REPORT = Path("data/laws/eval/bm25_validity_shadow_gate_location_locked/report.json")
DEFAULT_SHADOW_RUNS = Path("data/laws/eval/bm25_validity_shadow_gate_location_locked/runs.jsonl")
DEFAULT_ANSWER_HYGIENE_REPORT = Path("data/laws/eval/bm25_validity_answer_hygiene_gate_location_locked/report.json")
DEFAULT_ABLATION_REPORT = Path("data/laws/eval/bm25_validity_location_locked_ablation/report.json")

DECISION_KEEP_SHADOW = "phase16_location_locked_keep_shadow"
DECISION_READY = "phase16_location_locked_ready_for_controlled_canary"
DECISION_BLOCKED = "phase16_location_locked_blocked_fix_required"
DECISION_ROLLBACK_REQUIRED = "phase16_location_locked_rollback_required"
VALID_DECISIONS = {
    DECISION_KEEP_SHADOW,
    DECISION_READY,
    DECISION_BLOCKED,
    DECISION_ROLLBACK_REQUIRED,
}

CANARY_SCOPE = ("exact_citation", "validity", "legal_citation")
MAX_DEFAULT_TRAFFIC_PERCENT = 5.0
TRAFFIC_BUCKETS = 10_000

FORBIDDEN_ARTIFACT_KEYS = {
    "raw_query",
    "raw_prompt",
    "provider_payload",
    "raw_answer",
    "answer_text",
    "prompt",
}
FORBIDDEN_TEXT_SENTINELS = (
    "RAW_QUERY_SHOULD_NOT_LEAK",
    "GEMINI_API_KEY=dirty-secret",
)
SECRET_PATTERNS = (
    re.compile(r"AIza[0-9A-Za-z_-]{8,}"),
    re.compile(r"\bsk-[0-9A-Za-z_-]{16,}"),
    re.compile(r"-----BEGIN [A-Z ]+PRIVATE KEY-----"),
    re.compile(r"\bGEMINI_API_KEYS?\b", re.IGNORECASE),
)
OWNER_APPROVAL_ALLOWED_FIELDS = {
    "candidate",
    "approval_type",
    "max_traffic_percent",
    "observation_minutes",
    "minimum_eligible_requests",
    "rollback_retriever",
    "rollback_owner",
    "owner_id",
    "approved_at",
    "phase15_artifact_commit",
    "phase15_artifact_fingerprints",
    "canary_config_fingerprint",
    "notes",
}


@dataclass(frozen=True)
class LocationLockedCanaryConfig:
    environment: str = "local"
    candidate_retriever: str = RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE
    control_retriever: str = RETRIEVER_BM25_SAFE_ROUTER
    rollback_retriever: str = RETRIEVER_BM25_SAFE_ROUTER
    canary_enabled: bool = True
    kill_switch: bool = False
    max_traffic_percent: float = MAX_DEFAULT_TRAFFIC_PERCENT
    scope: tuple[str, ...] = CANARY_SCOPE
    observation_minutes: int = 30
    minimum_eligible_requests: int = 100
    config_version: str = "phase16-bm25-location-lock-canary-v1"

    def __post_init__(self) -> None:
        if not self.environment.strip() or not self.config_version.strip():
            raise ValueError("environment and config_version are required")
        if self.candidate_retriever != RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE:
            raise ValueError("candidate_retriever must be bm25_validity_location_locked_candidate")
        if self.control_retriever != RETRIEVER_BM25_SAFE_ROUTER:
            raise ValueError("control_retriever must be bm25_safe_router")
        if self.rollback_retriever != RETRIEVER_BM25_SAFE_ROUTER:
            raise ValueError("rollback_retriever must be bm25_safe_router")
        if not isinstance(self.canary_enabled, bool) or not isinstance(self.kill_switch, bool):
            raise ValueError("canary_enabled and kill_switch must be booleans")
        if (
            isinstance(self.max_traffic_percent, bool)
            or not isinstance(self.max_traffic_percent, (int, float))
            or not math.isfinite(float(self.max_traffic_percent))
            or not 0.0 < float(self.max_traffic_percent) <= MAX_DEFAULT_TRAFFIC_PERCENT
        ):
            raise ValueError("max_traffic_percent must be >0 and <=5")
        if self.scope != CANARY_SCOPE:
            raise ValueError("scope must remain exact_citation, validity, legal_citation")
        for name in ("observation_minutes", "minimum_eligible_requests"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
                raise ValueError(f"{name} must be a positive integer")

    @property
    def fingerprint(self) -> str:
        return fingerprint_payload(self.to_dict(include_fingerprint=False))

    def to_dict(self, *, include_fingerprint: bool = True) -> dict[str, Any]:
        payload = asdict(self)
        payload["scope"] = list(self.scope)
        if include_fingerprint:
            payload["fingerprint"] = self.fingerprint
        return payload


@dataclass(frozen=True)
class CanaryAssignment:
    served_retriever: str
    served_variant: str
    candidate_percentage: float
    bucket: int
    reason: str
    subject_sha256: str
    config_fingerprint: str


def git_value(*args: str) -> str | None:
    try:
        return subprocess.run(["git", *args], check=True, capture_output=True, text=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def fingerprint_payload(payload: Mapping[str, Any]) -> str:
    canonical = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def default_canary_config(
    *,
    max_traffic_percent: float = MAX_DEFAULT_TRAFFIC_PERCENT,
    canary_enabled: bool = True,
    kill_switch: bool = False,
) -> LocationLockedCanaryConfig:
    return LocationLockedCanaryConfig(
        canary_enabled=canary_enabled,
        kill_switch=kill_switch,
        max_traffic_percent=max_traffic_percent,
    )


def _load_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as stream:
        return json.load(stream)


def _load_jsonl(path: Path) -> list[dict[str, Any]]:
    rows = []
    if not path.exists():
        return rows
    with path.open("r", encoding="utf-8") as stream:
        for line in stream:
            if line.strip():
                rows.append(json.loads(line))
    return rows


def _write_json(path: Path, payload: Mapping[str, Any]) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _write_jsonl(path: Path, rows: Iterable[Mapping[str, Any]]) -> None:
    with path.open("w", encoding="utf-8") as stream:
        for row in rows:
            stream.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")


def _hash_subject(subject_id: str, config: LocationLockedCanaryConfig) -> tuple[str, int]:
    subject_hash = hashlib.sha256(subject_id.encode("utf-8")).hexdigest()
    assignment_key = f"{config.config_version}\0{config.fingerprint}\0{subject_hash}".encode("utf-8")
    bucket = int.from_bytes(hashlib.sha256(assignment_key).digest()[:8], "big") % TRAFFIC_BUCKETS
    return subject_hash, bucket


def assign_canary_subject(
    subject_id: str,
    *,
    config: LocationLockedCanaryConfig,
    candidate_percentage: float | None = None,
) -> CanaryAssignment:
    if not isinstance(subject_id, str) or not subject_id.strip() or len(subject_id) > 1024:
        raise ValueError("subject_id must be a non-empty string of at most 1024 characters")
    percentage = float(config.max_traffic_percent if candidate_percentage is None else candidate_percentage)
    if not math.isfinite(percentage) or percentage < 0.0 or percentage > float(config.max_traffic_percent):
        raise ValueError("candidate_percentage must be between 0 and max_traffic_percent")
    subject_sha256, bucket = _hash_subject(subject_id, config)
    threshold = round(percentage * TRAFFIC_BUCKETS / 100.0)
    if config.kill_switch:
        served = config.control_retriever
        variant = "control"
        reason = "kill_switch"
    elif not config.canary_enabled:
        served = config.control_retriever
        variant = "control"
        reason = "candidate_disabled"
    elif bucket < threshold:
        served = config.candidate_retriever
        variant = "candidate"
        reason = "canary_bucket_candidate"
    else:
        served = config.control_retriever
        variant = "control"
        reason = "canary_bucket_control"
    return CanaryAssignment(
        served_retriever=served,
        served_variant=variant,
        candidate_percentage=percentage,
        bucket=bucket,
        reason=reason,
        subject_sha256=subject_sha256,
        config_fingerprint=config.fingerprint,
    )


def _candidate_subject(config: LocationLockedCanaryConfig) -> str | None:
    for index in range(TRAFFIC_BUCKETS * 2):
        subject = f"phase16-canary-probe-{index}"
        assignment = assign_canary_subject(subject, config=config)
        if assignment.served_variant == "candidate":
            return subject
    return None


def rollback_rehearsal(config: LocationLockedCanaryConfig) -> dict[str, Any]:
    subject = _candidate_subject(config)
    if subject is None:
        return {
            "passed": False,
            "reason": "no_candidate_bucket_found",
            "candidate_subject_sha256": None,
            "before": None,
            "after_kill_switch": None,
            "after_candidate_disabled": None,
        }
    before = assign_canary_subject(subject, config=config)
    after_kill = assign_canary_subject(subject, config=replace(config, kill_switch=True))
    after_disabled = assign_canary_subject(subject, config=replace(config, canary_enabled=False))
    passed = (
        before.served_retriever == config.candidate_retriever
        and after_kill.served_retriever == config.rollback_retriever
        and after_disabled.served_retriever == config.rollback_retriever
    )
    return {
        "passed": passed,
        "reason": "passed" if passed else "rollback_route_mismatch",
        "candidate_subject_sha256": before.subject_sha256,
        "before": asdict(before),
        "after_kill_switch": asdict(after_kill),
        "after_candidate_disabled": asdict(after_disabled),
    }


def _path_label(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(Path.cwd().resolve()))
    except ValueError:
        return str(path)


def _secret_hits(text: str) -> list[str]:
    hits = []
    for sentinel in FORBIDDEN_TEXT_SENTINELS:
        if sentinel in text:
            hits.append("sentinel")
    for pattern in SECRET_PATTERNS:
        if pattern.search(text):
            hits.append("secret_pattern")
    return sorted(set(hits))


def _scan_value(value: Any, *, path: str) -> list[dict[str, str]]:
    failures: list[dict[str, str]] = []
    if isinstance(value, Mapping):
        for key, nested in value.items():
            key_text = str(key)
            child_path = f"{path}.{key_text}"
            if key_text in FORBIDDEN_ARTIFACT_KEYS:
                failures.append({"path": child_path, "reason": "forbidden_key", "key": key_text})
            failures.extend(_scan_value(nested, path=child_path))
    elif isinstance(value, list):
        for index, nested in enumerate(value):
            failures.extend(_scan_value(nested, path=f"{path}[{index}]"))
    elif isinstance(value, str):
        for reason in _secret_hits(value):
            failures.append({"path": path, "reason": reason, "key": ""})
    return failures


def scan_artifacts(paths: Iterable[Path]) -> dict[str, Any]:
    failures: list[dict[str, str]] = []
    scanned_files = 0
    for root in paths:
        files = [root] if root.is_file() else [path for path in root.rglob("*") if path.is_file()]
        for path in files:
            scanned_files += 1
            label = _path_label(path)
            text = path.read_text(encoding="utf-8")
            for reason in _secret_hits(text):
                failures.append({"file": label, "path": "", "reason": reason, "key": ""})
            if path.suffix.casefold() == ".json":
                try:
                    payload = json.loads(text)
                except json.JSONDecodeError:
                    continue
                for failure in _scan_value(payload, path="$"):
                    failures.append({"file": label, **failure})
            elif path.suffix.casefold() == ".jsonl":
                for line_no, line in enumerate(text.splitlines(), start=1):
                    if not line.strip():
                        continue
                    try:
                        payload = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    for failure in _scan_value(payload, path=f"$[{line_no}]"):
                        failures.append({"file": label, **failure})
    return {"passed": not failures, "scanned_files": scanned_files, "failures": failures}


def validate_owner_approval(
    payload: Mapping[str, Any] | None,
    *,
    config: LocationLockedCanaryConfig,
) -> dict[str, Any]:
    if payload is None:
        return {"present": False, "valid": False, "reason": "missing", "redacted_payload": None}
    if not isinstance(payload, Mapping):
        return {"present": True, "valid": False, "reason": "not_object", "redacted_payload": None}
    unknown = sorted(set(payload) - OWNER_APPROVAL_ALLOWED_FIELDS)
    if unknown:
        return {"present": True, "valid": False, "reason": "unknown_fields", "unknown_fields": unknown, "redacted_payload": _redact_owner_payload(payload)}

    def non_empty_string(name: str) -> bool:
        return isinstance(payload.get(name), str) and bool(str(payload.get(name)).strip())

    checks = {
        "candidate_exact": payload.get("candidate") == RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
        "approval_type_canary_only": payload.get("approval_type") == "canary_only",
        "rollback_retriever_safe": payload.get("rollback_retriever") == RETRIEVER_BM25_SAFE_ROUTER,
        "owner_id_present": non_empty_string("owner_id"),
        "rollback_owner_present": non_empty_string("rollback_owner"),
        "config_fingerprint_matches": payload.get("canary_config_fingerprint") == config.fingerprint,
        "artifact_evidence_present": non_empty_string("phase15_artifact_commit")
        or isinstance(payload.get("phase15_artifact_fingerprints"), Mapping),
    }
    checks["max_traffic_percent_bounded"] = _number_between(
        payload.get("max_traffic_percent"),
        lower_exclusive=0.0,
        upper_inclusive=float(config.max_traffic_percent),
    )
    checks["observation_window_sufficient"] = _int_at_least(
        payload.get("observation_minutes"),
        config.observation_minutes,
    )
    checks["minimum_requests_sufficient"] = _int_at_least(
        payload.get("minimum_eligible_requests"),
        config.minimum_eligible_requests,
    )
    reason = "valid" if all(checks.values()) else "schema_check_failed"
    return {
        "present": True,
        "valid": all(checks.values()),
        "reason": reason,
        "checks": checks,
        "redacted_payload": _redact_owner_payload(payload),
    }


def _redact_owner_payload(payload: Mapping[str, Any]) -> dict[str, Any]:
    return {str(key): ("[REDACTED]" if str(key).casefold().endswith("owner") or str(key) == "owner_id" else value) for key, value in payload.items()}


def _number_between(value: Any, *, lower_exclusive: float, upper_inclusive: float) -> bool:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    numeric = float(value)
    return math.isfinite(numeric) and lower_exclusive < numeric <= upper_inclusive


def _int_at_least(value: Any, minimum: int) -> bool:
    return not isinstance(value, bool) and isinstance(value, int) and value >= minimum


def _candidate_metrics(report: Mapping[str, Any]) -> dict[str, Any]:
    metrics = report.get("metrics") if isinstance(report.get("metrics"), Mapping) else {}
    candidate = metrics.get(RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE)
    return dict(candidate) if isinstance(candidate, Mapping) else {}


def _safe_float(value: Any, default: float = 0.0) -> float:
    if isinstance(value, bool):
        return default
    try:
        numeric = float(value)
    except (TypeError, ValueError):
        return default
    return numeric if math.isfinite(numeric) else default


def _ablation_metrics(ablation_report: Mapping[str, Any]) -> dict[str, Any]:
    control = dict((ablation_report.get("metrics") or {}).get(RETRIEVER_BM25_SAFE_ROUTER) or {})
    candidate = _candidate_metrics(ablation_report)
    return {
        "control_recall_at_10": control.get("recall_at_10"),
        "candidate_recall_at_10": candidate.get("recall_at_10"),
        "control_exact_recall_at_10": ((control.get("by_type") or {}).get("exact_citation_lookup") or {}).get("recall_at_10"),
        "candidate_exact_recall_at_10": ((candidate.get("by_type") or {}).get("exact_citation_lookup") or {}).get("recall_at_10"),
        "control_validity_recall_at_10": ((control.get("by_type") or {}).get("validity_lookup") or {}).get("recall_at_10"),
        "candidate_validity_recall_at_10": ((candidate.get("by_type") or {}).get("validity_lookup") or {}).get("recall_at_10"),
        "control_wrong_top1_exact_citation_count": control.get("wrong_top1_exact_citation_count"),
        "candidate_wrong_top1_exact_citation_count": candidate.get("wrong_top1_exact_citation_count"),
        "candidate_pass_to_fail_regression_count": candidate.get("pass_to_fail_regression_count"),
        "candidate_validity_regression_count": candidate.get("validity_regression_count"),
        "candidate_source_verification_proxy": candidate.get("source_verification_proxy"),
        "candidate_warm_latency_p95_control_ratio": candidate.get("warm_latency_p95_control_ratio"),
        "candidate_warm_latency_p99_control_ratio": candidate.get("warm_latency_p99_control_ratio"),
        "candidate_warm_latency_ms": candidate.get("warm_latency_ms"),
    }


def _run_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    safe_rows = []
    for row in rows:
        safe_rows.append(
            {
                "case_id": row.get("case_id"),
                "case_family": row.get("type"),
                "query_sha256": row.get("query_sha256"),
                "served_retriever": row.get("served_retriever"),
                "candidate_retriever": row.get("candidate_retriever"),
                "control_rank": row.get("control_rank"),
                "candidate_rank": row.get("candidate_rank"),
                "control_passed_at_10": row.get("control_passed_at_10"),
                "candidate_passed_at_10": row.get("candidate_passed_at_10"),
                "pass_to_fail_regression": row.get("pass_to_fail_regression"),
                "validity_regression": row.get("validity_regression"),
                "candidate_wrong_top1_exact_citation": row.get("candidate_wrong_top1_exact_citation"),
                "control_latency_ms": row.get("control_latency_ms"),
                "candidate_latency_ms": row.get("candidate_latency_ms"),
                "candidate_top1_chunk_id": row.get("candidate_top1_chunk_id"),
                "location_lock": (row.get("candidate_filters") or {}).get("location_lock"),
            }
        )
    return safe_rows


def _regression_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [
        row
        for row in rows
        if row.get("pass_to_fail_regression")
        or row.get("validity_regression")
        or row.get("candidate_wrong_top1_exact_citation")
    ]


def build_report(args: argparse.Namespace) -> dict[str, Any]:
    config = default_canary_config(
        max_traffic_percent=args.max_traffic_percent,
        canary_enabled=not args.candidate_disabled,
        kill_switch=args.kill_switch,
    )
    owner_payload = _load_json(args.owner_approval) if args.owner_approval else None
    owner_approval = validate_owner_approval(owner_payload, config=config)
    shadow_report = _load_json(args.shadow_report)
    answer_report = _load_json(args.answer_hygiene_report)
    ablation_report = _load_json(args.ablation_report)
    shadow_rows = _load_jsonl(args.shadow_runs)
    safe_rows = _run_rows(shadow_rows)
    ablation = _ablation_metrics(ablation_report)
    rollback = rollback_rehearsal(config)
    source_redaction = scan_artifacts([args.shadow_report, args.shadow_runs, args.answer_hygiene_report, args.ablation_report])
    production_config = ProductionConfig()
    shadow_checks = dict(shadow_report.get("checks") or {})
    shadow_checks_without_owner = {
        key: value for key, value in shadow_checks.items() if key != "owner_approval_present"
    }
    shadow_metrics = dict(shadow_report.get("metrics") or {})
    candidate_by_type = dict(shadow_metrics.get("candidate_by_type") or {})
    control_warm = dict(shadow_metrics.get("control_warm_latency_ms") or {})
    shadow_latency_denominators_ok = _safe_float(control_warm.get("p95")) > 0.0 and _safe_float(control_warm.get("p99")) > 0.0
    answer_checks = dict(answer_report.get("checks") or {})
    checks = {
        "canary_config_candidate_exact": config.candidate_retriever == RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
        "canary_config_bounded_to_5_percent": 0.0 < config.max_traffic_percent <= MAX_DEFAULT_TRAFFIC_PERCENT,
        "canary_config_scope_narrow": tuple(config.scope) == CANARY_SCOPE,
        "production_default_remains_bm25_safe_router": production_config.default_retriever == RETRIEVER_BM25_SAFE_ROUTER,
        "production_candidate_not_promoted": production_config.candidate_retriever != RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
        "production_rollback_safe": production_config.rollback_retriever == RETRIEVER_BM25_SAFE_ROUTER,
        "shadow_candidate_exact": (shadow_report.get("scope") or {}).get("candidate_retriever")
        == RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
        "shadow_technical_checks_pass": bool(shadow_checks_without_owner)
        and all(value is True for value in shadow_checks_without_owner.values()),
        "shadow_wrong_top1_zero": shadow_metrics.get("wrong_top1_exact_citation_count") == 0,
        "shadow_pass_to_fail_zero": shadow_metrics.get("pass_to_fail_regression_count") == 0,
        "shadow_validity_regression_zero": shadow_metrics.get("validity_regression_count") == 0,
        "shadow_source_verification_100": shadow_metrics.get("source_verification_pass_rate") == 1.0,
        "shadow_exact_recall_at_10_gate": _safe_float((candidate_by_type.get("exact_citation_lookup") or {}).get("recall_at_10"))
        >= args.min_exact_recall_at_10,
        "shadow_validity_recall_at_10_not_below_control": _safe_float((candidate_by_type.get("validity_lookup") or {}).get("recall_at_10"))
        >= _safe_float(((shadow_metrics.get("control_by_type") or {}).get("validity_lookup") or {}).get("recall_at_10")),
        "shadow_latency_denominators_present": shadow_latency_denominators_ok,
        "shadow_warm_p95_ratio_gate": shadow_latency_denominators_ok
        and _safe_float(shadow_metrics.get("candidate_warm_p95_control_ratio"), default=math.inf) <= args.max_warm_p95_ratio,
        "shadow_warm_p99_ratio_gate": shadow_latency_denominators_ok
        and _safe_float(shadow_metrics.get("candidate_warm_p99_control_ratio"), default=math.inf) <= args.max_warm_p99_ratio,
        "answer_hygiene_pass": answer_report.get("decision") == "candidate_answer_hygiene_pass",
        "answer_hygiene_for_location_locked": (answer_report.get("scope") or {}).get("forced_gate_retriever")
        == RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
        "answer_hygiene_checks_pass": bool(answer_checks) and all(value is True for value in answer_checks.values()),
        "ablation_candidate_present": bool(_candidate_metrics(ablation_report)),
        "ablation_overall_r10_ge_control": _safe_float(ablation.get("candidate_recall_at_10"))
        >= _safe_float(ablation.get("control_recall_at_10")),
        "ablation_exact_r10_gate": _safe_float(ablation.get("candidate_exact_recall_at_10")) >= args.min_exact_recall_at_10,
        "ablation_validity_r10_ge_control": _safe_float(ablation.get("candidate_validity_recall_at_10"))
        >= _safe_float(ablation.get("control_validity_recall_at_10")),
        "ablation_wrong_top1_zero": ablation.get("candidate_wrong_top1_exact_citation_count") == 0,
        "ablation_pass_to_fail_zero": ablation.get("candidate_pass_to_fail_regression_count") == 0,
        "ablation_validity_regression_zero": ablation.get("candidate_validity_regression_count") == 0,
        "ablation_warm_p99_ratio_gate": _safe_float(ablation.get("candidate_warm_latency_p99_control_ratio"), default=math.inf)
        <= args.max_ablation_warm_p99_ratio,
        "rollback_rehearsal_pass": rollback.get("passed") is True,
        "source_artifact_redaction_pass": source_redaction.get("passed") is True,
        "owner_approval_valid": owner_approval.get("valid") is True,
    }
    technical_checks = {key: value for key, value in checks.items() if key != "owner_approval_valid"}
    if not checks["rollback_rehearsal_pass"]:
        decision = DECISION_ROLLBACK_REQUIRED
    elif not all(technical_checks.values()):
        decision = DECISION_BLOCKED
    elif owner_approval.get("present") and not owner_approval.get("valid"):
        decision = DECISION_BLOCKED
    elif checks["owner_approval_valid"]:
        decision = DECISION_READY
    else:
        decision = DECISION_KEEP_SHADOW
    return {
        "campaign": CAMPAIGN,
        "decision": decision,
        "git": {"commit": git_value("rev-parse", "HEAD"), "branch": git_value("rev-parse", "--abbrev-ref", "HEAD")},
        "scope": {
            "production_default_changed": False,
            "default_retriever": RETRIEVER_BM25_SAFE_ROUTER,
            "control_retriever": RETRIEVER_BM25_SAFE_ROUTER,
            "rollback_retriever": RETRIEVER_BM25_SAFE_ROUTER,
            "candidate_retriever": RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
            "hybrid_vector_status": "design_only",
            "live_canary_started": False,
        },
        "config": config.to_dict(),
        "owner_approval": owner_approval,
        "checks": checks,
        "metrics": {
            "shadow": {
                "control_recall_at_10": shadow_metrics.get("control_recall_at_10"),
                "candidate_recall_at_10": shadow_metrics.get("candidate_recall_at_10"),
                "candidate_exact_recall_at_10": (candidate_by_type.get("exact_citation_lookup") or {}).get("recall_at_10"),
                "candidate_validity_recall_at_10": (candidate_by_type.get("validity_lookup") or {}).get("recall_at_10"),
                "wrong_top1_exact_citation_count": shadow_metrics.get("wrong_top1_exact_citation_count"),
                "pass_to_fail_regression_count": shadow_metrics.get("pass_to_fail_regression_count"),
                "validity_regression_count": shadow_metrics.get("validity_regression_count"),
                "source_verification_pass_rate": shadow_metrics.get("source_verification_pass_rate"),
                "candidate_warm_p95_control_ratio": shadow_metrics.get("candidate_warm_p95_control_ratio"),
                "candidate_warm_p99_control_ratio": shadow_metrics.get("candidate_warm_p99_control_ratio"),
            },
            "ablation": ablation,
        },
        "thresholds": {
            "min_exact_recall_at_10": args.min_exact_recall_at_10,
            "max_warm_p95_ratio": args.max_warm_p95_ratio,
            "max_warm_p99_ratio": args.max_warm_p99_ratio,
            "max_ablation_warm_p99_ratio": args.max_ablation_warm_p99_ratio,
        },
        "rollback_check": rollback,
        "redaction_scan": source_redaction,
        "candidate_vs_control_rows": safe_rows,
        "regression_rows": _regression_rows(safe_rows),
        "source_artifacts": {
            "shadow_report": str(args.shadow_report),
            "shadow_runs": str(args.shadow_runs),
            "answer_hygiene_report": str(args.answer_hygiene_report),
            "ablation_report": str(args.ablation_report),
        },
    }


def write_artifacts(out_dir: Path, report: dict[str, Any]) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    rows = report.pop("candidate_vs_control_rows")
    regressions = report.pop("regression_rows")
    _write_json(out_dir / "report.json", report)
    _write_json(out_dir / "canary_metrics.json", {"decision": report["decision"], "checks": report["checks"], "metrics": report["metrics"]})
    _write_json(out_dir / "latency.json", {"shadow": report["metrics"]["shadow"], "ablation": report["metrics"]["ablation"]})
    _write_json(out_dir / "rollback_check.json", report["rollback_check"])
    _write_json(out_dir / "redaction_scan.json", report["redaction_scan"])
    _write_json(out_dir / "owner_approval.json", report["owner_approval"])
    _write_json(out_dir / "canary_config.json", report["config"])
    _write_jsonl(out_dir / "candidate_vs_control.jsonl", rows)
    _write_jsonl(out_dir / "regressions.jsonl", regressions)
    summary = [
        "# BM25 location-locked canary gate",
        "",
        f"Decision: `{report['decision']}`",
        "",
        "## Scope",
        "",
        "- Production default remains `bm25_safe_router`.",
        "- Candidate is `bm25_validity_location_locked_candidate`.",
        "- Live canary is not started by this gate.",
        "- Hybrid/vector retrieval remains design-only.",
        "",
        "## Metrics",
        "",
    ]
    for key, value in report["metrics"]["shadow"].items():
        summary.append(f"- `shadow.{key}`: `{value}`")
    for key in (
        "control_recall_at_10",
        "candidate_recall_at_10",
        "control_exact_recall_at_10",
        "candidate_exact_recall_at_10",
        "control_validity_recall_at_10",
        "candidate_validity_recall_at_10",
        "candidate_wrong_top1_exact_citation_count",
        "candidate_pass_to_fail_regression_count",
        "candidate_validity_regression_count",
        "candidate_warm_latency_p99_control_ratio",
    ):
        summary.append(f"- `ablation.{key}`: `{report['metrics']['ablation'].get(key)}`")
    summary.extend(["", "## Checks", ""])
    for key, value in report["checks"].items():
        summary.append(f"- `{key}`: `{value}`")
    summary.extend(["", "## Owner Approval", "", f"- `present`: `{report['owner_approval']['present']}`", f"- `valid`: `{report['owner_approval']['valid']}`"])
    (out_dir / "canary_summary.md").write_text("\n".join(summary).rstrip() + "\n", encoding="utf-8")
    report["candidate_vs_control_rows"] = rows
    report["regression_rows"] = regressions


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--shadow-report", type=Path, default=DEFAULT_SHADOW_REPORT)
    parser.add_argument("--shadow-runs", type=Path, default=DEFAULT_SHADOW_RUNS)
    parser.add_argument("--answer-hygiene-report", type=Path, default=DEFAULT_ANSWER_HYGIENE_REPORT)
    parser.add_argument("--ablation-report", type=Path, default=DEFAULT_ABLATION_REPORT)
    parser.add_argument("--owner-approval", type=Path)
    parser.add_argument("--max-traffic-percent", type=float, default=MAX_DEFAULT_TRAFFIC_PERCENT)
    parser.add_argument("--min-exact-recall-at-10", type=float, default=1.0)
    parser.add_argument("--max-warm-p95-ratio", type=float, default=1.05)
    parser.add_argument("--max-warm-p99-ratio", type=float, default=1.25)
    parser.add_argument("--max-ablation-warm-p99-ratio", type=float, default=1.25)
    parser.add_argument("--candidate-disabled", action="store_true")
    parser.add_argument("--kill-switch", action="store_true")
    parser.add_argument("--ci", action="store_true")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    report = build_report(args)
    write_artifacts(args.out_dir, report)
    output_scan = scan_artifacts([args.out_dir])
    combined_scan = {
        **report["redaction_scan"],
        "output_scan": output_scan,
        "passed": bool(report["redaction_scan"].get("passed")) and bool(output_scan.get("passed")),
        "scanned_files": int(report["redaction_scan"].get("scanned_files") or 0) + int(output_scan.get("scanned_files") or 0),
        "failures": list(report["redaction_scan"].get("failures") or []) + list(output_scan.get("failures") or []),
    }
    report["redaction_scan"] = combined_scan
    if not combined_scan["passed"]:
        report["checks"]["source_artifact_redaction_pass"] = False
        report["decision"] = DECISION_BLOCKED
    write_artifacts(args.out_dir, report)
    if report["decision"] not in VALID_DECISIONS:
        raise ValueError(f"invalid decision: {report['decision']}")
    if args.ci and report["decision"] in {DECISION_BLOCKED, DECISION_ROLLBACK_REQUIRED}:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
