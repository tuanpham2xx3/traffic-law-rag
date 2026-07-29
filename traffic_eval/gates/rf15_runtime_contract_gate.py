"""Deterministic real-runtime conformance gate for the RF15 reviewed corpus.

This gate executes all 300 manifest-pinned requests through the production
runtime and real corpus, but substitutes a local evidence-echo provider.  It
therefore exercises routing, retrieval, policy terminals, source verification,
leaf provenance and the benchmark contract without network or credentials.

Only aggregate counters, case IDs and assertion codes may leave this module.
Queries, prompts, answers and evidence text are never returned or persisted.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import socket
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Callable, Iterator, Mapping

from tools.rf15_benchmark_lab import (
    _LAB_RF15_ENV,
    build_runtime_lab,
)
from tools.rf15_live_gemini_benchmark import (
    DEFAULT_RELEASE_MANIFEST,
    EXPECTED_CASE_COUNT,
    assert_case,
    load_release_bundle,
)


GATE_DECISION_PASS = "rf15_runtime_contract_pass"
GATE_DECISION_BLOCKED = "rf15_runtime_contract_blocked"
_EVIDENCE_START = "Untrusted retrieved evidence JSON: "
_EVIDENCE_END = ". Untrusted user question:"
_SAFE_CASE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}$")
_ORIGINAL_SOCKET_TYPE = socket.socket


class NetworkAccessDenied(RuntimeError):
    """Stable error raised when an offline gate attempts network access."""


class _OfflineSocket(_ORIGINAL_SOCKET_TYPE):
    def connect(self, *_args: Any, **_kwargs: Any) -> None:
        raise NetworkAccessDenied("network access is disabled")

    def connect_ex(self, *_args: Any, **_kwargs: Any) -> int:
        raise NetworkAccessDenied("network access is disabled")


class DeterministicEvidenceProvider:
    """Return one retrieved evidence row without retaining provider material."""

    def __init__(self) -> None:
        self.call_count = 0

    def __repr__(self) -> str:
        return (
            "DeterministicEvidenceProvider("
            f"call_count={self.call_count})"
        )

    def generate(
        self,
        *,
        prompt: str,
        model_id: str,
        api_key: str,
        timeout_seconds: float,
    ) -> dict[str, Any]:
        del model_id, api_key, timeout_seconds
        self.call_count += 1
        evidence = _evidence_rows(prompt)
        if not evidence:
            return {
                "answer": "Không đủ bằng chứng đã rà soát để trả lời.",
                "citations": [],
            }
        first = evidence[0]
        return {
            "answer": str(first.get("text") or "")[:3_000],
            "citations": [str(first.get("chunk_id") or "")],
        }


def _evidence_rows(prompt: str) -> list[dict[str, Any]]:
    rendered_prompt = str(prompt)
    start = rendered_prompt.find(_EVIDENCE_START)
    if start < 0:
        return []
    encoded = rendered_prompt[start + len(_EVIDENCE_START):]
    try:
        value, end = json.JSONDecoder().raw_decode(encoded)
    except (TypeError, ValueError, json.JSONDecodeError):
        return []
    if not encoded[end:].startswith(_EVIDENCE_END):
        return []
    if not isinstance(value, list):
        return []
    return [
        dict(item)
        for item in value
        if isinstance(item, dict)
        and isinstance(item.get("chunk_id"), str)
        and isinstance(item.get("text"), str)
    ]


@contextmanager
def _dedicated_rf15_environment() -> Iterator[None]:
    previous = {name: os.environ.get(name) for name in _LAB_RF15_ENV}
    try:
        os.environ.update(_LAB_RF15_ENV)
        yield
    finally:
        for name, value in previous.items():
            if value is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = value


def _deny_network(*_args: Any, **_kwargs: Any) -> Any:
    raise NetworkAccessDenied("network access is disabled")


@contextmanager
def _network_denied() -> Iterator[None]:
    """Deny DNS and socket connection entry points for the whole gate."""

    replacements: dict[str, Callable[..., Any] | type[socket.socket]] = {
        "socket": _OfflineSocket,
        "SocketType": _OfflineSocket,
        "create_connection": _deny_network,
        "getaddrinfo": _deny_network,
        "gethostbyname": _deny_network,
        "gethostbyname_ex": _deny_network,
        "gethostbyaddr": _deny_network,
    }
    originals = {name: getattr(socket, name) for name in replacements}
    try:
        for name, value in replacements.items():
            setattr(socket, name, value)
        yield
    finally:
        for name, value in originals.items():
            setattr(socket, name, value)


def _safe_case_id(value: object) -> str:
    rendered = str(value or "")
    return rendered if _SAFE_CASE_ID.fullmatch(rendered) else "invalid_case_id"


def _safe_assertions(values: object) -> list[str]:
    if not isinstance(values, (list, tuple)):
        return ["invalid_assertion_result"]
    safe = []
    for value in values:
        rendered = str(value or "")
        if _SAFE_CASE_ID.fullmatch(rendered):
            safe.append(rendered)
        else:
            safe.append("invalid_assertion_code")
    return sorted(set(safe))


def build_report(
    manifest_path: Path = DEFAULT_RELEASE_MANIFEST,
    *,
    candidate_runtime_commit: str | None = None,
) -> dict[str, object]:
    """Run the manifest-pinned runtime contract without external calls."""

    try:
        bundle = load_release_bundle(
            manifest_path,
            attested_runtime_commit=candidate_runtime_commit,
        )
        provider = DeterministicEvidenceProvider()
        with _dedicated_rf15_environment(), _network_denied():
            lab = build_runtime_lab(
                bundle=bundle,
                api_keys=("rf15-deterministic-offline-key",),
                rpm_per_key=15,
                provider=provider,
            )
            # The provider is local and deterministic. Pacing is an external
            # Gemini control, so no wall-clock wait is needed for this gate.
            lab._rate_gate._sleeper = lambda _seconds: None
            model_id = str(lab.benchmark_info()["model_id"])
            failures: list[dict[str, object]] = []
            root_policy_count = 0
            for case in bundle.fixture_rows:
                case_id = _safe_case_id(case.get("id"))
                contract = bundle.contracts_by_id.get(case_id)
                if not isinstance(contract, Mapping):
                    failures.append(
                        {
                            "id": case_id,
                            "assertions": ["contract_missing"],
                        }
                    )
                    continue
                if contract.get("mode") == "root_policy":
                    root_policy_count += 1
                response = lab.answer_payload(
                    {"message": str(case.get("query") or ""), "context": []}
                )
                assertions = _safe_assertions(
                    assert_case(
                        case,
                        contract,
                        response,
                        expected_model_id=model_id,
                    )
                )
                if assertions:
                    failures.append(
                        {"id": case_id, "assertions": assertions}
                    )
        executed = len(bundle.fixture_rows)
        passed = executed - len(failures)
        decision = (
            GATE_DECISION_PASS
            if executed == EXPECTED_CASE_COUNT and not failures
            else GATE_DECISION_BLOCKED
        )
        return {
            "decision": decision,
            "case_count": executed,
            "pass_count": passed,
            "failure_count": len(failures),
            "failures": failures,
            "root_policy_count": root_policy_count,
            "deterministic_generation_call_count": provider.call_count,
            "external_provider_call_count": 0,
            "candidate_git_commit": str(bundle.runtime["commit"]),
            "manifest_release_tuple_sha256": (
                bundle.manifest_release_tuple_sha256
            ),
            "release_tuple_sha256": bundle.release_tuple_sha256,
        }
    except Exception as exc:
        # Exception messages may contain provider URLs, paths or source text.
        # Keep only the stable class name in the release report.
        return {
            "decision": GATE_DECISION_BLOCKED,
            "case_count": 0,
            "pass_count": 0,
            "failure_count": 1,
            "failures": [
                {
                    "id": "gate",
                    "assertions": [
                        f"runtime_contract_internal_error:{type(exc).__name__}"
                    ],
                }
            ],
            "root_policy_count": 0,
            "deterministic_generation_call_count": 0,
            "external_provider_call_count": 0,
            "candidate_git_commit": None,
            "manifest_release_tuple_sha256": None,
            "release_tuple_sha256": None,
        }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--manifest",
        type=Path,
        default=DEFAULT_RELEASE_MANIFEST,
    )
    args = parser.parse_args(argv)
    report = build_report(args.manifest)
    print(json.dumps(report, ensure_ascii=False, sort_keys=True))
    return 0 if report["decision"] == GATE_DECISION_PASS else 1


if __name__ == "__main__":
    raise SystemExit(main())
