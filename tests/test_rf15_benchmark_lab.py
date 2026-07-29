import json
import os
from dataclasses import replace
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from tools.rf15_benchmark_lab import (
    _LAB_RF15_ENV,
    LOOPBACK_HOST,
    KeyAwarePerKeyRateGate,
    RF15BenchmarkLab,
    build_app,
    build_runtime_lab,
    configure_dedicated_rf15_process,
    load_selected_keys,
    load_startup_lab,
    parse_key_indices,
    run_server,
    safe_benchmark_response,
)
from tools.rf15_live_gemini_benchmark import assert_case, load_release_bundle
from traffic_rag.runtime.gemini import (
    GeminiRuntime,
    GeminiRuntimeConfig,
    MockGeminiProvider,
)
from traffic_rag.runtime.rf15_rollout import RF15Mode


@pytest.fixture(scope="module")
def clean_bundle():
    bundle = load_release_bundle()
    return replace(bundle, runtime={**dict(bundle.runtime), "dirty": False})


class _FakeRuntime:
    def __init__(self, result):
        self.result = result
        self.calls = []

    def answer(self, payload):
        self.calls.append(payload)
        return self.result


def _policy_result(*, unsafe: bool = False):
    return {
        "ok": True,
        "status": "needs_clarification",
        "answer": "RAW ANSWER MUST NOT LEAVE LAB" if unsafe else "",
        "source_verdict": "clarification_required",
        "citations": [],
        "provider_payload": {"authorization": "Bearer secret"} if unsafe else {},
        "meta": {
            "rf15": {
                "plan_decision": "ask_clarification",
                "missing_slots": ["speed_excess_kmh"],
                "execution_trace": [
                    {
                        "stage": "scope_policy",
                        "output": {
                            "scope_classification": "reviewed_scope",
                            "raw_prompt": "AIzaMustNotLeaveTheLab123456789",
                        },
                    }
                ],
            },
            "gemini": {
                "raw_response": "provider-secret",
                "provider_attempts": 0,
            },
        },
    }


def _applicable_result():
    citation_id = "LAW-TEST-2026::dieu_6::0001"
    return {
        "ok": True,
        "status": "completed",
        "answer": "deterministic answer must not leave Lab",
        "source_verdict": "passed",
        "citations": [citation_id],
        "meta": {
            "rf15": {
                "plan_decision": "answer_single",
                "branches": [
                    {
                        "case_id": "case-1",
                        "issue_id": "issue-1",
                        "disposition": "answer",
                        "evidence_profile_id": "traffic_light_car",
                        "citation_ids": [citation_id],
                        "action_evidence_verdict": "passed",
                    }
                ],
            },
            "gemini": {
                "provider_attempts": 0,
                "deterministic": True,
            },
        },
    }


def _lab(clean_bundle, *, result=None, keys=("test-secret-key",)):
    runtime = _FakeRuntime(result or _policy_result())
    gate = KeyAwarePerKeyRateGate(keys, rpm_per_key=15)
    return (
        RF15BenchmarkLab(
            bundle=clean_bundle,
            runtime=runtime,
            rate_gate=gate,
        ),
        runtime,
    )


def test_key_indices_are_unique_positive_and_one_based() -> None:
    assert parse_key_indices("1,3,2") == (1, 3, 2)
    for raw in ("", "0", "1,1", "one"):
        with pytest.raises(ValueError):
            parse_key_indices(raw)


@pytest.mark.parametrize(
    "key_variable",
    ("GEMINI_API_KEYS", "GEMINI_API_KEY", "GOOGLE_API_KEY"),
)
def test_keys_load_only_from_local_file_and_selected_indices(
    tmp_path: Path, capsys, key_variable: str
) -> None:
    secret_a = "local-test-secret-a"
    secret_b = "local-test-secret-b"
    env_path = tmp_path / ".env"
    env_path.write_text(
        "\n".join(
            [
                "UNRELATED_PASSWORD=must-be-ignored",
                f"{key_variable}={secret_a},{secret_b}",
            ]
        ),
        encoding="utf-8",
    )

    selected = load_selected_keys(env_path, (2,))

    assert selected == (secret_b,)
    captured = capsys.readouterr()
    assert captured.out == captured.err == ""
    assert secret_a not in repr(KeyAwarePerKeyRateGate(selected))
    assert secret_b not in repr(KeyAwarePerKeyRateGate(selected))


