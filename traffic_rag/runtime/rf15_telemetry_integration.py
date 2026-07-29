"""Safe adapter between RF15 request execution and aggregate telemetry.

This module is intentionally the only production code that translates a
runtime result into the sealed scalar telemetry event.  It never copies raw
query, answer, citation, identity, cookie, token, or provider payload fields.
"""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import re
from typing import Any, Mapping

from traffic_eval.rf15_coverage.execution_contract import (
    sha256_canonical_text_file,
)
from traffic_eval.rf15_coverage.release_identity import (
    rf15_release_tuple_sha256,
)
from traffic_rag.config import ProductionConfig
from traffic_rag.runtime import (
    PROMPT_VERSION,
    RUNTIME_VERSION,
    manifest_fingerprint,
)
from traffic_rag.runtime.rf15_rollout import RF15DecisionContext
from traffic_rag.runtime.rf15_telemetry import (
    EVENT_SCHEMA_VERSION,
    RF15ReleaseFingerprints,
)


SOURCE_PROJECT_ROOT = Path(__file__).resolve().parents[2]
RELEASE_MANIFEST_RELATIVE_PATH = Path(
    "data/laws/eval/rf15/fixtures/rf15_release_manifest.json"
)
DEFAULT_RELEASE_MANIFEST_PATH = (
    SOURCE_PROJECT_ROOT / RELEASE_MANIFEST_RELATIVE_PATH
)
RELEASE_MANIFEST_PATH_ENV = "TRAFFIC_RAG_RF15_RELEASE_MANIFEST_PATH"
RELEASE_ID_ENV = "TRAFFIC_RAG_RELEASE_ID"
RELEASE_COMMIT_ENV = "TRAFFIC_RAG_RELEASE_GIT_COMMIT"
RELEASE_FINGERPRINT_SEMANTICS = (
    "rf15-running-release-manifest-anchor-v1"
)

_RUNNING_RELEASE_DOMAIN = b"traffic-rag:rf15:running-release:v1\0"
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
_COMMIT_RE = re.compile(r"^[0-9a-f]{40}$")
_RELEASE_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{7,127}$")
_PLACEHOLDER_RELEASE_IDS = frozenset(
    {"dev", "development", "local", "none", "test", "unknown"}
)
_PROVIDER_ERROR_CLASSES = frozenset(
    {
        "all_keys_exhausted",
        "provider_budget_exhausted",
        "provider_error",
        "quota_exceeded",
        "rate_limit",
        "timeout",
    }
)
_VERIFIER_FAILURE_CLASSES = frozenset(
    {
        "citation_verification_failed",
        "source_verification_failed",
        "verification_failed",
    }
)


