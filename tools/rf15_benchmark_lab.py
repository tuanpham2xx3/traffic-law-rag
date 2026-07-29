"""Attested loopback-only RF15 benchmark Lab.

This process is deliberately not a product API or UI.  It has exactly two
application routes:

* ``GET /benchmark-info`` returns secret-free capacity and release
  attestations consumed by ``rf15_live_gemini_benchmark.py``.
* ``POST /chat`` accepts one query with an empty context and returns an
  allowlisted benchmark envelope.

Provider keys are read once from a local env file at startup.  They are never
accepted through HTTP, returned in responses, included in reprs, or written to
reports.  The process refuses to start from a dirty or release-drifted checkout.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import sys
import threading
import time
from pathlib import Path
from typing import Any, Callable, Mapping, Sequence

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse

from tools.rf15_live_gemini_benchmark import (
    DEFAULT_RELEASE_MANIFEST,
    ReleaseBundle,
    load_release_bundle,
)
from traffic_rag.config import ProductionConfig
from traffic_rag.runtime import (
    PROMPT_VERSION,
    RUNTIME_VERSION,
    ProductionRuntime,
)
from traffic_rag.runtime.gemini import (
    GeminiRuntime,
    GeminiRuntimeConfig,
    parse_key_pool,
)
from traffic_rag.runtime.rf15_rollout import (
    RF15CandidateEligibility,
    RF15Mode,
    RF15RolloutConfig,
    decide_rf15_rollout,
)


LOOPBACK_HOST = "127.0.0.1"
DEFAULT_PORT = 8910
DEFAULT_KEYS_ENV = ROOT / "config/gemini.keys.env"
DEFAULT_STATE_PATH = ROOT / "state/rf15-benchmark-lab.sqlite3"
MAX_MESSAGE_CHARS = 16_000
MAX_RPM_PER_KEY = 15
MAX_SAFE_ID_CHARS = 256
MAX_SAFE_ID_LIST_ITEMS = 64
MAX_SAFE_LEAF_ITEMS = 8
MAX_SAFE_TRACE_ITEMS = 128
_INDEXED_KEY_NAME = re.compile(r"^GEMINI_API_KEY_(\d+)$")
_SAFE_ID = re.compile(
    rf"^[A-Za-z0-9][A-Za-z0-9_.:/-]{{0,{MAX_SAFE_ID_CHARS - 1}}}$"
)
_PROVIDER_FAILURE_CLASSES = frozenset(
    {
        "all_keys_exhausted",
        "local_usage_threshold",
        "malformed_response",
        "provider_budget_exhausted",
        "provider_error",
        "quota_exceeded",
        "rate_limit",
        "timeout",
    }
)
_KEY_ENV_NAMES = frozenset(
    {"GEMINI_API_KEYS", "GEMINI_API_KEY", "GOOGLE_API_KEY"}
)
_LAB_RF15_ENV = {
    "TRAFFIC_RAG_RF15_ENABLED": "false",
    "TRAFFIC_RAG_RF15_SHADOW_MODE": "true",
    "TRAFFIC_RAG_RF15_MAX_SCENARIOS": "2",
    "TRAFFIC_RAG_RF15_KILL_SWITCH": "true",
    "TRAFFIC_RAG_RF15_LLM_SLOTS_ENABLED": "false",
    "TRAFFIC_RAG_RF15_LLM_SLOTS_SHADOW": "true",
    "TRAFFIC_RAG_RF15_LLM_SLOTS_KILL_SWITCH": "true",
}


class LabRequestError(ValueError):
    """Safe request-validation failure with no raw request material."""


def parse_key_indices(raw: str) -> tuple[int, ...]:
    try:
        values = tuple(
            int(item.strip()) for item in str(raw).split(",") if item.strip()
        )
    except ValueError as exc:
        raise ValueError(
            "key indices must be comma-separated positive integers"
        ) from exc
    if (
        not values
        or any(value < 1 for value in values)
        or len(set(values)) != len(values)
    ):
        raise ValueError("key indices must be unique positive integers")
    return values


def _read_key_values(path: Path) -> dict[str, str]:
    if not path.is_file():
        raise ValueError("local Gemini key env file is unavailable")
    values: dict[str, str] = {}
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeDecodeError) as exc:
        raise ValueError("local Gemini key env file is unreadable") from exc
    for raw_line in lines:
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        name, value = line.split("=", 1)
        name = name.strip()
        if name not in _KEY_ENV_NAMES and not _INDEXED_KEY_NAME.fullmatch(name):
            continue
        rendered = value.strip().strip('"').strip("'")
        if rendered:
            values[name] = rendered
    return values


def load_selected_keys(path: Path, indices: Sequence[int]) -> tuple[str, ...]:
    """Load a selected 1-based key subset without exporting it to the process."""

    if (
        not indices
        or any(
            isinstance(index, bool) or not isinstance(index, int) or index < 1
            for index in indices
        )
        or len(set(indices)) != len(indices)
    ):
        raise ValueError("key indices must be unique positive integers")
    values = _read_key_values(path)
    raw_pool = (
        values.get("GEMINI_API_KEYS")
        or values.get("GEMINI_API_KEY")
        or values.get("GOOGLE_API_KEY")
    )
    if raw_pool:
        raw_items = tuple(
            item.strip()
            for item in raw_pool.replace(";", ",").replace("\n", ",").split(",")
            if item.strip()
        )
        pool = parse_key_pool(raw_pool)
        if len(raw_items) != len(pool):
            raise ValueError("local Gemini key pool contains duplicate entries")
    else:
        indexed = sorted(
            (
                int(match.group(1)),
                value,
            )
            for name, value in values.items()
            if (match := _INDEXED_KEY_NAME.fullmatch(name))
        )
        if indexed and [index for index, _value in indexed] != list(
            range(1, len(indexed) + 1)
        ):
            raise ValueError("indexed Gemini key pool must be contiguous")
        pool = tuple(value for _index, value in indexed)
    if not pool:
        raise ValueError("local Gemini key pool is empty")
    if len(set(pool)) != len(pool):
        raise ValueError("local Gemini key pool contains duplicate entries")
    if any(index > len(pool) for index in indices):
        raise ValueError("requested key index is outside the local key pool")
    return tuple(pool[index - 1] for index in indices)


class KeyAwarePerKeyRateGate:
    """Reserve independent provider-call slots at no more than 15 RPM/key."""

    def __init__(
        self,
        api_keys: Sequence[str],
        *,
        rpm_per_key: int = MAX_RPM_PER_KEY,
        monotonic: Callable[[], float] = time.monotonic,
        sleeper: Callable[[float], None] = time.sleep,
    ) -> None:
        keys = tuple(api_keys)
        if (
            not keys
            or any(not isinstance(key, str) or not key for key in keys)
            or len(set(keys)) != len(keys)
        ):
            raise ValueError("rate gate requires a unique nonempty key pool")
        if (
            isinstance(rpm_per_key, bool)
            or not isinstance(rpm_per_key, int)
            or not 1 <= rpm_per_key <= MAX_RPM_PER_KEY
        ):
            raise ValueError("rpm-per-key must be between 1 and 15")
        self._allowed_keys = frozenset(keys)
        self._rpm_per_key = rpm_per_key
        self._interval_seconds = 60.0 / rpm_per_key
        self._monotonic = monotonic
        self._sleeper = sleeper
        self._lock = threading.Lock()
        self._next_slot: dict[str, float] = {}
        self._total_calls = 0

    def __repr__(self) -> str:
        return (
            "KeyAwarePerKeyRateGate("
            f"key_count={len(self._allowed_keys)}, "
            f"rpm_per_key={self._rpm_per_key})"
        )

    @property
    def key_count(self) -> int:
        return len(self._allowed_keys)

    @property
    def rpm_per_key(self) -> int:
        return self._rpm_per_key

    def snapshot_calls(self) -> int:
        with self._lock:
            return self._total_calls

    def __call__(self, api_key: str) -> None:
        with self._lock:
            if api_key not in self._allowed_keys:
                raise RuntimeError("provider key was not selected at startup")
            now = self._monotonic()
            reserved_at = max(now, self._next_slot.get(api_key, now))
            self._next_slot[api_key] = reserved_at + self._interval_seconds
            self._total_calls += 1
        wait_seconds = max(0.0, reserved_at - now)
        if wait_seconds:
            self._sleeper(wait_seconds)


def _require_clean_release(bundle: ReleaseBundle) -> None:
    if bundle.runtime.get("dirty") is not False:
        raise ValueError("RF15 benchmark Lab requires dirty=false")
    expected_runtime = bundle.release_tuple["runtime"]
    if RUNTIME_VERSION != expected_runtime["runtime_version"]:
        raise ValueError("RF15 benchmark runtime version drift")
    if PROMPT_VERSION != expected_runtime["prompt_version"]:
        raise ValueError("RF15 benchmark prompt version drift")


def _build_serve_decision(bundle: ReleaseBundle):
    config = RF15RolloutConfig.sealed(
        mode=RF15Mode.SERVE,
        canary_percent=100.0,
        kill_switch=False,
        config_version=f"rf15-benchmark-{str(bundle.runtime['commit'])[:12]}",
        rollout_step="rf15:benchmark:serve",
    )
    owner_hmac = hashlib.sha256(
        b"traffic-rag:rf15:benchmark-lab-owner:v1"
    ).hexdigest()
    assignment_material = hashlib.sha256(
        (
            "traffic-rag:rf15:benchmark-lab-assignment:v1\0"
            + bundle.release_tuple_sha256
        ).encode("ascii")
    ).digest()
    decision = decide_rf15_rollout(
        config=config,
        eligibility=RF15CandidateEligibility(reviewed_scope=True),
        owner_hmac=owner_hmac,
        assignment_secret=assignment_material,
    )
    if not decision.serve_candidate or decision.effective_mode != RF15Mode.SERVE:
        raise ValueError("RF15 benchmark SERVE decision could not be sealed")
    return decision


def _safe_id(value: Any) -> str | None:
    if isinstance(value, bool) or not isinstance(value, (str, int)):
        return None
    if isinstance(value, int) and not -(10**18) <= value <= 10**18:
        return None
    rendered = str(value)
    return rendered if _SAFE_ID.fullmatch(rendered) else None


def _safe_id_list(value: Any) -> list[str]:
    if not isinstance(value, (list, tuple)):
        return []
    safe: list[str] = []
    for item in value[:MAX_SAFE_ID_LIST_ITEMS]:
        if not isinstance(item, str):
            continue
        rendered = _safe_id(item)
        if rendered is not None:
            safe.append(rendered)
    return safe


def _safe_strings(value: Any) -> list[str]:
    return _safe_id_list(value)


def _safe_nonnegative_int(value: Any) -> int | None:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        return None
    return min(value, 1_000_000)


def _safe_latency_ms(value: Any) -> int | float | None:
    if (
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not math.isfinite(value)
        or value < 0
        or value > 600_000
    ):
        return None
    return value


def _safe_leaf_rows(details: Mapping[str, Any]) -> list[dict[str, Any]]:
    leaves = details.get("leaf_provenance") or details.get("branches") or []
    if not isinstance(leaves, (list, tuple)):
        return []
    safe: list[dict[str, Any]] = []
    for item in leaves[:MAX_SAFE_LEAF_ITEMS]:
        if not isinstance(item, dict):
            continue
        row: dict[str, Any] = {}
        for key in (
            "case_id",
            "scenario_id",
            "issue_id",
            "disposition",
            "evidence_profile_id",
            "source_verdict",
            "action_evidence_verdict",
            "failure_subclass",
            "query_sha256",
            "canonical_query_sha256",
            "retrieval_trace_id",
            "retriever_variant",
        ):
            rendered = _safe_id(item.get(key))
            if key in {"query_sha256", "canonical_query_sha256"} and (
                rendered is None
                or not re.fullmatch(r"[0-9a-f]{64}", rendered)
            ):
                continue
            if rendered is not None:
                row[key] = rendered
        if isinstance(item.get("verifier_pass"), bool):
            row["verifier_pass"] = item["verifier_pass"]
        for key in ("citation_ids", "citations"):
            citation_ids = _safe_id_list(item.get(key))
            if citation_ids:
                row[key] = citation_ids
        safe.append(row)
    return safe


def _trace_facts(details: Mapping[str, Any]) -> dict[str, Any]:
    required_slots: list[str] = []
    scope_classification = ""
    recognized_actions: list[str] = []
    attempted_profile_ids: list[str] = []
    inner_leaf_error_class = ""
    inner_leaf_provider_attempts = 0
    trace_present = False
    events = details.get("execution_trace") or []
    if not isinstance(events, (list, tuple)):
        events = []
    for event in events[:MAX_SAFE_TRACE_ITEMS]:
        if not isinstance(event, dict):
            continue
        trace_present = True
        stage = _safe_id(event.get("stage")) or ""
        output = event.get("output")
        if not isinstance(output, dict):
            output = {}
        if stage == "situation_plan":
            required_slots = _safe_strings(output.get("required_slots"))
        elif stage == "scope_policy":
            scope_classification = (
                _safe_id(output.get("scope_classification")) or ""
            )
        elif stage == "rule_parser":
            action = _safe_id(output.get("violation_type"))
            if action:
                recognized_actions.append(action)
        elif stage == "single_leaf_execution":
            profile_id = _safe_id(output.get("evidence_profile_id"))
            if profile_id:
                attempted_profile_ids.append(profile_id)
        elif stage == "single_leaf_provenance":
            profile_id = _safe_id(output.get("evidence_profile_id"))
            if profile_id:
                attempted_profile_ids.append(profile_id)
            candidate_error = _safe_id(output.get("leaf_source_verdict"))
            if candidate_error in _PROVIDER_FAILURE_CLASSES:
                inner_leaf_error_class = candidate_error
            attempts = _safe_nonnegative_int(
                output.get("leaf_provider_attempts")
            )
            if attempts is not None:
                inner_leaf_provider_attempts = attempts
    return {
        "required_slots": required_slots,
        "scope_classification": scope_classification,
        "recognized_actions": recognized_actions,
        "attempted_profile_ids": list(
            dict.fromkeys(attempted_profile_ids)
        ),
        "inner_leaf_error_class": inner_leaf_error_class,
        "inner_leaf_provider_attempts": inner_leaf_provider_attempts,
        "trace_present": trace_present,
    }


def safe_benchmark_response(
    result: Mapping[str, Any],
    *,
    provider_call_count: int,
    model_id: str,
) -> dict[str, Any]:
    """Project a runtime result onto the harness's secret-free contract."""

    meta = dict(result.get("meta") or {})
    details = dict(meta.get("rf15_mi") or meta.get("rf15") or {})
    leaves = _safe_leaf_rows(details)
    trace = _trace_facts(details)
    retrieval = dict(meta.get("safe_retrieval_diagnostics") or {})
    source = dict(meta.get("source_verification") or {})
    gemini = dict(meta.get("gemini") or {})
    error = dict(result.get("error") or {})
    route_decision = dict(meta.get("route_decision") or {})
    inner_leaf_failure = dict(details.get("inner_leaf_failure") or {})
    citations = _safe_strings(result.get("citations"))
    missing_slots = (
        _safe_strings(details.get("missing_slots"))
        or trace["required_slots"]
    )
    pending = details.get("pending_clarification")
    if not missing_slots and isinstance(pending, dict):
        missing_slots = _safe_strings(pending.get("missing_slots"))
    profile_ids = sorted(
        {
            str(item["evidence_profile_id"])
            for item in leaves
            if item.get("evidence_profile_id")
        }
    )
    attempted_profile_ids = sorted(
        {
            *trace["attempted_profile_ids"],
            *(
                _safe_strings(details.get("attempted_profile_ids"))
            ),
        }
    )
    provider_error_candidate = _safe_id(
        gemini.get("provider_error_class")
        or inner_leaf_failure.get("error_class")
        or trace["inner_leaf_error_class"]
        or ""
    )
    if provider_error_candidate not in _PROVIDER_FAILURE_CLASSES:
        outer_error = _safe_id(error.get("class"))
        provider_error_candidate = (
            outer_error
            if outer_error in _PROVIDER_FAILURE_CLASSES
            else None
        )
    provider_error = provider_error_candidate
    plan_decision = (
        _safe_id(details.get("decision"))
        or _safe_id(details.get("plan_decision"))
        or _safe_id(route_decision.get("rf15_mi"))
        or _safe_id(route_decision.get("rf15"))
    )
    case_count = _safe_nonnegative_int(details.get("case_count"))
    if case_count is None:
        case_count = _safe_nonnegative_int(details.get("branch_count"))
    issue_count = _safe_nonnegative_int(details.get("issue_count"))
    source_verdict = _safe_id(result.get("source_verdict")) or ""
    source_verification_verdict = (
        _safe_id(result.get("source_verdict"))
        or _safe_id(source.get("verdict"))
    )
    retrieval_variant = (
        _safe_id(result.get("retriever_variant"))
        or _safe_id(retrieval.get("retriever_variant"))
    )
    return {
        "ok": result.get("ok") is True,
        "status": _safe_id(result.get("status")) or "",
        "source_verdict": source_verdict,
        "citations": citations,
        "benchmark": {
            "plan": {
                "decision": plan_decision,
                "case_count": case_count or 0,
                "issue_count": issue_count,
                "partial": (
                    details.get("partial")
                    if isinstance(details.get("partial"), bool)
                    else False
                ),
                "reason_codes": _safe_strings(details.get("reason_codes")),
                "required_slots": missing_slots,
                "terminal_disposition": _safe_id(
                    details.get("disposition")
                ),
            },
            "leaf_provenance": leaves,
            "provider": {
                "model_id": (
                    _safe_id(model_id) if provider_call_count else None
                ),
                "provider_attempts": max(0, int(provider_call_count)),
                "latency_ms": _safe_latency_ms(gemini.get("latency_ms")),
                "provider_error_class": provider_error,
            },
            "retrieval": {
                "variant": retrieval_variant,
                "chunk_ids": _safe_strings(
                    retrieval.get("retrieved_chunk_ids")
                ),
            },
            "source_verification": {
                "verdict": source_verification_verdict,
                "issue_codes": _safe_strings(source.get("issue_codes")),
                "failure_subclass": _safe_id(error.get("subclass")),
            },
            "execution_envelope": {
                "rf15_route": plan_decision or "generic_fallback",
                "scope_classification": (
                    _safe_id(details.get("scope_classification"))
                    or trace["scope_classification"]
                    or "trace_missing"
                ),
                "recognized_actions": trace["recognized_actions"],
                "missing_slots": missing_slots,
                "profile_ids": profile_ids,
                "attempted_profile_ids": attempted_profile_ids,
                "reason_codes": _safe_strings(details.get("reason_codes")),
                "retrieval_call_count": int(
                    bool(retrieval.get("retrieved_chunk_ids"))
                ),
                "provider_call_count": max(0, int(provider_call_count)),
                "trace_present": bool(trace["trace_present"]),
            },
        },
    }


