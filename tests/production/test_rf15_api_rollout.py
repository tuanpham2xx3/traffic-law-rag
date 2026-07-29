from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from traffic_rag.api import create_fastapi_app
from traffic_rag.api.app import _build_rf15_decision_context
from traffic_rag.auth.security import SessionSigner
from traffic_rag.config import (
    ProductionConfig,
    RF15Mode,
    seal_rf15_config_fingerprint,
)
from traffic_rag.runtime.rf15_rollout import (
    ELIGIBILITY_PROTECTED_BYPASS,
    ELIGIBILITY_PROVIDER_BUDGET,
    REASON_INVALID_ASSIGNMENT_MATERIAL,
    REASON_KILL_SWITCH,
    REASON_MODE_OFF,
    RF15DecisionContext,
)
from traffic_rag.security import ContentCipher
from traffic_rag.storage.sqlite import SQLiteStore

from tests.production.test_demo_session import (
    API_HOST,
    IDENTITY_SECRET,
    PUBLIC_HOST,
    SESSION_SECRET,
    _config as _demo_config,
    _turnstile,
)


ASSIGNMENT_SECRET = "rf15-api-assignment-secret-" + ("a" * 32)
OWNER_IP = "203.0.113.9"
OTHER_OWNER_IP = "198.51.100.17"
ELIGIBLE_QUERY = "Tôi đi xe máy vượt đèn đỏ thì bị phạt sao?"
EXACT_QUERY = "Điều 7 khoản 7 điểm c Nghị định 168/2024 quy định gì?"
VALIDITY_QUERY = "Nghị định 168/2024 còn hiệu lực không?"


class _ProviderGateSeam:
    provider_call_gate: Any = None


class RecordingRuntime:
    """Runtime seam that deliberately returns before adding rollout metadata."""

    ready = True
    corpus_fingerprint = "rf15-api-rollout-test"

    def __init__(self) -> None:
        self.gemini = _ProviderGateSeam()
        self.calls: list[dict[str, Any]] = []
        self.decisions: list[RF15DecisionContext] = []

    def warm(self) -> None:
        self.ready = True

    def health(self) -> dict[str, bool]:
        return {"ready": self.ready}

    def answer(self, payload: dict[str, Any]) -> dict[str, Any]:
        self.calls.append(dict(payload))
        decision = payload.get("_rf15_decision_context")
        assert isinstance(decision, RF15DecisionContext)
        self.decisions.append(decision)
        return {
            "ok": True,
            "status": "completed",
            "answer": "Verified control/candidate seam response.",
            "citations": [],
            "source_verdict": "passed",
        }


def _rf15_config(
    tmp_path: Path,
    *,
    mode: RF15Mode,
    percent: float,
    kill_switch: bool = False,
    shadow_budget: int = 20,
    rf15_provider_budget: int = 20,
    provider_budget: int = 20,
    clarification_enabled: bool = False,
) -> ProductionConfig:
    version = "rf15-api-test-v1"
    step = f"rf15:{mode.value}:test"
    return _demo_config(
        tmp_path,
        rf15_mode=mode,
        rf15_canary_percent=percent,
        rf15_kill_switch=kill_switch,
        rf15_config_version=version,
        rf15_rollout_step=step,
        rf15_config_fingerprint=seal_rf15_config_fingerprint(
            mode=mode,
            canary_percent=percent,
            kill_switch=kill_switch,
            config_version=version,
            rollout_step=step,
        ),
        rf15_shadow_daily_request_budget=shadow_budget,
        rf15_provider_daily_request_budget=rf15_provider_budget,
        provider_daily_request_budget=provider_budget,
        clarification_enabled=clarification_enabled,
    )


def _decision(
    *,
    config: ProductionConfig,
    store: SQLiteStore,
    message: str = ELIGIBLE_QUERY,
) -> RF15DecisionContext:
    return _build_rf15_decision_context(
        config=config,
        store=store,
        message=message,
        principal=None,
        session={"owner_hash": "1" * 64},
        session_hash="2" * 64,
    )


def _app_client(
    *,
    config: ProductionConfig,
    runtime: RecordingRuntime,
    store: SQLiteStore,
) -> TestClient:
    app = create_fastapi_app(
        config,
        store=store,
        runtime=runtime,
        session_secret=SESSION_SECRET,
        demo_identity_secret=IDENTITY_SECRET,
        turnstile=_turnstile(),
        content_cipher=ContentCipher(key=b"k" * 32, key_version=1),
    )
    return TestClient(
        app,
        base_url=f"https://{API_HOST}",
        client=("127.0.0.1", 50000),
    )


def _headers(*, csrf: str | None = None, ip: str = OWNER_IP) -> dict[str, str]:
    headers = {
        "host": API_HOST,
        "origin": f"https://{PUBLIC_HOST}",
        "cf-connecting-ip": ip,
    }
    if csrf is not None:
        headers["x-csrf-token"] = csrf
    return headers