def test_bad_key_selection_and_duplicate_pool_fail_without_echoing_keys(
    tmp_path: Path,
) -> None:
    secret = "local-test-secret-never-echo"
    env_path = tmp_path / ".env"
    env_path.write_text(
        f"GEMINI_API_KEYS={secret},{secret}\n",
        encoding="utf-8",
    )
    with pytest.raises(ValueError) as duplicate:
        load_selected_keys(env_path, (1,))
    assert secret not in str(duplicate.value)

    env_path.write_text(f"GEMINI_API_KEYS={secret}\n", encoding="utf-8")
    with pytest.raises(ValueError) as outside:
        load_selected_keys(env_path, (2,))
    assert secret not in str(outside.value)


def test_indexed_key_pool_must_be_contiguous(tmp_path: Path) -> None:
    env_path = tmp_path / ".env"
    env_path.write_text(
        "GEMINI_API_KEY_1=test-a\nGEMINI_API_KEY_3=test-c\n",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="contiguous"):
        load_selected_keys(env_path, (1,))


def test_per_key_gate_reserves_independent_15_rpm_slots() -> None:
    clock = [0.0]
    sleeps: list[float] = []

    def sleep(seconds: float) -> None:
        sleeps.append(seconds)
        clock[0] += seconds

    gate = KeyAwarePerKeyRateGate(
        ("test-key-a", "test-key-b"),
        rpm_per_key=15,
        monotonic=lambda: clock[0],
        sleeper=sleep,
    )

    gate("test-key-a")
    gate("test-key-b")
    gate("test-key-a")

    assert sleeps == [4.0]
    assert gate.snapshot_calls() == 3
    assert gate.key_count == 2
    assert gate.rpm_per_key == 15


def test_rate_gate_rejects_an_unselected_key_without_echoing_it() -> None:
    gate = KeyAwarePerKeyRateGate(("selected-test-key",))
    unknown = "unknown-test-key-never-echo"
    with pytest.raises(RuntimeError) as error:
        gate(unknown)
    assert unknown not in str(error.value)


def test_benchmark_info_has_exact_attestations_and_no_secret(
    clean_bundle,
) -> None:
    secret = "test-secret-that-must-not-serialize"
    lab, _runtime = _lab(clean_bundle, keys=(secret,))

    info = lab.benchmark_info()
    serialized = json.dumps(info)

    assert info["release_tuple_sha256"] == clean_bundle.release_tuple_sha256
    assert info["runtime_commit"] == clean_bundle.runtime["commit"]
    assert (
        info["corpus_fingerprint"]
        == clean_bundle.release_tuple["runtime_corpus"]["fingerprint"]
    )
    assert (
        info["profile_registry_sha256"]
        == clean_bundle.release_tuple["profile_registry"]["sha256"]
    )
    assert info["runtime_version"] == clean_bundle.release_tuple["runtime"][
        "runtime_version"
    ]
    assert info["model_id"] == clean_bundle.release_tuple["runtime"][
        "default_model_id"
    ]
    assert info["prompt_version"] == clean_bundle.release_tuple["runtime"][
        "prompt_version"
    ]
    assert info["key_pool_size"] == 1
    assert info["provider_rpm"] == 15
    assert secret not in serialized
    assert secret not in repr(lab)


def test_chat_reuses_one_immutable_serve_decision_and_omits_raw_material(
    clean_bundle,
) -> None:
    secret = "test-secret-that-must-not-leave"
    lab, runtime = _lab(
        clean_bundle,
        result=_policy_result(unsafe=True),
        keys=(secret,),
    )
    query = "Tôi chạy quá tốc độ nhưng chưa rõ vượt bao nhiêu."

    first = lab.answer_payload({"message": query, "context": []})
    second = lab.answer_payload({"message": query, "context": []})

    assert lab.decision.effective_mode == RF15Mode.SERVE
    assert lab.decision.serve_candidate is True
    assert (
        runtime.calls[0]["_rf15_decision_context"]
        is runtime.calls[1]["_rf15_decision_context"]
        is lab.decision
    )
    assert runtime.calls[0]["context"] == []
    assert runtime.calls[0]["query"] == query
    serialized = json.dumps([first, second])
    assert set(first) == {
        "ok",
        "status",
        "source_verdict",
        "citations",
        "benchmark",
    }
    assert query not in serialized
    assert "RAW ANSWER MUST NOT LEAVE LAB" not in serialized
    assert "AIzaMustNotLeaveTheLab" not in serialized
    assert "provider-secret" not in serialized
    assert "Bearer secret" not in serialized
    assert secret not in serialized
    assert first["benchmark"]["provider"]["provider_attempts"] == 0