class RF15BenchmarkLab:
    """One runtime, one immutable SERVE decision and one key-aware gate."""

    def __init__(
        self,
        *,
        bundle: ReleaseBundle,
        runtime: Any,
        rate_gate: KeyAwarePerKeyRateGate,
    ) -> None:
        _require_clean_release(bundle)
        self._bundle = bundle
        self._runtime = runtime
        self._rate_gate = rate_gate
        self._decision = _build_serve_decision(bundle)
        self._answer_lock = threading.Lock()
        self._model_id = str(
            bundle.release_tuple["runtime"]["default_model_id"]
        )

    def __repr__(self) -> str:
        return (
            "RF15BenchmarkLab("
            f"release_tuple_sha256={self._bundle.release_tuple_sha256!r}, "
            f"key_count={self._rate_gate.key_count})"
        )

    @property
    def decision(self):
        return self._decision

    def benchmark_info(self) -> dict[str, Any]:
        runtime_identity = self._bundle.release_tuple["runtime"]
        return {
            "lab_only": True,
            "configured": True,
            "key_pool_size": self._rate_gate.key_count,
            "provider_rpm": (
                self._rate_gate.key_count * self._rate_gate.rpm_per_key
            ),
            "rpm_per_key": self._rate_gate.rpm_per_key,
            "release_tuple_sha256": self._bundle.release_tuple_sha256,
            "runtime_commit": self._bundle.runtime["commit"],
            "corpus_fingerprint": self._bundle.release_tuple[
                "runtime_corpus"
            ]["fingerprint"],
            "profile_registry_sha256": self._bundle.release_tuple[
                "profile_registry"
            ]["sha256"],
            "runtime_version": runtime_identity["runtime_version"],
            "model_id": runtime_identity["default_model_id"],
            "default_model_id": runtime_identity["default_model_id"],
            "prompt_version": runtime_identity["prompt_version"],
        }

    @staticmethod
    def _validate_chat_payload(payload: Any) -> str:
        if not isinstance(payload, dict) or set(payload) != {
            "message",
            "context",
        }:
            raise LabRequestError("invalid_chat_shape")
        message = payload.get("message")
        context = payload.get("context")
        if (
            not isinstance(message, str)
            or not message.strip()
            or len(message) > MAX_MESSAGE_CHARS
        ):
            raise LabRequestError("invalid_message")
        if context != []:
            raise LabRequestError("benchmark_context_must_be_empty")
        return message

    def answer_payload(self, payload: Any) -> dict[str, Any]:
        message = self._validate_chat_payload(payload)
        with self._answer_lock:
            before = self._rate_gate.snapshot_calls()
            result = self._runtime.answer(
                {
                    "query": message,
                    "context": [],
                    "_rf15_decision_context": self._decision,
                }
            )
            after = self._rate_gate.snapshot_calls()
        if not isinstance(result, Mapping):
            raise RuntimeError("runtime returned an invalid result")
        return safe_benchmark_response(
            result,
            provider_call_count=max(0, after - before),
            model_id=self._model_id,
        )


