from __future__ import annotations

import json
from pathlib import Path
import shutil
import sqlite3
import time
from typing import Any

from fastapi.testclient import TestClient

from traffic_rag.api.app import create_app
from traffic_rag.auth.security import (
    AccessVerifier,
    TurnstileVerifier,
    make_test_access_assertion,
)
from traffic_rag.config import (
    ProductionConfig,
    RF15Mode,
    seal_rf15_config_fingerprint,
)
from traffic_rag.runtime.rf15_rollout import (
    RF15CandidateEligibility,
    RF15DecisionContext,
    RF15Mode as RuntimeRF15Mode,
    RF15RolloutConfig,
    decide_rf15_rollout,
)
from traffic_rag.runtime.rf15_telemetry import (
    RF15ReleaseFingerprints,
    RF15RolloutTelemetry,
)
from traffic_rag.runtime.rf15_telemetry_integration import (
    RELEASE_COMMIT_ENV,
    RELEASE_ID_ENV,
    RELEASE_MANIFEST_PATH_ENV,
    RELEASE_MANIFEST_RELATIVE_PATH,
    RF15TelemetrySetupError,
    build_rf15_observation,
    build_rf15_release_fingerprints,
)
import traffic_rag.runtime.rf15_telemetry_integration as telemetry_integration
from traffic_rag.repositories.rf15_telemetry import RF15TelemetryRepository
from traffic_rag.security import ContentCipher
from traffic_rag.storage.sqlite import SQLiteStore, StorageError

from tests.production.test_demo_session import (
    API_HOST,
    IDENTITY_SECRET,
    PUBLIC_HOST,
    SESSION_SECRET,
    _config as _demo_config,
    _turnstile,
)
from tests.production.test_rf15_api_rollout import ELIGIBLE_QUERY


SEALED_RUNTIME_CORPUS = (
    "42a32c3a857fa751b1fa4e9218779131179806afb95ff50853104c0da3283e18"
)
ASSIGNMENT_SECRET = "rf15-telemetry-assignment-" + ("a" * 32)
RELEASE_COMMIT = "b" * 40
RAW_QUERY_MARKER = "RF15_RAW_QUERY_MUST_NOT_ENTER_TELEMETRY"
RAW_ANSWER_MARKER = "RF15_RAW_ANSWER_MUST_NOT_ENTER_TELEMETRY"
RAW_IP = "203.0.113.241"


class _ProviderGateSeam:
    provider_call_gate: Any = None


class TelemetryRuntime:
    ready = True
    corpus_fingerprint = SEALED_RUNTIME_CORPUS

    def __init__(self) -> None:
        self.gemini = _ProviderGateSeam()
        self.calls: list[dict[str, Any]] = []

    def warm(self) -> None:
        self.ready = True

    def health(self) -> dict[str, bool]:
        return {"ready": self.ready}

    def answer(self, payload: dict[str, Any]) -> dict[str, Any]:
        self.calls.append(dict(payload))
        decision = payload["_rf15_decision_context"]
        assert isinstance(decision, RF15DecisionContext)
        return {
            "ok": True,
            "status": "completed",
            "answer": f"{RAW_ANSWER_MARKER} sk-private-telemetry-token-123456",
            "citations": ["safe-citation-id"],
            "source_verdict": "passed",
            "meta": {
                "rf15_rollout": {
                    **decision.to_safe_dict(),
                    "candidate_executed": decision.candidate_assigned,
                    "control_executed": decision.control_assigned,
                    "shadow_compared": False,
                },
                "gemini": {
                    "provider_attempts": 1,
                    "provider_error_class": None,
                },
            },
        }


class FailingRecordTelemetryRepository(RF15TelemetryRepository):
    def record(self, observation) -> None:
        raise StorageError("synthetic telemetry failure")


