import json
import socket
from types import SimpleNamespace

import pytest

from traffic_eval.gates import rf15_runtime_contract_gate as gate


def test_checked_in_release_passes_real_runtime_contract() -> None:
    report = gate.build_report()

    assert report["decision"] == gate.GATE_DECISION_PASS
    assert report["case_count"] == 300
    assert report["pass_count"] == 300
    assert report["failure_count"] == 0
    assert report["failures"] == []
    assert report["root_policy_count"] == 158
    assert report["deterministic_generation_call_count"] > 0
    assert report["external_provider_call_count"] == 0
    assert len(str(report["candidate_git_commit"])) == 40
    assert len(str(report["manifest_release_tuple_sha256"])) == 64
    assert len(str(report["release_tuple_sha256"])) == 64


def test_deterministic_provider_does_not_retain_credentials_or_prompt() -> None:
    provider = gate.DeterministicEvidenceProvider()
    secret_key = "SECRET_API_KEY_MUST_NOT_LEAK"
    secret_question = "SECRET_USER_QUESTION_MUST_NOT_LEAK"
    prompt = (
        "System instructions. "
        f"{gate._EVIDENCE_START}"
        '[{"chunk_id":"reviewed-1","text":"Reviewed evidence."}]'
        f"{gate._EVIDENCE_END} {secret_question}"
    )

    response = provider.generate(
        prompt=prompt,
        model_id="local-test",
        api_key=secret_key,
        timeout_seconds=1.0,
    )
    serialized_provider = repr(provider)

    assert response == {
        "answer": "Reviewed evidence.",
        "citations": ["reviewed-1"],
    }
    assert provider.call_count == 1
    assert secret_key not in serialized_provider
    assert secret_question not in serialized_provider
    assert "Reviewed evidence." not in serialized_provider


def test_evidence_parser_ignores_markers_inside_json_and_question() -> None:
    evidence_text = (
        f"Reviewed {gate._EVIDENCE_END} evidence "
        f"with {gate._EVIDENCE_START} inside."
    )
    evidence = json.dumps(
        [{"chunk_id": "reviewed-1", "text": evidence_text}],
        ensure_ascii=False,
    )
    prompt = (
        f"{gate._EVIDENCE_START}{evidence}"
        f"{gate._EVIDENCE_END} question containing "
        f"{gate._EVIDENCE_START} and {gate._EVIDENCE_END}"
    )

    assert gate._evidence_rows(prompt) == [
        {"chunk_id": "reviewed-1", "text": evidence_text}
    ]


def test_offline_guard_denies_dns_and_socket_connections() -> None:
    with gate._network_denied():
        with pytest.raises(gate.NetworkAccessDenied):
            socket.getaddrinfo("example.invalid", 443)
        with pytest.raises(gate.NetworkAccessDenied):
            socket.create_connection(("127.0.0.1", 9))
        with socket.socket() as client:
            with pytest.raises(gate.NetworkAccessDenied):
                client.connect(("127.0.0.1", 9))


def test_dirty_source_bundle_is_blocked_without_runtime_execution(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    dirty_bundle = SimpleNamespace(runtime={"dirty": True})
    monkeypatch.setattr(
        gate,
        "load_release_bundle",
        lambda *_args, **_kwargs: dirty_bundle,
    )

    report = gate.build_report()

    assert report["decision"] == gate.GATE_DECISION_BLOCKED
    assert report["failures"] == [
        {
            "id": "gate",
            "assertions": [
                "runtime_contract_internal_error:ValueError",
            ],
        }
    ]


def test_internal_exception_report_is_sanitized(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    secret = "SECRET_QUERY_AND_PROVIDER_URL_MUST_NOT_LEAK"

    def fail_to_load(_manifest, **_kwargs):
        raise RuntimeError(secret)

    monkeypatch.setattr(gate, "load_release_bundle", fail_to_load)

    report = gate.build_report()
    serialized = json.dumps(report, ensure_ascii=False, sort_keys=True)

    assert report["decision"] == gate.GATE_DECISION_BLOCKED
    assert report["failures"] == [
        {
            "id": "gate",
            "assertions": [
                "runtime_contract_internal_error:RuntimeError",
            ],
        }
    ]
    assert secret not in serialized


def test_dedicated_environment_restores_existing_values(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    names = tuple(gate._LAB_RF15_ENV)
    first = names[0]
    second = names[1]
    monkeypatch.setenv(first, "existing-value")
    monkeypatch.delenv(second, raising=False)

    with gate._dedicated_rf15_environment():
        assert gate.os.environ[first] == gate._LAB_RF15_ENV[first]
        assert gate.os.environ[second] == gate._LAB_RF15_ENV[second]

    assert gate.os.environ[first] == "existing-value"
    assert second not in gate.os.environ
