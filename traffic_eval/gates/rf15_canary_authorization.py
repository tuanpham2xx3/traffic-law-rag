"""Evidence-driven, fail-closed authorization for an RF15 canary."""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
from typing import Any, Mapping


DEFAULT_EVIDENCE_DIR = Path("data/laws/eval/rf15/authorization")
HOLDOUT_FILENAME = "rf15-holdout-decision.json"
ROLLBACK_FILENAME = "rf15-rollback-drill.json"
APPROVAL_FILENAME = "rf15-canary-approval.json"

_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
_GIT_COMMIT_RE = re.compile(r"^[0-9a-f]{40}$")
_HOLDOUT_FIELDS = frozenset(
    {
        "schema_version",
        "artifact_sha256",
        "release_tuple_sha256",
        "candidate_git_commit",
        "decision",
        "sealed_before_first_run",
        "official_run_count",
        "case_count",
        "passed_count",
        "failure_count",
        "cross_profile_citation_count",
        "cross_leaf_citation_count",
        "policy_terminal_provider_call_count",
        "legal_review_status",
        "review_ref",
    }
)
_ROLLBACK_FIELDS = frozenset(
    {
        "schema_version",
        "artifact_sha256",
        "release_tuple_sha256",
        "candidate_git_commit",
        "rollout_config_fingerprint",
        "decision",
        "rollback_target",
        "elapsed_seconds",
        "safe_route_verified",
        "exact_route_verified",
        "history_verified",
        "drill_ref",
    }
)
_APPROVAL_FIELDS = frozenset(
    {
        "schema_version",
        "artifact_sha256",
        "release_tuple_sha256",
        "candidate_git_commit",
        "rollout_config_fingerprint",
        "holdout_artifact_sha256",
        "rollback_artifact_sha256",
        "max_canary_percent",
        "approved_at",
        "expires_at",
        "legal_owner",
        "release_owner",
    }
)
_OWNER_FIELDS = frozenset({"actor_ref", "decision", "review_ref"})
_FORBIDDEN_KEY_TOKENS = frozenset(
    {
        "answer",
        "api",
        "cookie",
        "email",
        "ip",
        "message",
        "phone",
        "prompt",
        "query",
        "secret",
        "token",
    }
)


