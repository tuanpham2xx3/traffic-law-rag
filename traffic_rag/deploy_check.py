"""Deployment preflight checks used by deploy/daytona/preflight.sh."""

from __future__ import annotations

import argparse
import hmac
import json
import math
import os
import re
from pathlib import Path
from typing import Any, Mapping

from traffic_eval.gates.rf15_canary_authorization import DEFAULT_EVIDENCE_DIR
from traffic_eval.gates.rf15_release_preflight import (
    DEFAULT_MANIFEST,
    build_report as build_rf15_release_report,
    runtime_corpus_inventory_errors,
)
from traffic_eval.rf15_coverage.execution_contract import (
    sha256_canonical_text_file,
)
from traffic_rag.config import RF15Mode, ProductionConfig, load_production_config
from traffic_rag.runtime import PROMPT_VERSION, RUNTIME_VERSION
from traffic_rag.runtime.gemini import load_env_file
from traffic_rag.security.content_encryption import ContentCipher


PLACEHOLDER_MARKERS = ("<", ">", "CHANGE_ME", "REPLACE_ME", "TODO")
RF15_MANIFEST_PATH_ENV = "TRAFFIC_RAG_RF15_RELEASE_MANIFEST_PATH"
RF15_EVIDENCE_DIR_ENV = "TRAFFIC_RAG_RF15_AUTHORIZATION_EVIDENCE_DIR"
RELEASE_GIT_COMMIT_ENV = "TRAFFIC_RAG_RELEASE_GIT_COMMIT"
_FULL_GIT_COMMIT_RE = re.compile(r"^[0-9a-f]{40}$")


def _is_missing(value: str | None) -> bool:
    if value is None or not value.strip():
        return True
    folded = value.casefold()
    return any(marker.casefold() in folded for marker in PLACEHOLDER_MARKERS)


def _error_codes(report: Mapping[str, Any], key: str) -> list[str]:
    values = report.get(key)
    if not isinstance(values, list):
        return []
    return [str(value) for value in values if isinstance(value, str) and value]


def _enforce_rf15_active_runtime_identity(
    config: ProductionConfig,
    report: Mapping[str, Any],
    *,
    runtime_model_id: str,
) -> None:
    if config.rf15_mode not in {RF15Mode.CANARY, RF15Mode.SERVE}:
        return
    sealed = report.get("sealed_runtime_identity")
    if not isinstance(sealed, Mapping):
        raise SystemExit(
            "RF15 active deployment blocked: sealed runtime identity is missing"
        )

    manifest_path = config.corpus_dir / "corpus-manifest.json"
    try:
        observed_manifest_sha = sha256_canonical_text_file(manifest_path)
        observed_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        raise SystemExit(
            "RF15 active deployment blocked: runtime corpus manifest is unreadable"
        ) from None
    if not isinstance(observed_manifest, Mapping):
        raise SystemExit(
            "RF15 active deployment blocked: runtime corpus manifest is invalid"
        )

    mismatches: list[str] = []
    try:
        mismatches.extend(
            runtime_corpus_inventory_errors(
                config.corpus_dir,
                dict(observed_manifest),
            )
        )
    except OSError:
        mismatches.append("runtime_corpus_file_unreadable")
    expected_manifest_sha = sealed.get("corpus_manifest_sha256")
    if (
        not isinstance(expected_manifest_sha, str)
        or not hmac.compare_digest(
            observed_manifest_sha.casefold(),
            expected_manifest_sha.casefold(),
        )
    ):
        mismatches.append("corpus_manifest_sha256")
    if observed_manifest.get("fingerprint") != sealed.get("corpus_fingerprint"):
        mismatches.append("corpus_fingerprint")
    if observed_manifest.get("corpus_version") != sealed.get("corpus_release_id"):
        mismatches.append("corpus_release_id")
    if (
        config.model_id != sealed.get("default_model_id")
        or runtime_model_id != sealed.get("default_model_id")
    ):
        mismatches.append("model_id")
    if RUNTIME_VERSION != sealed.get("runtime_version"):
        mismatches.append("runtime_version")
    if PROMPT_VERSION != sealed.get("prompt_version"):
        mismatches.append("prompt_version")
    if mismatches:
        raise SystemExit(
            "RF15 active deployment blocked: runtime identity mismatch: "
            + ", ".join(sorted(mismatches))
        )