def test_applicable_deterministic_answer_reports_zero_observed_provider_calls(
    clean_bundle,
) -> None:
    lab, _runtime = _lab(clean_bundle, result=_applicable_result())

    response = lab.answer_payload(
        {"message": "Tôi vượt đèn đỏ.", "context": []}
    )

    assert response["status"] == "completed"
    assert response["benchmark"]["leaf_provenance"]
    assert response["benchmark"]["provider"] == {
        "model_id": None,
        "provider_attempts": 0,
        "latency_ms": None,
        "provider_error_class": None,
    }
    assert (
        response["benchmark"]["execution_envelope"]["provider_call_count"]
        == 0
    )


def test_single_leaf_timeout_projection_preserves_safe_route_and_attempt(
) -> None:
    secret_query = "raw user query must not leave Lab"
    secret_prompt = "AIzaRawPromptMustNotLeaveLab123456789"
    result = {
        "ok": False,
        "status": "failed",
        "answer": "raw provider answer must not leave Lab",
        "citations": [],
        "source_verdict": "timeout",
        "error": {"class": "timeout"},
        "meta": {
            "route_decision": {"rf15": "single_leaf_focused"},
            "rf15": {
                "plan_decision": "single_leaf_focused",
                "case_count": 1,
                "issue_count": 1,
                "attempted_profile_ids": [
                    "speeding_motorcycle_over_20"
                ],
                "inner_leaf_failure": {
                    "error_class": "timeout",
                    "failure_stage": "provider",
                    "source_verdict": "timeout",
                    "provider_attempts": 1,
                    "evidence_profile_id": (
                        "speeding_motorcycle_over_20"
                    ),
                },
                "execution_trace": [
                    {
                        "stage": "rule_parser",
                        "output": {"violation_type": "speeding"},
                    },
                    {
                        "stage": "single_leaf_execution",
                        "output": {
                            "evidence_profile_id": (
                                "speeding_motorcycle_over_20"
                            ),
                            "raw_query": secret_query,
                        },
                    },
                    {
                        "stage": "single_leaf_provenance",
                        "output": {
                            "evidence_profile_id": (
                                "speeding_motorcycle_over_20"
                            ),
                            "leaf_source_verdict": "timeout",
                            "leaf_provider_attempts": 1,
                        },
                    },
                ],
            },
            "gemini": {
                "provider_error_class": "timeout",
                "provider_attempts": 1,
                "latency_ms": 30_000,
                "raw_prompt": secret_prompt,
            },
            "safe_retrieval_diagnostics": {
                "retriever_variant": "bm25_safe_router",
                "retrieved_chunk_ids": [
                    "ND-168-2024::dieu_7::khoan_8::diem_a::0167"
                ],
                "raw_query": secret_query,
            },
        },
    }

    response = safe_benchmark_response(
        result,
        provider_call_count=1,
        model_id="gemini-3.1-flash-lite",
    )

    envelope = response["benchmark"]["execution_envelope"]
    assert envelope["rf15_route"] == "single_leaf_focused"
    assert envelope["recognized_actions"] == ["speeding"]
    assert envelope["profile_ids"] == []
    assert envelope["attempted_profile_ids"] == [
        "speeding_motorcycle_over_20"
    ]
    assert envelope["retrieval_call_count"] == 1
    assert response["benchmark"]["provider"] == {
        "model_id": "gemini-3.1-flash-lite",
        "provider_attempts": 1,
        "latency_ms": 30_000.0,
        "provider_error_class": "timeout",
    }
    serialized = json.dumps(response)
    assert secret_query not in serialized
    assert secret_prompt not in serialized
    assert "raw provider answer" not in serialized