class FailingCleanupTelemetryRepository(RF15TelemetryRepository):
    purge_calls = 0

    def purge_expired(self, *, now_ms: int | None = None) -> dict[str, int]:
        self.purge_calls += 1
        if self.purge_calls > 1:
            raise StorageError("synthetic telemetry cleanup failure")
        return super().purge_expired(now_ms=now_ms)


def _rf15_values() -> dict[str, Any]:
    version = "rf15-api-telemetry-v1"
    step = "rf15:serve:telemetry-test"
    return {
        "rf15_mode": RF15Mode.SERVE,
        "rf15_canary_percent": 100.0,
        "rf15_kill_switch": False,
        "rf15_config_version": version,
        "rf15_rollout_step": step,
        "rf15_config_fingerprint": seal_rf15_config_fingerprint(
            mode=RF15Mode.SERVE,
            canary_percent=100.0,
            kill_switch=False,
            config_version=version,
            rollout_step=step,
        ),
        "rf15_provider_daily_request_budget": 20,
        "provider_daily_request_budget": 20,
    }


def _demo_rf15_config(tmp_path: Path) -> ProductionConfig:
    return _demo_config(
        tmp_path,
        clarification_enabled=False,
        **_rf15_values(),
    )


def _demo_app(
    *,
    config: ProductionConfig,
    store: SQLiteStore,
    runtime: TelemetryRuntime,
):
    return create_app(
        config=config,
        store=store,
        runtime=runtime,
        session_secret=SESSION_SECRET,
        demo_identity_secret=IDENTITY_SECRET,
        turnstile=_turnstile(),
        content_cipher=ContentCipher(key=b"k" * 32, key_version=1),
    )


def _headers(*, csrf: str | None = None) -> dict[str, str]:
    headers = {
        "host": API_HOST,
        "origin": f"https://{PUBLIC_HOST}",
        "cf-connecting-ip": RAW_IP,
    }
    if csrf:
        headers["x-csrf-token"] = csrf
    return headers


def _ask_and_wait(client: TestClient) -> dict[str, Any]:
    session = client.post(
        "/v1/session",
        headers=_headers(),
        json={
            "turnstile_token": "valid-token",
            "action": "chat_session",
        },
    )
    assert session.status_code == 200, session.text
    csrf = str(session.json()["csrf_token"])
    accepted = client.post(
        "/v1/ask",
        headers=_headers(csrf=csrf),
        json={
            "idempotency_key": "rf15-telemetry-one-event",
            "message": f"{ELIGIBLE_QUERY} {RAW_QUERY_MARKER}",
        },
    )
    assert accepted.status_code == 202, accepted.text
    request_id = str(accepted.json()["request_id"])
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        response = client.get(
            f"/v1/requests/{request_id}",
            headers={"host": API_HOST, "cf-connecting-ip": RAW_IP},
        )
        assert response.status_code == 200, response.text
        payload = response.json()
        if payload.get("status") in {"completed", "failed", "refused"}:
            return dict(payload.get("result") or {})
        time.sleep(0.01)
    raise AssertionError("RF15 telemetry request did not finish")


def _ops_config(
    tmp_path: Path,
    *,
    corpus_dir: Path,
) -> ProductionConfig:
    return ProductionConfig(
        sqlite_path=tmp_path / "ops-runtime.sqlite3",
        corpus_dir=corpus_dir,
        frontend_dist=tmp_path / "dist",
        **_rf15_values(),
    ).validate()


def _ops_assertion() -> str:
    return make_test_access_assertion(
        email="owner@example.com",
        audience="rf15-telemetry-audience",
        issuer="rf15-telemetry-issuer",
        secret="rf15-telemetry-access-secret",
    )


def _decision(mode: RuntimeRF15Mode) -> RF15DecisionContext:
    config = RF15RolloutConfig.sealed(
        mode=mode,
        canary_percent=0.0 if mode == RuntimeRF15Mode.SHADOW else 100.0,
        config_version="rf15-telemetry-unit-v1",
        rollout_step=f"rf15:{mode.value}:telemetry-unit",
    )
    return decide_rf15_rollout(
        config=config,
        eligibility=RF15CandidateEligibility(reviewed_scope=True),
        owner_hmac="1" * 64,
        assignment_secret="s" * 40,
    )