class RF15TelemetrySetupError(RuntimeError):
    """A content-free setup failure safe to expose as an ops reason code."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


def build_rf15_release_fingerprints(
    *,
    config: ProductionConfig,
    runtime: object,
    manifest_path: Path | None = None,
    release_id: str | None = None,
    release_commit: str | None = None,
) -> RF15ReleaseFingerprints:
    """Bind telemetry to the actual deployment and sealed RF15 contract.

    The checked-in release tuple is only a manifest anchor.  The running
    release fingerprint is a domain-separated digest over that anchor plus a
    server-owned deployment commit or release ID; the raw deployment value is
    never returned or persisted.
    """

    resolved_manifest, release_root = _resolve_release_manifest(
        manifest_path
    )
    manifest = _load_release_manifest(resolved_manifest)
    if manifest.get("schema_version") != "rf15-release-manifest-v3":
        raise RF15TelemetrySetupError("release_manifest_schema_invalid")

    supplied_tuple = _sha256(
        manifest.get("release_tuple_sha256"),
        code="release_manifest_tuple_invalid",
    )
    try:
        computed_tuple = rf15_release_tuple_sha256(manifest)
    except (TypeError, ValueError):
        raise RF15TelemetrySetupError("release_manifest_tuple_invalid") from None
    if computed_tuple != supplied_tuple:
        raise RF15TelemetrySetupError("release_manifest_tuple_mismatch")

    profile = _mapping(
        manifest.get("profile_registry"),
        code="profile_registry_identity_missing",
    )
    profile_fingerprint = _sha256(
        profile.get("sha256"),
        code="profile_registry_fingerprint_invalid",
    )
    profile_path = _manifest_file(
        profile.get("path"),
        root=release_root,
        code="profile_registry_path_invalid",
    )
    try:
        actual_profile_fingerprint = sha256_canonical_text_file(profile_path)
    except (OSError, UnicodeError):
        raise RF15TelemetrySetupError("profile_registry_unavailable") from None
    if actual_profile_fingerprint != profile_fingerprint:
        raise RF15TelemetrySetupError("profile_registry_fingerprint_mismatch")

    corpus = _mapping(
        manifest.get("runtime_corpus"),
        code="runtime_corpus_identity_missing",
    )
    declared_corpus = _sha256(
        corpus.get("fingerprint"),
        code="runtime_corpus_fingerprint_invalid",
    )
    corpus_manifest_path = _manifest_file(
        corpus.get("manifest_path"),
        root=release_root,
        code="runtime_corpus_manifest_path_invalid",
    )
    sealed_manifest_sha256 = _sha256(
        corpus.get("manifest_sha256"),
        code="runtime_corpus_manifest_sha256_invalid",
    )
    try:
        actual_manifest_sha256 = sha256_canonical_text_file(
            corpus_manifest_path
        )
        corpus_payload = json.loads(
            corpus_manifest_path.read_text(encoding="utf-8")
        )
    except (OSError, UnicodeError, json.JSONDecodeError):
        raise RF15TelemetrySetupError(
            "runtime_corpus_manifest_unavailable"
        ) from None
    if actual_manifest_sha256 != sealed_manifest_sha256:
        raise RF15TelemetrySetupError(
            "runtime_corpus_manifest_sha256_mismatch"
        )
    if not isinstance(corpus_payload, dict):
        raise RF15TelemetrySetupError("runtime_corpus_manifest_invalid")
    payload_declared_corpus = _sha256(
        corpus_payload.get("fingerprint"),
        code="runtime_corpus_declared_fingerprint_invalid",
    )
    if payload_declared_corpus != declared_corpus:
        raise RF15TelemetrySetupError(
            "runtime_corpus_declared_fingerprint_mismatch"
        )
    expected_runtime_corpus = manifest_fingerprint(corpus_payload)
    actual_corpus = _sha256(
        getattr(runtime, "corpus_fingerprint", None),
        code="runtime_corpus_fingerprint_missing",
    )
    if actual_corpus != expected_runtime_corpus:
        raise RF15TelemetrySetupError("runtime_corpus_fingerprint_mismatch")

    runtime_contract = _mapping(
        manifest.get("runtime"),
        code="runtime_contract_missing",
    )
    if (
        runtime_contract.get("runtime_version") != RUNTIME_VERSION
        or runtime_contract.get("prompt_version") != PROMPT_VERSION
        or runtime_contract.get("default_model_id") != config.model_id
    ):
        raise RF15TelemetrySetupError("runtime_contract_mismatch")

    try:
        rollout_config = config.build_rf15_rollout_config()
    except Exception:
        raise RF15TelemetrySetupError("rollout_config_invalid") from None
    if not rollout_config.is_valid:
        raise RF15TelemetrySetupError("rollout_config_invalid")
    config_fingerprint = _sha256(
        rollout_config.config_fingerprint,
        code="rollout_config_fingerprint_invalid",
    )

    release_fingerprint = _running_release_fingerprint(
        manifest_schema=str(manifest["schema_version"]),
        release_tuple=supplied_tuple,
        release_id=release_id,
        release_commit=release_commit,
    )
    return RF15ReleaseFingerprints(
        release=release_fingerprint,
        config=config_fingerprint,
        corpus=actual_corpus,
        profile=profile_fingerprint,
    )


def build_rf15_observation(
    *,
    decision: RF15DecisionContext,
    result: Mapping[str, Any],
    fingerprints: RF15ReleaseFingerprints,
    latency_ms: float,
    observed_at_ms: int,
) -> dict[str, Any]:
    """Translate one completed RF15 runtime call to the exact scalar schema."""

    if not isinstance(decision, RF15DecisionContext):
        raise TypeError("RF15 decision context required")
    if not isinstance(result, Mapping):
        raise TypeError("RF15 runtime result mapping required")

    eligible = decision.candidate_eligible
    assignment = (
        "none"
        if not eligible
        else (
            "shadow"
            if decision.run_shadow
            else ("candidate" if decision.candidate_assigned else "control")
        )
    )
    meta = _mapping_or_empty(result.get("meta"))
    rollout = _mapping_or_empty(meta.get("rf15_rollout"))
    ok = result.get("ok") is True

    candidate_executed = bool(
        eligible
        and assignment in {"candidate", "shadow"}
        and rollout.get("candidate_executed") is True
    )
    control_executed = bool(
        eligible
        and rollout.get("control_executed") is True
    )
    explicit_rollback = rollout.get("candidate_rollback") is True
    control_served = bool(control_executed and ok)
    candidate_fallback = bool(
        assignment == "candidate" and control_served
    )
    candidate_rollback = bool(
        assignment == "candidate"
        and control_served
        and explicit_rollback
    )
    candidate_served = bool(
        assignment == "candidate"
        and candidate_executed
        and ok
        and not control_served
    )

    source_verdict = _safe_enum_text(result.get("source_verdict"))
    error = _mapping_or_empty(result.get("error"))
    error_class = _safe_enum_text(error.get("class"))
    disposition = _disposition(
        ok=ok,
        status=_safe_enum_text(result.get("status")),
        source_verdict=source_verdict,
        error_class=error_class,
    )
    issues = _rf15_audit_issues(meta)
    unexpected_verifier_failure = bool(
        candidate_executed
        and (
            source_verdict in _VERIFIER_FAILURE_CLASSES
            or error_class in _VERIFIER_FAILURE_CLASSES
            or "leaf_unverified" in issues
            or "branch_verifier_failed" in issues
        )
    )
    candidate_verified = bool(
        candidate_served
        and source_verdict == "passed"
        and not unexpected_verifier_failure
        and not issues
    )

    gemini = _mapping_or_empty(meta.get("gemini"))
    provider_calls = _provider_call_count(meta=meta, gemini=gemini)
    provider_error_class = _safe_enum_text(
        gemini.get("provider_error_class")
    )
    provider_errors = int(
        provider_calls > 0
        and (
            provider_error_class in _PROVIDER_ERROR_CLASSES
            or error_class in _PROVIDER_ERROR_CLASSES
        )
    )

    if not eligible:
        candidate_executed = False
        candidate_served = False
        candidate_verified = False
        control_served = False
        candidate_fallback = False
        candidate_rollback = False
        provider_calls = 0
        provider_errors = 0

    safe_latency = _safe_latency(latency_ms)
    return {
        "schema_version": EVENT_SCHEMA_VERSION,
        "observed_at_ms": _nonnegative_int(observed_at_ms),
        "release_fingerprint": fingerprints.release,
        "config_fingerprint": fingerprints.config,
        "corpus_fingerprint": fingerprints.corpus,
        "profile_fingerprint": fingerprints.profile,
        "eligible": eligible,
        "assignment": assignment,
        "candidate_executed": candidate_executed,
        "candidate_served": candidate_served,
        "candidate_verified": candidate_verified,
        "control_served": control_served,
        "shadow_compared": bool(
            assignment == "shadow"
            and control_served
            and rollout.get("shadow_compared") is True
        ),
        "disposition": disposition,
        "latency_ms": safe_latency,
        "cross_profile_citation_count": int(
            "branch_wrong_evidence_profile" in issues
        ),
        "cross_action_citation_count": int(
            "leaf_action_evidence_unverified" in issues
        ),
        "failed_leaf_borrowed_citation_count": sum(
            code in issues
            for code in (
                "non_answer_leaf_retained_citations",
                "partial_branch_retained_citations",
            )
        ),
        "unexpected_verifier_failure": unexpected_verifier_failure,
        "provider_call_count": provider_calls,
        "provider_error_count": provider_errors,
        "candidate_fallback": candidate_fallback,
        "candidate_rollback": candidate_rollback,
        "upstream_schema_valid": True,
        "upstream_redaction_passed": True,
    }


def _load_release_manifest(path: Path) -> Mapping[str, Any]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        raise RF15TelemetrySetupError("release_manifest_unavailable") from None
    if not isinstance(payload, Mapping):
        raise RF15TelemetrySetupError("release_manifest_invalid")
    return payload


def _running_release_fingerprint(
    *,
    manifest_schema: str,
    release_tuple: str,
    release_id: str | None,
    release_commit: str | None,
) -> str:
    configured_commit = (
        os.environ.get(RELEASE_COMMIT_ENV, "")
        if release_commit is None
        else release_commit
    )
    configured_id = (
        os.environ.get(RELEASE_ID_ENV, "")
        if release_id is None
        else release_id
    )
    if configured_commit:
        material = configured_commit.casefold()
        if _COMMIT_RE.fullmatch(material) is None:
            raise RF15TelemetrySetupError("running_release_commit_invalid")
        kind = "commit"
    else:
        material = configured_id.strip()
        if (
            _RELEASE_ID_RE.fullmatch(material) is None
            or material.casefold() in _PLACEHOLDER_RELEASE_IDS
        ):
            raise RF15TelemetrySetupError("running_release_identity_missing")
        kind = "release_id"
    payload = b"\0".join(
        (
            _RUNNING_RELEASE_DOMAIN,
            manifest_schema.encode("ascii"),
            release_tuple.encode("ascii"),
            kind.encode("ascii"),
            material.encode("utf-8"),
        )
    )
    return hashlib.sha256(payload).hexdigest()


def _resolve_release_manifest(
    configured_path: Path | None,
) -> tuple[Path, Path]:
    raw_env = os.environ.get(RELEASE_MANIFEST_PATH_ENV, "").strip()
    if configured_path is not None:
        candidates = (Path(configured_path),)
    elif raw_env:
        candidates = (Path(raw_env),)
    else:
        candidates = (
            Path.cwd() / RELEASE_MANIFEST_RELATIVE_PATH,
            DEFAULT_RELEASE_MANIFEST_PATH,
        )
    for candidate in candidates:
        try:
            path = candidate.resolve()
        except OSError:
            continue
        root = _release_root_for_manifest(path)
        if root is not None and path.is_file():
            return path, root
    raise RF15TelemetrySetupError("release_manifest_unavailable")


def _release_root_for_manifest(path: Path) -> Path | None:
    relative_parts = RELEASE_MANIFEST_RELATIVE_PATH.parts
    if len(path.parts) <= len(relative_parts):
        return None
    if tuple(path.parts[-len(relative_parts) :]) != relative_parts:
        return None
    root = path
    for _ in relative_parts:
        root = root.parent
    try:
        if (root / RELEASE_MANIFEST_RELATIVE_PATH).resolve() != path:
            return None
    except OSError:
        return None
    return root


def _manifest_file(value: Any, *, root: Path, code: str) -> Path:
    if not isinstance(value, str) or not value.strip():
        raise RF15TelemetrySetupError(code)
    try:
        path = (root / value).resolve()
        path.relative_to(root.resolve())
    except (OSError, ValueError):
        raise RF15TelemetrySetupError(code) from None
    if not path.is_file():
        raise RF15TelemetrySetupError(code)
    return path


def _mapping(value: Any, *, code: str) -> Mapping[str, Any]:
    if not isinstance(value, Mapping):
        raise RF15TelemetrySetupError(code)
    return value


def _mapping_or_empty(value: Any) -> Mapping[str, Any]:
    return value if isinstance(value, Mapping) else {}


def _sha256(value: Any, *, code: str) -> str:
    rendered = value.casefold() if isinstance(value, str) else ""
    if _SHA256_RE.fullmatch(rendered) is None:
        raise RF15TelemetrySetupError(code)
    return rendered


def _safe_enum_text(value: Any) -> str:
    if not isinstance(value, str) or len(value) > 64:
        return ""
    return value.casefold()


def _bounded_count(value: Any) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        return 0
    return min(max(0, value), 10_000)


def _provider_call_count(
    *,
    meta: Mapping[str, Any],
    gemini: Mapping[str, Any],
) -> int:
    """Prefer the aggregate count, otherwise sum bounded leaf trace counts."""

    aggregate = gemini.get("provider_attempts")
    if isinstance(aggregate, int) and not isinstance(aggregate, bool):
        return _bounded_count(aggregate)
    total = 0
    found = False
    for section_name in ("rf15", "rf15_mi"):
        section = _mapping_or_empty(meta.get(section_name))
        trace = section.get("execution_trace")
        if not isinstance(trace, (list, tuple)):
            continue
        for row in trace[:100]:
            if not isinstance(row, Mapping):
                continue
            output = _mapping_or_empty(row.get("output"))
            value = output.get("leaf_provider_attempts")
            if isinstance(value, int) and not isinstance(value, bool):
                total += _bounded_count(value)
                found = True
                if total >= 10_000:
                    return 10_000
    return min(total, 10_000) if found else 0


def _safe_latency(value: Any) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return 0.0
    rendered = float(value)
    if rendered < 0.0 or rendered != rendered or rendered == float("inf"):
        return 0.0
    return min(rendered, 86_400_000.0)


def _nonnegative_int(value: Any) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError("nonnegative integer required")
    return value


def _disposition(
    *,
    ok: bool,
    status: str,
    source_verdict: str,
    error_class: str,
) -> str:
    if (
        status == "needs_clarification"
        or source_verdict == "clarification_required"
    ):
        return "clarify"
    if source_verdict == "unsupported_scope":
        return "unsupported"
    if status == "refused":
        return "refuse"
    if not ok:
        return "error" if error_class or status else "no_response"
    if status in {"completed", "processing"} or source_verdict:
        return "answered"
    return "no_response"


def _rf15_audit_issues(meta: Mapping[str, Any]) -> frozenset[str]:
    issues: set[str] = set()
    for section_name in ("rf15", "rf15_mi"):
        section = _mapping_or_empty(meta.get(section_name))
        audit = _mapping_or_empty(section.get("leaf_audit"))
        values = audit.get("issues")
        if not isinstance(values, (list, tuple)):
            continue
        for value in values[:100]:
            if isinstance(value, str) and len(value) <= 64:
                issues.add(value)
    return frozenset(issues)