def _corpus_manifest(bundle: ReleaseBundle) -> tuple[Path, dict[str, Any]]:
    payload = json.loads(bundle.manifest_path.read_text(encoding="utf-8"))
    relative = Path(
        str(dict(payload["runtime_corpus"])["manifest_path"]).replace("\\", "/")
    )
    if relative.is_absolute() or ".." in relative.parts:
        raise ValueError("runtime corpus manifest path is unsafe")
    manifest_path = (ROOT / relative).resolve()
    manifest_path.relative_to(ROOT.resolve())
    corpus_payload = json.loads(manifest_path.read_text(encoding="utf-8"))
    return manifest_path, corpus_payload


def build_runtime_lab(
    *,
    bundle: ReleaseBundle,
    api_keys: Sequence[str],
    rpm_per_key: int,
    provider: Any | None = None,
) -> RF15BenchmarkLab:
    """Construct the current candidate runtime after release/key validation."""

    _require_clean_release(bundle)
    keys = tuple(api_keys)
    gate = KeyAwarePerKeyRateGate(keys, rpm_per_key=rpm_per_key)
    manifest_path, corpus_payload = _corpus_manifest(bundle)
    runtime_config = ProductionConfig(
        app_root=ROOT,
        corpus_dir=manifest_path.parent,
        sqlite_path=DEFAULT_STATE_PATH,
        model_id=str(bundle.release_tuple["runtime"]["default_model_id"]),
        rf15_candidate_max_leaves=4,
    )
    gemini = GeminiRuntime(
        GeminiRuntimeConfig(
            provider="google_gemini",
            model_id=str(bundle.release_tuple["runtime"]["default_model_id"]),
            api_keys=keys,
            max_retries_per_key=1,
            usage_tracking_enabled=False,
        ),
        provider=provider,
        key_aware_provider_call_gate=gate,
    )
    runtime = ProductionRuntime(
        runtime_config,
        gemini=gemini,
        corpus_manifest=corpus_payload,
    )
    runtime.warm()
    return RF15BenchmarkLab(
        bundle=bundle,
        runtime=runtime,
        rate_gate=gate,
    )