def _fingerprints() -> RF15ReleaseFingerprints:
    return RF15ReleaseFingerprints(
        release="1" * 64,
        config="2" * 64,
        corpus="3" * 64,
        profile="4" * 64,
    )


def test_checked_manifest_binds_runtime_semantic_corpus_and_deploy_commit(
    tmp_path: Path,
) -> None:
    config = _ops_config(
        tmp_path,
        corpus_dir=Path("data/laws/runtime/corpus/current"),
    )
    fingerprints = build_rf15_release_fingerprints(
        config=config,
        runtime=TelemetryRuntime(),
        release_commit=RELEASE_COMMIT,
    )

    assert fingerprints.corpus == SEALED_RUNTIME_CORPUS
    assert fingerprints.release != RELEASE_COMMIT
    assert len(fingerprints.release) == 64


def test_release_commit_uses_deploy_gate_environment_name(
    tmp_path: Path,
    monkeypatch,
) -> None:
    config = _ops_config(
        tmp_path,
        corpus_dir=Path("data/laws/runtime/corpus/current"),
    )
    monkeypatch.delenv(RELEASE_COMMIT_ENV, raising=False)
    monkeypatch.delenv(RELEASE_ID_ENV, raising=False)
    monkeypatch.setenv("TRAFFIC_RAG_RELEASE_COMMIT", RELEASE_COMMIT)

    try:
        build_rf15_release_fingerprints(
            config=config,
            runtime=TelemetryRuntime(),
        )
    except RF15TelemetrySetupError as exc:
        assert exc.code == "running_release_identity_missing"
    else:
        raise AssertionError("legacy release commit env must not be accepted")

    monkeypatch.setenv(RELEASE_COMMIT_ENV, RELEASE_COMMIT)
    fingerprints = build_rf15_release_fingerprints(
        config=config,
        runtime=TelemetryRuntime(),
    )
    assert len(fingerprints.release) == 64


def test_default_manifest_resolution_uses_current_release_layout(
    tmp_path: Path,
    monkeypatch,
) -> None:
    source_root = Path(__file__).resolve().parents[2]
    source_manifest = source_root / RELEASE_MANIFEST_RELATIVE_PATH
    manifest = json.loads(source_manifest.read_text(encoding="utf-8"))
    release_root = tmp_path / "app" / "current"
    relative_files = (
        RELEASE_MANIFEST_RELATIVE_PATH,
        Path(str(manifest["profile_registry"]["path"])),
        Path(str(manifest["runtime_corpus"]["manifest_path"])),
    )
    for relative in relative_files:
        target = release_root / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source_root / relative, target)

    monkeypatch.delenv(RELEASE_MANIFEST_PATH_ENV, raising=False)
    monkeypatch.setattr(
        telemetry_integration,
        "DEFAULT_RELEASE_MANIFEST_PATH",
        tmp_path / "site-packages" / "missing-release-manifest.json",
    )
    monkeypatch.chdir(release_root)
    config = _ops_config(
        tmp_path,
        corpus_dir=release_root / "data/laws/runtime/corpus/current",
    )

    fingerprints = build_rf15_release_fingerprints(
        config=config,
        runtime=TelemetryRuntime(),
        release_commit=RELEASE_COMMIT,
    )

    assert fingerprints.corpus == SEALED_RUNTIME_CORPUS


