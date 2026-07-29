from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from traffic_rag.config import ProductionConfig
from traffic_rag.runtime import AnswerResult, ProductionRuntime, sha256_text
from traffic_rag.runtime.gemini import (
    GeminiRuntime,
    GeminiRuntimeConfig,
    MockGeminiProvider,
)
from traffic_rag.runtime.rf15_rollout import (
    RF15CandidateEligibility,
    RF15Mode,
    RF15RolloutConfig,
    decide_rf15_rollout,
)


ASSIGNMENT_SECRET = "metadata-test-assignment-secret-32-bytes"
OWNER_HMAC = sha256_text("metadata-test-owner")


class NeverRetriever:
    def __init__(self) -> None:
        self.config = SimpleNamespace(
            variant="bm25_safe_router",
            top_k=1,
            candidate_k=50,
            config_version="rf15-metadata-never-v1",
            enforce_rf15_leaf_contract=False,
        )
        self.calls = 0

    def retrieve(self, query: str, *, request_id: str | None = None) -> dict:
        self.calls += 1
        raise AssertionError("early RF15 result must not retrieve")


def _decision(mode: RF15Mode):
    config = RF15RolloutConfig.sealed(
        mode=mode,
        canary_percent=100.0 if mode == RF15Mode.SERVE else 0.0,
        config_version="rf15-metadata-test",
        rollout_step=f"rf15:{mode.value}",
    )
    return decide_rf15_rollout(
        config=config,
        eligibility=RF15CandidateEligibility(reviewed_scope=True),
        owner_hmac=OWNER_HMAC,
        assignment_secret=ASSIGNMENT_SECRET,
    )


def _runtime(
    tmp_path: Path,
    *,
    ready: bool = True,
) -> tuple[ProductionRuntime, NeverRetriever | None, MockGeminiProvider]:
    retriever = NeverRetriever() if ready else None
    provider = MockGeminiProvider()
    gemini = GeminiRuntime(
        GeminiRuntimeConfig(
            provider="mock",
            model_id="mock-model",
            api_keys=("mock-key",),
            max_retries_per_key=1,
        ),
        provider=provider,
    )
    config = ProductionConfig(
        sqlite_path=tmp_path / "runtime.sqlite3",
        public_hosts=("testserver",),
        api_hosts=("testserver",),
        ops_hosts=("ops.test",),
    )
    return (
        ProductionRuntime(config=config, retriever=retriever, gemini=gemini),
        retriever,
        provider,
    )


def _assert_safe_rollout(result: AnswerResult, *, mode: RF15Mode) -> dict:
    rollout = result["meta"]["rf15_rollout"]
    assert rollout["effective_mode"] == mode.value
    rendered = json.dumps(rollout, ensure_ascii=False, sort_keys=True)
    assert ASSIGNMENT_SECRET not in rendered
    assert OWNER_HMAC not in rendered
    assert "owner_hmac" not in rendered
    assert "assignment_secret" not in rendered
    return rollout


def test_not_ready_return_still_attaches_internal_rollout_decision(tmp_path: Path) -> None:
    runtime, _, provider = _runtime(tmp_path, ready=False)

    result = runtime.answer(
        {
            "request_id": "rf15-metadata-not-ready",
            "query": "vuot toc do bi phat sao",
            "_rf15_decision_context": _decision(RF15Mode.SERVE),
        }
    )

    rollout = _assert_safe_rollout(result, mode=RF15Mode.SERVE)
    assert result["error"]["class"] == "runtime_not_ready"
    assert rollout["candidate_executed"] is False
    assert provider.calls == []


@pytest.mark.parametrize(
    ("query", "expected_status", "expected_verdict", "expected_subclass"),
    (
        (
            "vuot toc do bi phat sao",
            "needs_clarification",
            "clarification_required",
            None,
        ),
        (
            "toi lai xe dap khong doi mu bao hiem",
            "completed",
            "unsupported_scope",
            None,
        ),
        (
            "vuot toc do truoc nam 2025 phat sao",
            "failed",
            "source_verification_failed",
            "rf15_validity_metadata_required",
        ),
        (
            "toi lai xe dap khong doi mu bao hiem va khong bat xi nhan",
            "failed",
            "source_verification_failed",
            "rf15_mi_leaf_provenance_failed",
        ),
    ),
)
def test_early_rf15_returns_attach_rollout_metadata_without_provider_work(
    tmp_path: Path,
    query: str,
    expected_status: str,
    expected_verdict: str,
    expected_subclass: str | None,
) -> None:
    runtime, retriever, provider = _runtime(tmp_path)

    result = runtime.answer(
        {
            "request_id": f"rf15-metadata-{sha256_text(query)[:8]}",
            "query": query,
            "_rf15_decision_context": _decision(RF15Mode.SERVE),
        }
    )

    rollout = _assert_safe_rollout(result, mode=RF15Mode.SERVE)
    assert result["status"] == expected_status
    assert result["source_verdict"] == expected_verdict
    assert ((result.get("error") or {}).get("subclass")) == expected_subclass
    assert rollout["candidate_executed"] is True
    assert rollout["control_executed"] is False
    assert retriever is not None and retriever.calls == 0
    assert provider.calls == []


def test_shadow_cached_control_path_adds_no_provider_or_candidate_work(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("TRAFFIC_RAG_RF15_ENABLED", "true")
    runtime, retriever, provider = _runtime(tmp_path)
    runtime._cached_answer = lambda **_: {
        "ok": True,
        "request_id": "cached",
        "status": "completed",
        "answer": "cached control answer",
        "citations": ["cached-control-citation"],
        "retriever_variant": "bm25_safe_router",
        "source_verdict": "passed",
        "safe_trace_id": "cached-safe-trace",
        "meta": {"cache_hit": False},
        "error": None,
    }

    result = runtime.answer(
        {
            "request_id": "rf15-metadata-shadow",
            "query": "xe may vuot den do bi phat sao",
            "_rf15_decision_context": _decision(RF15Mode.SHADOW),
        }
    )

    rollout = _assert_safe_rollout(result, mode=RF15Mode.SHADOW)
    assert result["answer"] == "cached control answer"
    assert rollout["response_path"] == "control"
    assert rollout["run_shadow"] is True
    assert rollout["shadow_compared"] is True
    assert rollout["candidate_executed"] is False
    assert rollout["control_executed"] is True
    assert retriever is not None and retriever.calls == 0
    assert provider.calls == []