def canonical_artifact_sha256(payload: Mapping[str, Any]) -> str:
    safe = {str(key): value for key, value in payload.items() if key != "artifact_sha256"}
    canonical = json.dumps(
        safe,
        ensure_ascii=True,
        allow_nan=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


def _read_artifact(path: Path, expected_fields: frozenset[str]) -> tuple[dict[str, Any] | None, list[str]]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return None, [f"{path.name}:missing_or_unreadable"]
    if not isinstance(payload, dict):
        return None, [f"{path.name}:invalid_object"]
    blockers: list[str] = []
    if set(payload) != expected_fields:
        blockers.append(f"{path.name}:schema_fields_invalid")
    if _contains_forbidden_key(payload):
        blockers.append(f"{path.name}:unsafe_field")
    supplied_hash = payload.get("artifact_sha256")
    if (
        not isinstance(supplied_hash, str)
        or _SHA256_RE.fullmatch(supplied_hash) is None
        or supplied_hash != canonical_artifact_sha256(payload)
    ):
        blockers.append(f"{path.name}:artifact_hash_invalid")
    return payload, blockers


def _contains_forbidden_key(value: object) -> bool:
    if isinstance(value, Mapping):
        for key, child in value.items():
            if not isinstance(key, str):
                return True
            tokens = set(re.sub(r"[^a-z0-9]+", "_", key.casefold()).strip("_").split("_"))
            if tokens & _FORBIDDEN_KEY_TOKENS:
                return True
            if _contains_forbidden_key(child):
                return True
    elif isinstance(value, list):
        return any(_contains_forbidden_key(item) for item in value)
    return False


def _positive_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value > 0


def _zero_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value == 0


def _parse_timestamp(value: object) -> datetime | None:
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return None
    return parsed.astimezone(timezone.utc)


def _owner_valid(value: object) -> bool:
    return bool(
        isinstance(value, Mapping)
        and set(value) == _OWNER_FIELDS
        and isinstance(value.get("actor_ref"), str)
        and value["actor_ref"].strip()
        and value.get("decision") == "approved"
        and isinstance(value.get("review_ref"), str)
        and value["review_ref"].strip()
    )


def build_authorization_report(
    *,
    release_tuple_sha256: str,
    candidate_git_commit: str | None = None,
    evidence_dir: Path = DEFAULT_EVIDENCE_DIR,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Validate independent evidence without manufacturing an approval."""
    blockers: list[str] = []
    if _SHA256_RE.fullmatch(str(release_tuple_sha256 or "")) is None:
        return {
            "decision": "rf15_canary_authorization_blocked",
            "authorized": False,
            "blockers": ["release_tuple_sha256_invalid"],
            "rollout_config_fingerprint": None,
            "candidate_git_commit": None,
            "max_canary_percent": None,
        }
    normalized_candidate_commit = str(candidate_git_commit or "").strip().casefold()
    if _GIT_COMMIT_RE.fullmatch(normalized_candidate_commit) is None:
        blockers.append("candidate_git_commit_invalid")
    holdout, holdout_errors = _read_artifact(
        evidence_dir / HOLDOUT_FILENAME,
        _HOLDOUT_FIELDS,
    )
    rollback, rollback_errors = _read_artifact(
        evidence_dir / ROLLBACK_FILENAME,
        _ROLLBACK_FIELDS,
    )
    approval, approval_errors = _read_artifact(
        evidence_dir / APPROVAL_FILENAME,
        _APPROVAL_FIELDS,
    )
    blockers.extend(holdout_errors)
    blockers.extend(rollback_errors)
    blockers.extend(approval_errors)

    if holdout is not None:
        if holdout.get("schema_version") != "rf15-holdout-decision-v2":
            blockers.append("holdout_schema_invalid")
        if holdout.get("release_tuple_sha256") != release_tuple_sha256:
            blockers.append("holdout_release_tuple_mismatch")
        if holdout.get("candidate_git_commit") != normalized_candidate_commit:
            blockers.append("holdout_candidate_git_commit_mismatch")
        if (
            holdout.get("decision") != "pass"
            or holdout.get("sealed_before_first_run") is not True
            or holdout.get("official_run_count") != 1
            or not _positive_int(holdout.get("case_count"))
            or int(holdout.get("case_count") or 0) < 100
            or holdout.get("passed_count") != holdout.get("case_count")
            or not all(
                _zero_int(holdout.get(field))
                for field in (
                    "failure_count",
                    "cross_profile_citation_count",
                    "cross_leaf_citation_count",
                    "policy_terminal_provider_call_count",
                )
            )
            or holdout.get("legal_review_status") != "approved"
            or not isinstance(holdout.get("review_ref"), str)
            or not holdout["review_ref"].strip()
        ):
            blockers.append("holdout_gate_not_passed")

    rollout_fingerprint: str | None = None
    if rollback is not None:
        fingerprint = rollback.get("rollout_config_fingerprint")
        if isinstance(fingerprint, str) and _SHA256_RE.fullmatch(fingerprint):
            rollout_fingerprint = fingerprint
        else:
            blockers.append("rollback_config_fingerprint_invalid")
        if rollback.get("schema_version") != "rf15-rollback-drill-v2":
            blockers.append("rollback_schema_invalid")
        if rollback.get("release_tuple_sha256") != release_tuple_sha256:
            blockers.append("rollback_release_tuple_mismatch")
        if rollback.get("candidate_git_commit") != normalized_candidate_commit:
            blockers.append("rollback_candidate_git_commit_mismatch")
        elapsed = rollback.get("elapsed_seconds")
        if (
            rollback.get("decision") != "pass"
            or rollback.get("rollback_target") != "bm25_safe_router"
            or isinstance(elapsed, bool)
            or not isinstance(elapsed, (int, float))
            or not 0 <= float(elapsed) <= 300
            or rollback.get("safe_route_verified") is not True
            or rollback.get("exact_route_verified") is not True
            or rollback.get("history_verified") is not True
            or not isinstance(rollback.get("drill_ref"), str)
            or not rollback["drill_ref"].strip()
        ):
            blockers.append("rollback_drill_not_passed")

    approved_max_canary_percent: float | None = None
    if approval is not None:
        if approval.get("schema_version") != "rf15-canary-approval-v2":
            blockers.append("approval_schema_invalid")
        if approval.get("release_tuple_sha256") != release_tuple_sha256:
            blockers.append("approval_release_tuple_mismatch")
        if approval.get("candidate_git_commit") != normalized_candidate_commit:
            blockers.append("approval_candidate_git_commit_mismatch")
        if approval.get("rollout_config_fingerprint") != rollout_fingerprint:
            blockers.append("approval_config_fingerprint_mismatch")
        if (
            holdout is None
            or approval.get("holdout_artifact_sha256") != holdout.get("artifact_sha256")
        ):
            blockers.append("approval_holdout_hash_mismatch")
        if (
            rollback is None
            or approval.get("rollback_artifact_sha256") != rollback.get("artifact_sha256")
        ):
            blockers.append("approval_rollback_hash_mismatch")
        percent = approval.get("max_canary_percent")
        if (
            isinstance(percent, bool)
            or not isinstance(percent, (int, float))
            or not 0 < float(percent) <= 1.0
        ):
            blockers.append("approval_canary_percent_invalid")
        else:
            approved_max_canary_percent = float(percent)
        approved_at = _parse_timestamp(approval.get("approved_at"))
        expires_at = _parse_timestamp(approval.get("expires_at"))
        current = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
        if (
            approved_at is None
            or expires_at is None
            or approved_at > current
            or expires_at <= current
            or expires_at <= approved_at
        ):
            blockers.append("approval_window_invalid")
        legal_owner = approval.get("legal_owner")
        release_owner = approval.get("release_owner")
        if not _owner_valid(legal_owner) or not _owner_valid(release_owner):
            blockers.append("approval_owners_invalid")
        elif legal_owner["actor_ref"] == release_owner["actor_ref"]:
            blockers.append("approval_owner_separation_invalid")

    unique_blockers = sorted(set(blockers))
    return {
        "decision": (
            "rf15_canary_authorization_pass"
            if not unique_blockers
            else "rf15_canary_authorization_blocked"
        ),
        "authorized": not unique_blockers,
        "blockers": unique_blockers,
        "rollout_config_fingerprint": rollout_fingerprint,
        "candidate_git_commit": (
            normalized_candidate_commit
            if _GIT_COMMIT_RE.fullmatch(normalized_candidate_commit)
            else None
        ),
        # Never expose a usable traffic ceiling from an incomplete, expired,
        # mismatched, or tampered approval tuple.
        "max_canary_percent": (
            approved_max_canary_percent if not unique_blockers else None
        ),
    }