def build_app(lab: RF15BenchmarkLab) -> FastAPI:
    app = FastAPI(
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )

    @app.get("/benchmark-info")
    def benchmark_info() -> dict[str, Any]:
        return lab.benchmark_info()

    @app.post("/chat", response_model=None)
    async def chat(request: Request) -> Any:
        try:
            payload = await request.json()
            return lab.answer_payload(payload)
        except (json.JSONDecodeError, UnicodeDecodeError):
            raise HTTPException(
                status_code=400,
                detail="invalid_json_body",
            )
        except LabRequestError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except Exception:
            # Never serialize exception text: providers and transports may
            # include credential-bearing URLs in their internal exceptions.
            return JSONResponse(
                status_code=500,
                content={"ok": False, "error": "benchmark_lab_internal_error"},
            )

    return app


def configure_dedicated_rf15_process() -> None:
    """Remove ambient legacy RF15 variability in this dedicated process."""

    for name, value in _LAB_RF15_ENV.items():
        os.environ[name] = value


def load_startup_lab(
    *,
    release_manifest: Path,
    keys_env: Path,
    key_indices: Sequence[int],
    rpm_per_key: int,
    provider: Any | None = None,
) -> RF15BenchmarkLab:
    # Release/dirty checks intentionally happen before the secret file is read.
    bundle = load_release_bundle(release_manifest)
    _require_clean_release(bundle)
    configure_dedicated_rf15_process()
    keys = load_selected_keys(keys_env, key_indices)
    return build_runtime_lab(
        bundle=bundle,
        api_keys=keys,
        rpm_per_key=rpm_per_key,
        provider=provider,
    )


