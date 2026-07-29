from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path

from traffic_eval.gates.rf15_canary_authorization import (
    APPROVAL_FILENAME,
    HOLDOUT_FILENAME,
    ROLLBACK_FILENAME,
    build_authorization_report,
    canonical_artifact_sha256,
)


RELEASE_TUPLE = "1" * 64
ROLLOUT_CONFIG = "2" * 64
CANDIDATE_COMMIT = "a" * 40
NOW = datetime(2026, 7, 30, tzinfo=timezone.utc)


def _write(path: Path, payload: dict) -> dict:
    finalized = dict(payload)
    finalized["artifact_sha256"] = canonical_artifact_sha256(finalized)
    path.write_text(
        json.dumps(finalized, ensure_ascii=False, sort_keys=True),
        encoding="utf-8",
    )
    return finalized


def _valid_evidence(root: Path) -> tuple[dict, dict, dict]:
    root.mkdir(exist_ok=True)
    holdout = _write(
        root / HOLDOUT_FILENAME,
        {
            "schema_version": "rf15-holdout-decision-v2",
            "release_tuple_sha256": RELEASE_TUPLE,
            "candidate_git_commit": CANDIDATE_COMMIT,
            "decision": "pass",
            "sealed_before_first_run": True,
            "official_run_count": 1,
            "case_count": 100,
            "passed_count": 100,
            "failure_count": 0,
            "cross_profile_citation_count": 0,
            "cross_leaf_citation_count": 0,
            "policy_terminal_provider_call_count": 0,
            "legal_review_status": "approved",
            "review_ref": "legal-review-2026-07-29",
        },
    )
    rollback = _write(
        root / ROLLBACK_FILENAME,
        {
            "schema_version": "rf15-rollback-drill-v2",
            "release_tuple_sha256": RELEASE_TUPLE,
            "candidate_git_commit": CANDIDATE_COMMIT,
            "rollout_config_fingerprint": ROLLOUT_CONFIG,
            "decision": "pass",
            "rollback_target": "bm25_safe_router",
            "elapsed_seconds": 120,
            "safe_route_verified": True,
            "exact_route_verified": True,
            "history_verified": True,
            "drill_ref": "ops-drill-2026-07-29",
        },
    )
    approval = _write(
        root / APPROVAL_FILENAME,
        {
            "schema_version": "rf15-canary-approval-v2",
            "release_tuple_sha256": RELEASE_TUPLE,
            "candidate_git_commit": CANDIDATE_COMMIT,
            "rollout_config_fingerprint": ROLLOUT_CONFIG,
            "holdout_artifact_sha256": holdout["artifact_sha256"],
            "rollback_artifact_sha256": rollback["artifact_sha256"],
            "max_canary_percent": 1.0,
            "approved_at": "2026-07-29T00:00:00Z",
            "expires_at": "2026-08-05T00:00:00Z",
            "legal_owner": {
                "actor_ref": "legal-owner-a",
                "decision": "approved",
                "review_ref": "legal-review-2026-07-29",
            },
            "release_owner": {
                "actor_ref": "release-owner-b",
                "decision": "approved",
                "review_ref": "release-review-2026-07-29",
            },
        },
    )
    return holdout, rollback, approval


def test_missing_external_evidence_never_authorizes_canary(tmp_path: Path) -> None:
    report = build_authorization_report(
        release_tuple_sha256=RELEASE_TUPLE,
        candidate_git_commit=CANDIDATE_COMMIT,
        evidence_dir=tmp_path,
        now=NOW,
    )

    assert report["authorized"] is False
    assert report["decision"] == "rf15_canary_authorization_blocked"
    assert len(report["blockers"]) == 3


def test_exact_reviewed_evidence_tuple_authorizes_only_initial_one_percent(
    tmp_path: Path,
) -> None:
    _valid_evidence(tmp_path)

    report = build_authorization_report(
        release_tuple_sha256=RELEASE_TUPLE,
        candidate_git_commit=CANDIDATE_COMMIT,
        evidence_dir=tmp_path,
        now=NOW,
    )

    assert report == {
        "decision": "rf15_canary_authorization_pass",
        "authorized": True,
        "blockers": [],
        "rollout_config_fingerprint": ROLLOUT_CONFIG,
        "candidate_git_commit": CANDIDATE_COMMIT,
        "max_canary_percent": 1.0,
    }


def test_tuple_drift_and_expired_approval_fail_closed(tmp_path: Path) -> None:
    _valid_evidence(tmp_path)

    mismatched = build_authorization_report(
        release_tuple_sha256="3" * 64,
        candidate_git_commit=CANDIDATE_COMMIT,
        evidence_dir=tmp_path,
        now=NOW,
    )
    expired = build_authorization_report(
        release_tuple_sha256=RELEASE_TUPLE,
        candidate_git_commit=CANDIDATE_COMMIT,
        evidence_dir=tmp_path,
        now=datetime(2026, 8, 6, tzinfo=timezone.utc),
    )

    assert mismatched["authorized"] is False
    assert "holdout_release_tuple_mismatch" in mismatched["blockers"]
    assert "rollback_release_tuple_mismatch" in mismatched["blockers"]
    assert "approval_release_tuple_mismatch" in mismatched["blockers"]
    assert expired["authorized"] is False
    assert "approval_window_invalid" in expired["blockers"]


def test_candidate_commit_drift_fails_all_three_evidence_bindings(
    tmp_path: Path,
) -> None:
    _valid_evidence(tmp_path)

    report = build_authorization_report(
        release_tuple_sha256=RELEASE_TUPLE,
        candidate_git_commit="b" * 40,
        evidence_dir=tmp_path,
        now=NOW,
    )

    assert report["authorized"] is False
    assert "holdout_candidate_git_commit_mismatch" in report["blockers"]
    assert "rollback_candidate_git_commit_mismatch" in report["blockers"]
    assert "approval_candidate_git_commit_mismatch" in report["blockers"]
    assert report["max_canary_percent"] is None


def test_tampering_or_same_owner_approval_fails_closed(tmp_path: Path) -> None:
    _, _, approval = _valid_evidence(tmp_path)
    approval["legal_owner"]["actor_ref"] = approval["release_owner"]["actor_ref"]
    # Deliberately keep the old hash to prove both integrity and separation fail.
    (tmp_path / APPROVAL_FILENAME).write_text(
        json.dumps(approval, ensure_ascii=False),
        encoding="utf-8",
    )

    report = build_authorization_report(
        release_tuple_sha256=RELEASE_TUPLE,
        candidate_git_commit=CANDIDATE_COMMIT,
        evidence_dir=tmp_path,
        now=NOW,
    )

    assert report["authorized"] is False
    assert f"{APPROVAL_FILENAME}:artifact_hash_invalid" in report["blockers"]
    assert "approval_owner_separation_invalid" in report["blockers"]
    assert report["max_canary_percent"] is None