def test_source_verifier_failure_is_not_labeled_as_provider_error() -> None:
    response = safe_benchmark_response(
        {
            "ok": False,
            "status": "failed",
            "answer": "",
            "citations": [],
            "source_verdict": "source_verification_failed",
            "error": {
                "class": "source_verification_failed",
                "subclass": "source_required_fact_unsupported",
            },
            "meta": {
                "route_decision": {"rf15": "single_leaf_focused"},
                "rf15": {
                    "execution_trace": [
                        {
                            "stage": "rule_parser",
                            "output": {"violation_type": "speeding"},
                        }
                    ]
                },
                "gemini": {
                    "provider_attempts": 1,
                    "provider_error_class": None,
                },
            },
        },
        provider_call_count=1,
        model_id="gemini-3.1-flash-lite",
    )

    assert (
        response["benchmark"]["provider"]["provider_error_class"]
        is None
    )
    assert (
        response["benchmark"]["execution_envelope"]["rf15_route"]
        == "single_leaf_focused"
    )


def test_real_mock_provider_attempt_is_observed_by_the_lab_counter(
    clean_bundle,
) -> None:
    secret = "selected-test-key-never-serialize"
    gate = KeyAwarePerKeyRateGate((secret,), rpm_per_key=15)
    provider = MockGeminiProvider(
        responses=[{"answer": "mock answer", "citations": []}]
    )
    gemini = GeminiRuntime(
        GeminiRuntimeConfig(
            model_id=clean_bundle.release_tuple["runtime"][
                "default_model_id"
            ],
            api_keys=(secret,),
            max_retries_per_key=1,
            usage_tracking_enabled=False,
        ),
        provider=provider,
        key_aware_provider_call_gate=gate,
    )

    class ProviderCallingRuntime:
        def answer(self, payload):
            generation = gemini.generate(
                prompt="safe mock prompt",
                query=payload["query"],
            )
            assert generation["ok"] is True
            return _applicable_result()

    lab = RF15BenchmarkLab(
        bundle=clean_bundle,
        runtime=ProviderCallingRuntime(),
        rate_gate=gate,
    )

    response = lab.answer_payload(
        {"message": "Tôi vượt đèn đỏ.", "context": []}
    )
    serialized = json.dumps(response)

    assert len(provider.calls) == 1
    assert gate.snapshot_calls() == 1
    assert response["benchmark"]["provider"]["provider_attempts"] == 1
    assert (
        response["benchmark"]["execution_envelope"]["provider_call_count"]
        == 1
    )
    assert response["benchmark"]["provider"]["model_id"] == (
        clean_bundle.release_tuple["runtime"]["default_model_id"]
    )
    assert secret not in serialized


def test_leaf_projection_drops_nested_and_raw_runtime_material(
    clean_bundle,
) -> None:
    result = _policy_result()
    result["meta"]["rf15"]["branches"] = [
        {
            "case_id": {
                "query": "NESTED-RAW-QUERY-MUST-NOT-LEAVE",
                "prompt": "NESTED-RAW-PROMPT-MUST-NOT-LEAVE",
            },
            "scenario_id": "safe-scenario-1",
            "issue_id": ["RAW-ISSUE-MUST-NOT-LEAVE"],
            "disposition": "answer",
            "evidence_profile_id": "traffic_light_car",
            "citation_ids": [
                "LAW-TEST-2026::dieu_6::0001",
                {
                    "id": "nested-id-must-not-leave",
                    "excerpt": "NESTED-EXCERPT-MUST-NOT-LEAVE",
                    "provider_payload": "NESTED-PROVIDER-MUST-NOT-LEAVE",
                },
                123,
            ],
            "citations": [
                {
                    "chunk_id": "nested-chunk-must-not-leave",
                    "raw_prompt": "NESTED-CITATION-PROMPT-MUST-NOT-LEAVE",
                },
                "LAW-TEST-2026::dieu_6::0002",
            ],
            "verifier_pass": True,
            "query": "RAW-LEAF-QUERY-MUST-NOT-LEAVE",
            "prompt": "RAW-LEAF-PROMPT-MUST-NOT-LEAVE",
            "excerpt": "RAW-LEAF-EXCERPT-MUST-NOT-LEAVE",
        }
    ]
    lab, _runtime = _lab(clean_bundle, result=result)

    response = lab.answer_payload(
        {"message": "Tôi vượt đèn đỏ.", "context": []}
    )
    leaf = response["benchmark"]["leaf_provenance"][0]
    serialized = json.dumps(response)

    assert leaf == {
        "scenario_id": "safe-scenario-1",
        "disposition": "answer",
        "evidence_profile_id": "traffic_light_car",
        "verifier_pass": True,
        "citation_ids": ["LAW-TEST-2026::dieu_6::0001"],
        "citations": ["LAW-TEST-2026::dieu_6::0002"],
    }
    for forbidden in (
        "NESTED-RAW-QUERY",
        "NESTED-RAW-PROMPT",
        "RAW-ISSUE",
        "nested-id-must-not-leave",
        "NESTED-EXCERPT",
        "NESTED-PROVIDER",
        "nested-chunk-must-not-leave",
        "NESTED-CITATION-PROMPT",
        "RAW-LEAF-QUERY",
        "RAW-LEAF-PROMPT",
        "RAW-LEAF-EXCERPT",
    ):
        assert forbidden not in serialized


