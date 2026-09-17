"""Fail-closed one-shot gate for a sealed holdout; benchmark adapters are explicit."""

from __future__ import annotations

import hashlib
import json
import math
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Mapping

from traffic_eval.holdout_v2.freeze import DEFAULT_PROTOCOL, verify_frozen_bundle


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def preflight_official_run(bundle_dir, current_config: Mapping,
                           *, expected_manifest_sha256: str | None = None,
                           expected_vector_cache_sha256: str | None = None) -> dict:
    root = Path(bundle_dir)
    errors = []
    if not expected_manifest_sha256 or len(expected_manifest_sha256) != 64:
        errors.append("external_manifest_anchor_required")
    if (root / "official-run").exists():
        errors.append("official_run_already_exists")
    if not errors:
        verified = verify_frozen_bundle(root, expected_manifest_sha256=expected_manifest_sha256)
        if not verified["passed"]:
            errors.extend(verified.get("errors", ["bundle_verification_failed"]))
    try:
        manifest = json.loads((root / "frozen" / "manifest.json").read_text(encoding="utf-8"))
        protocol = json.loads((root / "frozen" / "protocol.json").read_text(encoding="utf-8"))
        if _sha(root / "frozen" / "manifest.json") != expected_manifest_sha256:
            errors.append("external_manifest_anchor_mismatch")
        if manifest.get("official_run_count") != 0:
            errors.append("run_count_nonzero")
        if protocol != DEFAULT_PROTOCOL:
            errors.append("protocol_mismatch")
        for key in ("candidate_variant", "retrieval_top_k", "context_chunks", "context_chars",
                    "answer_model", "temperature", "individual_retry_allowed"):
            if current_config.get(key) != protocol.get(key):
                errors.append(f"config_mismatch:{key}")
        if current_config.get("individual_retry_allowed") is not False:
            errors.append("targeted_retry_forbidden")
        vector = current_config.get("vector_cache_sha256")
        if not vector or not expected_vector_cache_sha256 or vector != expected_vector_cache_sha256:
            errors.append("vector_cache_fingerprint_mismatch")
        if current_config.get("corpus_sha256") != manifest.get("corpus_sha256"):
            errors.append("corpus_fingerprint_mismatch")
    except (OSError, ValueError, KeyError, TypeError) as exc:
        errors.append(f"invalid_bundle:{type(exc).__name__}")
    return {"allowed": not errors, "decision": "READY" if not errors else "INVALID_PROTOCOL",
            "errors": errors}


def classify_decision(metrics: Mapping[str, float], thresholds: Mapping[str, float]) -> str:
    if set(thresholds) - set(metrics) or not thresholds:
        return "INVALID_PROTOCOL"
    try:
        if any(not isinstance(v, (float, int)) or not math.isfinite(v) for v in metrics.values()):
            return "INVALID_PROTOCOL"
        if metrics["api_error_rate"] > thresholds["api_error_rate"]:
            return "INVALID_INFRASTRUCTURE_RUN"
        for key, limit in thresholds.items():
            actual = metrics[key]
            if key in {"api_error_rate", "retrieval_latency_ms_p95", "answer_latency_ms_p95",
                       "unsupported_decisive_claim_count"}:
                if actual > limit:
                    return "FAIL_QUALITY"
            elif actual < limit:
                return "FAIL_QUALITY"
        return "PASS_DEMO_CANDIDATE"
    except (KeyError, TypeError):
        return "INVALID_PROTOCOL"


def run_official(bundle_dir, *, current_config: Mapping, expected_manifest_sha256: str,
                 expected_vector_cache_sha256: str | None = None,
                 benchmark: Callable[[Path], Mapping] | None = None) -> dict:
    """Reserve before executing. A crash leaves a consumed reservation, never a retry slot."""
    root = Path(bundle_dir)
    check = preflight_official_run(root, current_config,
                                   expected_manifest_sha256=expected_manifest_sha256,
                                   expected_vector_cache_sha256=expected_vector_cache_sha256)
    if not check["allowed"]:
        return check
    if benchmark is None:
        return {"allowed": False, "decision": "INVALID_PROTOCOL", "errors": ["benchmark_adapter_required"]}
    run_dir = root / "official-run"
    try:
        run_dir.mkdir(exist_ok=False)
    except FileExistsError:
        return {"allowed": False, "decision": "INVALID_PROTOCOL", "errors": ["official_run_already_exists"]}
    started = _now()
    reservation = {"manifest_sha256": expected_manifest_sha256, "started_at": started,
                   "official_run_count": 1, "state": "reserved"}
    (run_dir / "reservation.json").write_text(json.dumps(reservation, sort_keys=True), encoding="utf-8")
    protocol = json.loads((root / "frozen" / "protocol.json").read_text(encoding="utf-8"))
    try:
        result = benchmark(root / "frozen" / "holdout.yaml")
        metrics = {key: result["metrics"][key] for key in protocol["thresholds"]}
        decision = classify_decision(metrics, protocol["thresholds"])
    except (Exception):
        metrics = {}
        decision = "INVALID_INFRASTRUCTURE_RUN"
    payload = {"decision": decision, "metrics": metrics,
               "manifest_sha256": expected_manifest_sha256,
               "holdout_sha256": _sha(root / "frozen" / "holdout.yaml") if (root / "frozen" / "holdout.yaml").exists() else None,
               "model": protocol.get("answer_model"), "started_at": started, "ended_at": _now(),
               "official_run_count": 1, "exit_code": 0 if decision == "PASS_DEMO_CANDIDATE" else 1}
    (run_dir / "decision.json").write_text(json.dumps({"decision": decision, "metrics": metrics}, sort_keys=True), encoding="utf-8")
    (run_dir / "receipt.json").write_text(json.dumps(payload, sort_keys=True), encoding="utf-8")
    return {"allowed": True, **payload}