def run_server(
    lab: RF15BenchmarkLab,
    *,
    port: int,
    runner: Callable[..., Any] | None = None,
) -> None:
    if isinstance(port, bool) or not isinstance(port, int) or not 1 <= port <= 65535:
        raise ValueError("port must be between 1 and 65535")
    if runner is None:
        import uvicorn

        runner = uvicorn.run
    runner(
        build_app(lab),
        host=LOOPBACK_HOST,
        port=port,
        access_log=False,
        log_level="warning",
    )


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Start the attested loopback-only RF15 benchmark Lab"
    )
    parser.add_argument(
        "--release-manifest",
        type=Path,
        default=DEFAULT_RELEASE_MANIFEST,
    )
    parser.add_argument(
        "--keys-env",
        type=Path,
        default=DEFAULT_KEYS_ENV,
    )
    parser.add_argument(
        "--key-indices",
        default="1",
        help="Unique comma-separated 1-based local key-pool indices",
    )
    parser.add_argument(
        "--rpm-per-key",
        type=int,
        default=MAX_RPM_PER_KEY,
    )
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    return parser


def main() -> int:
    args = _build_parser().parse_args()
    try:
        indices = parse_key_indices(args.key_indices)
        lab = load_startup_lab(
            release_manifest=args.release_manifest,
            keys_env=args.keys_env,
            key_indices=indices,
            rpm_per_key=args.rpm_per_key,
        )
        run_server(lab, port=args.port)
    except (OSError, RuntimeError, ValueError):
        # A stable generic failure is intentional. Never print an exception
        # that could contain a credential-bearing provider URL or env value.
        print("RF15 benchmark Lab startup blocked", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