def test_http_surface_has_only_info_and_chat_and_safe_errors(
    clean_bundle,
) -> None:
    lab, _runtime = _lab(clean_bundle, result=_policy_result(unsafe=True))
    app = build_app(lab)
    paths = {
        route.path
        for route in app.routes
        if getattr(route, "path", None)
    }
    assert paths == {"/benchmark-info", "/chat"}
    client = TestClient(app)

    assert client.get("/benchmark-info").status_code == 200
    valid = client.post(
        "/chat",
        json={"message": "Tôi vượt tốc độ.", "context": []},
    )
    assert valid.status_code == 200
    assert "RAW ANSWER" not in valid.text

    extra = client.post(
        "/chat",
        json={
            "message": "Tôi vượt tốc độ.",
            "context": [],
            "api_key": "must-not-echo",
        },
    )
    assert extra.status_code == 400
    assert "must-not-echo" not in extra.text

    context = client.post(
        "/chat",
        json={
            "message": "Tôi vượt tốc độ.",
            "context": [{"role": "user", "content": "must-not-echo"}],
        },
    )
    assert context.status_code == 400
    assert "must-not-echo" not in context.text


def test_internal_error_response_never_serializes_exception_material(
    clean_bundle,
) -> None:
    class FailingRuntime:
        def answer(self, _payload):
            raise RuntimeError(
                "https://provider.invalid?key=must-not-serialize"
            )

    lab = RF15BenchmarkLab(
        bundle=clean_bundle,
        runtime=FailingRuntime(),
        rate_gate=KeyAwarePerKeyRateGate(("test-secret-key",)),
    )
    response = TestClient(build_app(lab)).post(
        "/chat",
        json={"message": "Tôi vượt tốc độ.", "context": []},
    )
    assert response.status_code == 500
    assert response.json() == {
        "ok": False,
        "error": "benchmark_lab_internal_error",
    }
    assert "must-not-serialize" not in response.text


def test_dirty_checkout_blocks_before_key_file_is_read(
    clean_bundle, monkeypatch, tmp_path: Path
) -> None:
    dirty = replace(
        clean_bundle,
        runtime={**dict(clean_bundle.runtime), "dirty": True},
    )
    read_attempted = False

    monkeypatch.setattr(
        "tools.rf15_benchmark_lab.load_release_bundle",
        lambda _path: dirty,
    )

    def forbidden_read(*_args, **_kwargs):
        nonlocal read_attempted
        read_attempted = True
        raise AssertionError("key file read before release validation")

    monkeypatch.setattr(
        "tools.rf15_benchmark_lab.load_selected_keys",
        forbidden_read,
    )
    with pytest.raises(ValueError, match="dirty=false"):
        load_startup_lab(
            release_manifest=tmp_path / "manifest.json",
            keys_env=tmp_path / ".env",
            key_indices=(1,),
            rpm_per_key=15,
        )
    assert read_attempted is False


def test_release_drift_blocks_before_key_file_is_read(
    monkeypatch, tmp_path: Path
) -> None:
    read_attempted = False

    def drift(_path):
        raise ValueError("release drift")

    def forbidden_read(*_args, **_kwargs):
        nonlocal read_attempted
        read_attempted = True
        raise AssertionError("key file read after release drift")

    monkeypatch.setattr(
        "tools.rf15_benchmark_lab.load_release_bundle",
        drift,
    )
    monkeypatch.setattr(
        "tools.rf15_benchmark_lab.load_selected_keys",
        forbidden_read,
    )
    with pytest.raises(ValueError, match="release drift"):
        load_startup_lab(
            release_manifest=tmp_path / "manifest.json",
            keys_env=tmp_path / ".env",
            key_indices=(1,),
            rpm_per_key=15,
        )
    assert read_attempted is False