def test_shadow_assessment_and_nested_leaf_provider_calls_are_exact_scalars() -> None:
    fingerprints = _fingerprints()
    shadow = _decision(RuntimeRF15Mode.SHADOW)
    shadow_observation = build_rf15_observation(
        decision=shadow,
        result={
            "ok": True,
            "status": "completed",
            "source_verdict": "passed",
            "meta": {
                "rf15_rollout": {
                    **shadow.to_safe_dict(),
                    "candidate_executed": False,
                    "control_executed": True,
                    "shadow_compared": True,
                }
            },
        },
        fingerprints=fingerprints,
        latency_ms=12.5,
        observed_at_ms=1_000,
    )
    telemetry = RF15RolloutTelemetry(fingerprints=fingerprints)
    telemetry.record(shadow_observation)
    snapshot = telemetry.snapshot(
        window_start_ms=0,
        window_end_ms=2_000,
    )

    assert shadow_observation["candidate_executed"] is False
    assert shadow_observation["shadow_compared"] is True
    assert snapshot["denominators"]["shadow_compared"] == 1
    assert snapshot["denominators"]["candidate_executed"] == 0

    candidate = _decision(RuntimeRF15Mode.SERVE)
    candidate_observation = build_rf15_observation(
        decision=candidate,
        result={
            "ok": True,
            "status": "completed",
            "source_verdict": "passed",
            "meta": {
                "rf15_rollout": {
                    **candidate.to_safe_dict(),
                    "candidate_executed": True,
                    "control_executed": False,
                },
                "rf15_mi": {
                    "execution_trace": [
                        {"output": {"leaf_provider_attempts": 2}},
                        {"output": {"leaf_provider_attempts": 1}},
                        {"output": {"leaf_provider_attempts": "raw-invalid"}},
                    ]
                },
            },
        },
        fingerprints=fingerprints,
        latency_ms=20.0,
        observed_at_ms=1_001,
    )
    assert candidate_observation["provider_call_count"] == 3


def test_timeout_is_counted_as_provider_error_not_verifier_failure() -> None:
    fingerprints = _fingerprints()
    candidate = _decision(RuntimeRF15Mode.SERVE)

    observation = build_rf15_observation(
        decision=candidate,
        result={
            "ok": False,
            "status": "failed",
            "source_verdict": "timeout",
            "error": {"class": "timeout"},
            "meta": {
                "rf15_rollout": {
                    **candidate.to_safe_dict(),
                    "candidate_executed": True,
                    "control_executed": False,
                },
                "gemini": {
                    "provider_attempts": 1,
                    "provider_error_class": "timeout",
                },
            },
        },
        fingerprints=fingerprints,
        latency_ms=30_000.0,
        observed_at_ms=1_002,
    )

    assert observation["provider_call_count"] == 1
    assert observation["provider_error_count"] == 1
    assert observation["unexpected_verifier_failure"] is False
    assert observation["disposition"] == "error"