def _start_session(client: TestClient, *, ip: str = OWNER_IP) -> str:
    response = client.post(
        "/v1/session",
        headers=_headers(ip=ip),
        json={"turnstile_token": "valid-token", "action": "chat_session"},
    )
    assert response.status_code == 200, response.text
    return str(response.json()["csrf_token"])


def _ask(
    client: TestClient,
    *,
    csrf: str,
    key: str,
    message: str = ELIGIBLE_QUERY,
    ip: str = OWNER_IP,
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    response = client.post(
        "/v1/ask",
        headers=_headers(csrf=csrf, ip=ip),
        json={
            "idempotency_key": key,
            "message": message,
            **(extra or {}),
        },
    )
    assert response.status_code == 202, response.text
    return response.json()


def _wait_result(
    client: TestClient,
    request_id: str,
    *,
    ip: str = OWNER_IP,
) -> dict[str, Any]:
    deadline = time.monotonic() + 5
    last: dict[str, Any] = {}
    while time.monotonic() < deadline:
        response = client.get(
            f"/v1/requests/{request_id}",
            headers={"host": API_HOST, "cf-connecting-ip": ip},
        )
        assert response.status_code == 200, response.text
        last = response.json()
        if last.get("status") in {"completed", "refused", "failed"}:
            return dict(last.get("result") or {})
        time.sleep(0.01)
    raise AssertionError(f"request did not complete: {last}")


def test_off_kill_switch_and_missing_secret_fail_closed(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    cases = (
        (RF15Mode.OFF, 0.0, False, REASON_MODE_OFF),
        (RF15Mode.CANARY, 100.0, True, REASON_KILL_SWITCH),
        (
            RF15Mode.SERVE,
            100.0,
            False,
            REASON_INVALID_ASSIGNMENT_MATERIAL,
        ),
    )
    monkeypatch.delenv("TRAFFIC_RAG_RF15_ASSIGNMENT_SECRET", raising=False)

    for index, (mode, percent, kill_switch, expected_reason) in enumerate(cases):
        case_root = tmp_path / str(index)
        case_root.mkdir()
        config = _rf15_config(
            case_root,
            mode=mode,
            percent=percent,
            kill_switch=kill_switch,
        )
        store = SQLiteStore(config.sqlite_path)
        store.migrate()

        decision = _decision(config=config, store=store)

        assert decision.control_assigned is True
        assert decision.candidate_assigned is False
        assert decision.effective_mode.value == "off"
        assert decision.decision_reason == expected_reason


def test_canary_assignment_is_sticky_per_owner_and_passes_same_object_to_runtime(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("TRAFFIC_RAG_RF15_ASSIGNMENT_SECRET", ASSIGNMENT_SECRET)
    monkeypatch.delenv("TRAFFIC_RAG_GEMMA_INTAKE_ENABLED", raising=False)
    config = _rf15_config(
        tmp_path,
        mode=RF15Mode.CANARY,
        percent=100.0,
    )
    store = SQLiteStore(config.sqlite_path)
    runtime = RecordingRuntime()

    with _app_client(config=config, runtime=runtime, store=store) as client:
        first_csrf = _start_session(client)
        first = _ask(client, csrf=first_csrf, key="owner-a-1")
        second = _ask(client, csrf=first_csrf, key="owner-a-2")
        first_result = _wait_result(client, str(first["request_id"]))
        _wait_result(client, str(second["request_id"]))

        client.cookies.clear()
        second_csrf = _start_session(client, ip=OTHER_OWNER_IP)
        third = _ask(
            client,
            csrf=second_csrf,
            key="owner-b-1",
            ip=OTHER_OWNER_IP,
        )
        fourth = _ask(
            client,
            csrf=second_csrf,
            key="owner-b-2",
            ip=OTHER_OWNER_IP,
        )
        _wait_result(client, str(third["request_id"]), ip=OTHER_OWNER_IP)
        _wait_result(client, str(fourth["request_id"]), ip=OTHER_OWNER_IP)

    assert len(runtime.decisions) == 4
    owner_a = runtime.decisions[:2]
    owner_b = runtime.decisions[2:]
    assert all(decision.candidate_assigned for decision in runtime.decisions)
    assert owner_a[0].cohort_bucket == owner_a[1].cohort_bucket
    assert owner_a[0].cohort_subject_hmac == owner_a[1].cohort_subject_hmac
    assert owner_b[0].cohort_bucket == owner_b[1].cohort_bucket
    assert owner_b[0].cohort_subject_hmac == owner_b[1].cohort_subject_hmac
    assert owner_a[0].cohort_subject_hmac != owner_b[0].cohort_subject_hmac
    assert (
        runtime.calls[0]["_rf15_decision_context"]
        is runtime.decisions[0]
    )
    assert (
        first_result["meta"]["rf15_rollout"]
        == runtime.decisions[0].to_safe_dict()
    )


@pytest.mark.parametrize("mode", [RF15Mode.CANARY, RF15Mode.SERVE])
def test_active_rollout_bypasses_legacy_clarification_without_rf15_enabled_env(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    mode: RF15Mode,
) -> None:
    monkeypatch.setenv("TRAFFIC_RAG_RF15_ASSIGNMENT_SECRET", ASSIGNMENT_SECRET)
    monkeypatch.delenv("TRAFFIC_RAG_RF15_ENABLED", raising=False)
    monkeypatch.delenv("TRAFFIC_RAG_GEMMA_INTAKE_ENABLED", raising=False)
    config = _rf15_config(
        tmp_path,
        mode=mode,
        percent=100.0,
        clarification_enabled=True,
    )
    store = SQLiteStore(config.sqlite_path)
    runtime = RecordingRuntime()

    with _app_client(config=config, runtime=runtime, store=store) as client:
        csrf = _start_session(client)
        accepted = _ask(
            client,
            csrf=csrf,
            key=f"{mode.value}-legacy-env-absent",
            message="vuot den do bi phat sao",
        )
        _wait_result(client, str(accepted["request_id"]))

    assert len(runtime.decisions) == 1
    assert runtime.decisions[0].candidate_assigned is True


def test_shadow_preserves_control_clarification_ux(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("TRAFFIC_RAG_RF15_ASSIGNMENT_SECRET", ASSIGNMENT_SECRET)
    monkeypatch.delenv("TRAFFIC_RAG_RF15_ENABLED", raising=False)
    monkeypatch.delenv("TRAFFIC_RAG_GEMMA_INTAKE_ENABLED", raising=False)
    snapshots: list[dict[str, Any]] = []

    for mode in (RF15Mode.OFF, RF15Mode.SHADOW):
        case_root = tmp_path / mode.value
        case_root.mkdir()
        config = _rf15_config(
            case_root,
            mode=mode,
            percent=0.0,
            clarification_enabled=True,
        )
        store = SQLiteStore(config.sqlite_path)
        runtime = RecordingRuntime()
        with _app_client(config=config, runtime=runtime, store=store) as client:
            csrf = _start_session(client)
            response = client.post(
                "/v1/ask",
                headers=_headers(csrf=csrf),
                json={
                    "idempotency_key": f"{mode.value}-clarification",
                    "message": "vuot den do bi phat sao",
                },
            )
        assert response.status_code == 200, response.text
        assert runtime.calls == []
        payload = response.json()
        assert payload["status"] == "needs_clarification"
        snapshots.append(
            {
                "status": payload["status"],
                "intent": payload["clarification"]["intent"],
                "slot": payload["clarification"]["slot"],
                "question": payload["clarification"]["question"],
                "choices": payload["clarification"]["choices"],
                "catalog_version": payload["clarification"]["catalog_version"],
            }
        )

    assert snapshots[0] == snapshots[1]


@pytest.mark.parametrize("message", [EXACT_QUERY, VALIDITY_QUERY])
def test_exact_and_validity_routes_remain_protected_control(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    message: str,
) -> None:
    monkeypatch.setenv("TRAFFIC_RAG_RF15_ASSIGNMENT_SECRET", ASSIGNMENT_SECRET)
    config = _rf15_config(
        tmp_path,
        mode=RF15Mode.SERVE,
        percent=100.0,
    )
    store = SQLiteStore(config.sqlite_path)
    store.migrate()

    decision = _decision(config=config, store=store, message=message)

    assert decision.control_assigned is True
    assert decision.candidate_assigned is False
    assert ELIGIBILITY_PROTECTED_BYPASS in decision.eligibility_reasons


@pytest.mark.parametrize(
    ("provider_budget", "rf15_budget", "used"),
    [(1, 1, 1), (10, 2, 2)],
)
def test_global_or_rf15_provider_budget_exhaustion_forces_control(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    provider_budget: int,
    rf15_budget: int,
    used: int,
) -> None:
    monkeypatch.setenv("TRAFFIC_RAG_RF15_ASSIGNMENT_SECRET", ASSIGNMENT_SECRET)
    config = _rf15_config(
        tmp_path,
        mode=RF15Mode.SERVE,
        percent=100.0,
        provider_budget=provider_budget,
        rf15_provider_budget=rf15_budget,
    )
    store = SQLiteStore(config.sqlite_path)
    store.migrate()
    for _ in range(used):
        assert store.consume_provider_budget(limit=provider_budget).allowed

    decision = _decision(config=config, store=store)

    assert decision.control_assigned is True
    assert ELIGIBILITY_PROVIDER_BUDGET in decision.eligibility_reasons


def test_shadow_is_control_bounded_and_adds_no_provider_attempt(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("TRAFFIC_RAG_RF15_ASSIGNMENT_SECRET", ASSIGNMENT_SECRET)
    monkeypatch.delenv("TRAFFIC_RAG_GEMMA_INTAKE_ENABLED", raising=False)
    config = _rf15_config(
        tmp_path,
        mode=RF15Mode.SHADOW,
        percent=0.0,
        shadow_budget=1,
    )
    store = SQLiteStore(config.sqlite_path)
    runtime = RecordingRuntime()

    with _app_client(config=config, runtime=runtime, store=store) as client:
        csrf = _start_session(client)
        first = _ask(client, csrf=csrf, key="shadow-1")
        second = _ask(client, csrf=csrf, key="shadow-2")
        _wait_result(client, str(first["request_id"]))
        _wait_result(client, str(second["request_id"]))

    assert len(runtime.calls) == 2
    assert runtime.decisions[0].control_assigned is True
    assert runtime.decisions[0].run_shadow is True
    assert runtime.decisions[1].control_assigned is True
    assert runtime.decisions[1].run_shadow is False
    assert ELIGIBILITY_PROVIDER_BUDGET in runtime.decisions[1].eligibility_reasons
    assert store.provider_budget_status(
        limit=config.provider_daily_request_budget
    ).count == 0


def test_internal_decision_injection_is_rejected_and_result_is_identity_safe(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("TRAFFIC_RAG_RF15_ASSIGNMENT_SECRET", ASSIGNMENT_SECRET)
    monkeypatch.delenv("TRAFFIC_RAG_GEMMA_INTAKE_ENABLED", raising=False)
    config = _rf15_config(
        tmp_path,
        mode=RF15Mode.SERVE,
        percent=100.0,
    )
    store = SQLiteStore(config.sqlite_path)
    runtime = RecordingRuntime()

    with _app_client(config=config, runtime=runtime, store=store) as client:
        csrf = _start_session(client)
        for index, internal_key in enumerate(
            (
                "_rf15_decision_context",
                "_rf15_resume",
                "rf15_decision",
                "rf15_rollout",
            )
        ):
            rejected = client.post(
                "/v1/ask",
                headers=_headers(csrf=csrf),
                json={
                    "idempotency_key": f"malicious-rollout-{index}",
                    "message": ELIGIBLE_QUERY,
                    internal_key: {
                        "candidate_assigned": True,
                        "response_path": "candidate",
                    },
                },
            )
            assert rejected.status_code == 422
        assert runtime.calls == []

        accepted = _ask(client, csrf=csrf, key="privacy-safe")
        result = _wait_result(client, str(accepted["request_id"]))
        session_cookie = client.cookies.get(config.session_cookie_name)
        assert session_cookie
        session_hash = SessionSigner(SESSION_SECRET).verify(session_cookie)
        session = store.get_session(session_hash)
        assert session is not None

        ready = client.get("/health/ready", headers={"host": API_HOST})

    rendered_result = json.dumps(result, sort_keys=True)
    persisted_result = json.dumps(
        store.get_request_status(str(accepted["request_id"]))["result"],
        sort_keys=True,
    )
    for forbidden in (
        ASSIGNMENT_SECRET,
        OWNER_IP,
        str(session["owner_hash"]),
        session_hash,
    ):
        assert forbidden not in rendered_result
        assert forbidden not in persisted_result
    assert ready.status_code == 200
    readiness = ready.json()["rf15"]
    assert set(readiness) == {
        "configured_mode",
        "effective_mode",
        "kill_switch_active",
        "config_version",
        "rollout_step",
        "config_fingerprint",
    }
    assert readiness["configured_mode"] == "serve"
    assert readiness["effective_mode"] == "serve"
    rendered_ready = json.dumps(readiness, sort_keys=True)
    assert ASSIGNMENT_SECRET not in rendered_ready
    assert "cohort" not in rendered_ready
    assert "subject" not in rendered_ready


def test_ready_health_proves_default_off_control_without_assignment_material(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("TRAFFIC_RAG_RF15_ASSIGNMENT_SECRET", raising=False)
    config = _demo_config(tmp_path)
    store = SQLiteStore(config.sqlite_path)
    runtime = RecordingRuntime()

    with _app_client(config=config, runtime=runtime, store=store) as client:
        ready = client.get("/health/ready", headers={"host": API_HOST})

    assert ready.status_code == 200
    summary = ready.json()["rf15"]
    assert summary == {
        "configured_mode": "off",
        "effective_mode": "off",
        "kill_switch_active": True,
        "config_version": config.rf15_config_version,
        "rollout_step": config.rf15_rollout_step,
        "config_fingerprint": config.rf15_config_fingerprint,
    }