def test_dedicated_process_overrides_ambient_legacy_flags(monkeypatch) -> None:
    # Track every process-level mutation so pytest restores the ambient
    # environment for later runtime compatibility tests.
    for name in _LAB_RF15_ENV:
        monkeypatch.setenv(name, "unsafe-ambient-value")

    configure_dedicated_rf15_process()

    assert not (
        os.environ["TRAFFIC_RAG_RF15_ENABLED"].casefold()
        in {"1", "true", "yes", "on"}
    )
    assert not (
        os.environ["TRAFFIC_RAG_RF15_LLM_SLOTS_ENABLED"].casefold()
        in {"1", "true", "yes", "on"}
    )
    assert (
        os.environ["TRAFFIC_RAG_RF15_LLM_SLOTS_KILL_SWITCH"].casefold()
        == "true"
    )


def test_server_runner_is_hard_bound_to_ipv4_loopback(clean_bundle) -> None:
    lab, _runtime = _lab(clean_bundle)
    captured = {}

    def runner(_app, **kwargs):
        captured.update(kwargs)

    run_server(lab, port=8910, runner=runner)

    assert captured == {
        "host": LOOPBACK_HOST,
        "port": 8910,
        "access_log": False,
        "log_level": "warning",
    }


def test_current_candidate_runtime_builds_with_mock_provider_only(
    clean_bundle, monkeypatch
) -> None:
    # configure_dedicated_rf15_process() intentionally mutates os.environ for
    # the standalone Lab process. Register all keys with monkeypatch first so
    # this in-process integration test cannot poison subsequent tests.
    for name in _LAB_RF15_ENV:
        monkeypatch.setenv(name, "unsafe-ambient-value")
    configure_dedicated_rf15_process()
    provider = MockGeminiProvider(
        responses=[{"answer": "mock", "citations": []}]
    )

    lab = build_runtime_lab(
        bundle=clean_bundle,
        api_keys=("mock-test-key",),
        rpm_per_key=15,
        provider=provider,
    )

    assert lab.benchmark_info()["configured"] is True
    assert lab.decision.serve_candidate is True

    multi_leaf = next(
        dict(row)
        for row in clean_bundle.fixture_rows
        if row.get("category") == "signal"
        and clean_bundle.contracts_by_id[str(row["id"])]["mode"]
        == "rf15_multi_leaf"
    )
    multi_leaf_contract = dict(
        clean_bundle.contracts_by_id[str(multi_leaf["id"])]
    )
    multi_leaf_response = lab.answer_payload(
        {"message": multi_leaf["query"], "context": []}
    )
    assert (
        multi_leaf_response["benchmark"]["plan"]["decision"]
        == "branch_cases"
    )
    assert (
        assert_case(
            multi_leaf,
            multi_leaf_contract,
            multi_leaf_response,
            expected_model_id=clean_bundle.release_tuple["runtime"][
                "default_model_id"
            ],
        )
        == []
    )

    applicable = next(
        dict(row)
        for row in clean_bundle.fixture_rows
        if clean_bundle.contracts_by_id[str(row["id"])]["mode"]
        == "rf15_single_leaf"
        and any(
            str(profile_id).startswith("traffic_light_")
            for profile_id in clean_bundle.contracts_by_id[str(row["id"])][
                "evidence_contract"
            ]["profile_ids"]
        )
    )
    applicable_contract = dict(
        clean_bundle.contracts_by_id[str(applicable["id"])]
    )
    applicable_response = lab.answer_payload(
        {"message": applicable["query"], "context": []}
    )
    assert (
        applicable_response["benchmark"]["execution_envelope"][
            "provider_call_count"
        ]
        == 0
    )
    assert (
        assert_case(
            applicable,
            applicable_contract,
            applicable_response,
            expected_model_id=clean_bundle.release_tuple["runtime"][
                "default_model_id"
            ],
        )
        == []
    )

    policy = next(
        dict(row)
        for row in clean_bundle.fixture_rows
        if clean_bundle.contracts_by_id[str(row["id"])]["mode"]
        == "root_policy"
    )
    policy_contract = dict(
        clean_bundle.contracts_by_id[str(policy["id"])]
    )
    policy_response = lab.answer_payload(
        {"message": policy["query"], "context": []}
    )
    assert (
        policy_response["benchmark"]["execution_envelope"][
            "provider_call_count"
        ]
        == 0
    )
    assert assert_case(policy, policy_contract, policy_response) == []
    assert provider.calls == []