def test_api_records_one_event_persists_restart_and_ops_snapshot_is_protected(
    tmp_path: Path,
    monkeypatch,
) -> None:
    monkeypatch.setenv(RELEASE_COMMIT_ENV, RELEASE_COMMIT)
    monkeypatch.delenv(RELEASE_ID_ENV, raising=False)
    monkeypatch.setenv(
        "TRAFFIC_RAG_RF15_ASSIGNMENT_SECRET",
        ASSIGNMENT_SECRET,
    )
    monkeypatch.delenv("TRAFFIC_RAG_GEMMA_INTAKE_ENABLED", raising=False)
    config = _demo_rf15_config(tmp_path)
    store = SQLiteStore(config.sqlite_path)
    runtime = TelemetryRuntime()
    app = _demo_app(config=config, store=store, runtime=runtime)

    with TestClient(
        app,
        base_url=f"https://{API_HOST}",
        client=("127.0.0.1", 50000),
    ) as client:
        result = _ask_and_wait(client)
        assert RAW_ANSWER_MARKER in str(result.get("answer"))
        assert app.state.production.rf15_telemetry_status == "ready"

    telemetry_path = tmp_path / "rf15-telemetry.sqlite3"
    with sqlite3.connect(telemetry_path) as conn:
        event_count = conn.execute(
            "SELECT COUNT(*) FROM rf15_telemetry_events"
        ).fetchone()[0]
        columns = {
            str(row[1])
            for row in conn.execute(
                "PRAGMA table_info(rf15_telemetry_events)"
            ).fetchall()
        }
    assert event_count == 1
    assert {
        "query",
        "answer",
        "ip",
        "cookie",
        "token",
        "secret",
    }.isdisjoint(columns)
    for candidate_path in (
        telemetry_path,
        Path(f"{telemetry_path}-wal"),
        Path(f"{telemetry_path}-shm"),
    ):
        if candidate_path.exists():
            payload = candidate_path.read_bytes()
            for forbidden in (
                RAW_QUERY_MARKER.encode(),
                RAW_ANSWER_MARKER.encode(),
                RAW_IP.encode(),
                ASSIGNMENT_SECRET.encode(),
                b"sk-private-telemetry-token",
            ):
                assert forbidden not in payload

    ops_config = _ops_config(tmp_path, corpus_dir=config.corpus_dir)
    ops_runtime = TelemetryRuntime()
    ops_app = create_app(
        config=ops_config,
        store=SQLiteStore(ops_config.sqlite_path),
        runtime=ops_runtime,
        turnstile=TurnstileVerifier(test_mode=True),
        access=AccessVerifier(
            owner_email="owner@example.com",
            audience="rf15-telemetry-audience",
            issuer="rf15-telemetry-issuer",
            test_secret="rf15-telemetry-access-secret",
        ),
        session_secret="x" * 40,
    )
    with TestClient(
        ops_app,
        base_url=f"https://{ops_config.ops_host}",
    ) as client:
        denied = client.get(
            "/ops/rf15-telemetry",
            headers={"host": ops_config.ops_host},
        )
        allowed = client.get(
            "/ops/rf15-telemetry",
            headers={
                "host": ops_config.ops_host,
                "cf-access-jwt-assertion": _ops_assertion(),
            },
        )

    assert denied.status_code == 403
    assert allowed.status_code == 200, allowed.text
    assert allowed.headers["cache-control"] == "no-store"
    payload = allowed.json()
    assert payload["snapshot"]["window"]["accepted_observation_count"] == 1
    assert payload["snapshot"]["denominators"]["candidate_served"] == 1
    rendered = json.dumps(payload, sort_keys=True)
    for forbidden in (
        RAW_QUERY_MARKER,
        RAW_ANSWER_MARKER,
        RAW_IP,
        ASSIGNMENT_SECRET,
        "sk-private-telemetry-token",
    ):
        assert forbidden not in rendered


def test_missing_running_release_degrades_telemetry_without_breaking_response(
    tmp_path: Path,
    monkeypatch,
) -> None:
    monkeypatch.delenv(RELEASE_COMMIT_ENV, raising=False)
    monkeypatch.delenv(RELEASE_ID_ENV, raising=False)
    monkeypatch.setenv(
        "TRAFFIC_RAG_RF15_ASSIGNMENT_SECRET",
        ASSIGNMENT_SECRET,
    )
    monkeypatch.delenv("TRAFFIC_RAG_GEMMA_INTAKE_ENABLED", raising=False)
    config = _demo_rf15_config(tmp_path)
    store = SQLiteStore(config.sqlite_path)
    runtime = TelemetryRuntime()
    app = _demo_app(config=config, store=store, runtime=runtime)

    with TestClient(
        app,
        base_url=f"https://{API_HOST}",
        client=("127.0.0.1", 50000),
    ) as client:
        result = _ask_and_wait(client)

    assert result["ok"] is True
    assert app.state.production.rf15_telemetry is None
    assert app.state.production.rf15_telemetry_status == "degraded"
    assert (
        app.state.production.rf15_telemetry_reason
        == "running_release_identity_missing"
    )
    with store.connect() as conn:
        audit = conn.execute(
            """
            SELECT details_json
              FROM safe_audit_events
             WHERE event_code = 'product_reporting_degraded'
             ORDER BY created_at DESC
             LIMIT 1
            """
        ).fetchone()
    assert audit is not None
    details = json.loads(str(audit["details_json"]))
    assert details == {
        "kind": "rf15_telemetry",
        "reason": "running_release_identity_missing",
        "stage": "initialize",
    }