def enforce_rf15_deployment_authorization(
    config: ProductionConfig,
    report: Mapping[str, Any],
    *,
    release_git_commit: str | None,
    runtime_model_id: str | None = None,
) -> None:
    """Fail closed without treating missing approval as a semantic failure."""

    semantic_errors = _error_codes(report, "semantic_errors")
    if "semantic_errors" not in report:
        semantic_errors = [
            error
            for error in _error_codes(report, "errors")
            if error != "git_commit_mismatch"
        ]
    if semantic_errors:
        raise SystemExit(
            "RF15 semantic release preflight blocked: "
            + ", ".join(sorted(set(semantic_errors)))
        )

    # OFF and SHADOW cannot serve RF15 output. They still require all semantic
    # hashes/contracts above, but an extracted archive need not carry .git or
    # external approval files.
    if config.rf15_mode in {RF15Mode.OFF, RF15Mode.SHADOW}:
        return
    _enforce_rf15_active_runtime_identity(
        config,
        report,
        runtime_model_id=str(runtime_model_id or config.model_id),
    )

    normalized_commit = str(release_git_commit or "").strip().casefold()
    reported_candidate = report.get("candidate_git_commit")
    if (
        _FULL_GIT_COMMIT_RE.fullmatch(normalized_commit) is None
        or report.get("release_identity_attested") is not True
        or not isinstance(reported_candidate, str)
        or not hmac.compare_digest(reported_candidate.casefold(), normalized_commit)
    ):
        raise SystemExit(
            "RF15 active deployment blocked: exact release identity is not attested"
        )

    authorization = report.get("authorization")
    if (
        report.get("canary_authorized") is not True
        or not isinstance(authorization, Mapping)
        or authorization.get("authorized") is not True
    ):
        blockers = (
            _error_codes(authorization, "blockers")
            if isinstance(authorization, Mapping)
            else []
        )
        suffix = f": {', '.join(sorted(set(blockers)))}" if blockers else ""
        raise SystemExit(f"RF15 active deployment is not authorized{suffix}")
    authorized_candidate = authorization.get("candidate_git_commit")
    if (
        not isinstance(authorized_candidate, str)
        or not hmac.compare_digest(authorized_candidate.casefold(), normalized_commit)
    ):
        raise SystemExit(
            "RF15 active deployment blocked: approval candidate commit mismatch"
        )

    approved_fingerprint = authorization.get("rollout_config_fingerprint")
    if (
        not isinstance(approved_fingerprint, str)
        or not hmac.compare_digest(
            approved_fingerprint.casefold(),
            config.rf15_config_fingerprint.casefold(),
        )
    ):
        raise SystemExit(
            "RF15 active deployment blocked: rollout config fingerprint mismatch"
        )

    approved_percent = authorization.get("max_canary_percent")
    if (
        isinstance(approved_percent, bool)
        or not isinstance(approved_percent, (int, float))
        or not math.isfinite(float(approved_percent))
        or float(approved_percent) <= 0
    ):
        raise SystemExit(
            "RF15 active deployment blocked: approved traffic ceiling is invalid"
        )
    requested_percent = float(config.rf15_canary_percent)
    ceiling = float(approved_percent)
    if config.rf15_mode == RF15Mode.SERVE and ceiling < 100.0:
        raise SystemExit(
            "RF15 serve deployment requires a separate 100-percent authorization; "
            "an initial canary approval cannot authorize serve"
        )
    if requested_percent > ceiling:
        raise SystemExit(
            "RF15 active deployment blocked: requested traffic exceeds approval"
        )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--env-file", type=Path, required=True)
    parser.add_argument("--rf15-manifest", type=Path)
    parser.add_argument("--rf15-evidence-dir", type=Path)
    parser.add_argument("--release-git-commit")
    args = parser.parse_args(argv)
    env = load_env_file(args.env_file)
    app_mode = env.get("TRAFFIC_RAG_APP_MODE", "production").strip().casefold()
    history_backend = env.get("TRAFFIC_RAG_HISTORY_BACKEND", "").strip().casefold()
    if not history_backend:
        history_backend = (
            "supabase"
            if env.get("TRAFFIC_RAG_HISTORY_ENABLED", "").casefold() in {"1", "true", "yes", "on"}
            else "disabled"
        )
    required = [
        "GEMINI_API_KEYS",
        "TRAFFIC_RAG_SESSION_SECRET",
        "TRAFFIC_RAG_TURNSTILE_SECRET",
        "TRAFFIC_RAG_CF_ACCESS_OWNER_EMAIL",
        "TRAFFIC_RAG_CF_ACCESS_ISSUER",
        "TRAFFIC_RAG_CF_ACCESS_AUDIENCE",
        "TRAFFIC_RAG_CF_ACCESS_JWKS_URL",
        "TELEGRAM_BOT_TOKEN",
        "TELEGRAM_ALERT_CHAT_ID",
    ]
    if app_mode == "demo_ip":
        required.extend(
            (
                "TRAFFIC_RAG_DEMO_IDENTITY_SECRET",
                "TRAFFIC_RAG_CHAT_ENCRYPTION_KEY",
            )
        )
    elif history_backend == "supabase":
        required.extend(
            (
                "TRAFFIC_RAG_SUPABASE_SERVICE_ROLE_KEY",
                "TRAFFIC_RAG_CHAT_ENCRYPTION_KEY",
            )
        )
    missing = [name for name in required if _is_missing(env.get(name))]
    if missing:
        raise SystemExit(f"missing required production values: {', '.join(missing)}")
    if history_backend != "disabled":
        try:
            ContentCipher.from_base64(
                env["TRAFFIC_RAG_CHAT_ENCRYPTION_KEY"],
                key_version=int(env.get("TRAFFIC_RAG_CHAT_ENCRYPTION_KEY_VERSION", "1")),
            )
        except Exception as exc:
            raise SystemExit("invalid TRAFFIC_RAG_CHAT_ENCRYPTION_KEY") from exc
    production_env = dict(env)
    production_env["TRAFFIC_RAG_ENV"] = "production"
    config = load_production_config(production_env)
    env_manifest_path = str(env.get(RF15_MANIFEST_PATH_ENV, "")).strip()
    env_evidence_dir = str(env.get(RF15_EVIDENCE_DIR_ENV, "")).strip()
    manifest_path = (
        args.rf15_manifest
        or (Path(env_manifest_path) if env_manifest_path else DEFAULT_MANIFEST)
    )
    evidence_dir = (
        args.rf15_evidence_dir
        or (Path(env_evidence_dir) if env_evidence_dir else DEFAULT_EVIDENCE_DIR)
    )
    release_git_commit = (
        args.release_git_commit
        or os.environ.get(RELEASE_GIT_COMMIT_ENV)
        or env.get(RELEASE_GIT_COMMIT_ENV)
    )
    report = build_rf15_release_report(
        manifest_path,
        evidence_dir=evidence_dir,
        runtime_git_commit=release_git_commit,
    )
    enforce_rf15_deployment_authorization(
        config,
        report,
        release_git_commit=release_git_commit,
        runtime_model_id=(
            str(env.get("GEMINI_PRIMARY_MODEL", "")).strip()
            or config.model_id
        ),
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