def test_telemetry_record_failure_is_audited_without_breaking_response(
    tmp_path: Path,
    monkeypatch,
) -> None:
    monkeypatch.setenv(RELEASE_COMMIT_ENV, RELEASE_COMMIT)
    monkeypatch.delenv(RELEASE_ID_ENV, raising=False)
    monkeypatch.setenv(
        "TRAFFIC_RAG_RF15_ASSIGNMENT_SECRET",
        ASSIGNMENT_SECRET,
    )
    monkeypatch.delenv("TRAFFIC_RAG_GEMMA_INTAKE_ENABLED", raising=False)
    config = _demo_rf15_config(tmp_path)
    store = SQLiteStore(config.sqlite_path)
    runtime = TelemetryRuntime()
    fingerprints = build_rf15_release_fingerprints(
        config=config,
        runtime=runtime,
        release_commit=RELEASE_COMMIT,
    )
    repository = FailingRecordTelemetryRepository(
        path=tmp_path / "rf15-telemetry.sqlite3",
        fingerprints=fingerprints,
    )
    app = create_app(
        config=config,
        store=store,
        runtime=runtime,
        session_secret=SESSION_SECRET,
        demo_identity_secret=IDENTITY_SECRET,
        turnstile=_turnstile(),
        content_cipher=ContentCipher(key=b"k" * 32, key_version=1),
        rf15_telemetry=repository,
    )

    with TestClient(
        app,
        base_url=f"https://{API_HOST}",
        client=("127.0.0.1", 50000),
    ) as client:
        result = _ask_and_wait(client)

    assert result["ok"] is True
    assert app.state.production.rf15_telemetry_status == "degraded"
    assert app.state.production.rf15_telemetry_reason == "observation_rejected"
    with store.connect() as conn:
        rows = conn.execute(
            """
            SELECT details_json
              FROM safe_audit_events
             WHERE event_code = 'product_reporting_degraded'
             ORDER BY created_at
            """
        ).fetchall()
    details = [json.loads(str(row["details_json"])) for row in rows]
    assert {
        "kind": "rf15_telemetry",
        "reason": "observation_rejected",
        "stage": "record",
    } in details


def test_telemetry_cleanup_failure_does_not_break_primary_retention(
    tmp_path: Path,
    monkeypatch,
) -> None:
    monkeypatch.setenv(RELEASE_COMMIT_ENV, RELEASE_COMMIT)
    config = _demo_rf15_config(tmp_path)
    store = SQLiteStore(config.sqlite_path)
    runtime = TelemetryRuntime()
    fingerprints = build_rf15_release_fingerprints(
        config=config,
        runtime=runtime,
        release_commit=RELEASE_COMMIT,
    )
    repository = FailingCleanupTelemetryRepository(
        path=tmp_path / "rf15-telemetry.sqlite3",
        fingerprints=fingerprints,
    )
    app = create_app(
        config=config,
        store=store,
        runtime=runtime,
        session_secret=SESSION_SECRET,
        demo_identity_secret=IDENTITY_SECRET,
        turnstile=_turnstile(),
        content_cipher=ContentCipher(key=b"k" * 32, key_version=1),
        rf15_telemetry=repository,
    )

    with TestClient(
        app,
        base_url=f"https://{API_HOST}",
        client=("127.0.0.1", 50000),
    ):
        deleted = app.state.production.run_retention_cleanup()

    assert isinstance(deleted, dict)
    assert app.state.production.rf15_telemetry_status == "degraded"
    assert (
        app.state.production.rf15_telemetry_reason
        == "telemetry_storage_unavailable"
    )
