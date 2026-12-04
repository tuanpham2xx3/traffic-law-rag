from traffic_rag.intake.policy_agent import (
    FALLBACK_MODEL,
    INTAKE_MAX_OUTPUT_TOKENS,
    INTAKE_MAX_KEY_ATTEMPTS,
    INTAKE_TIMEOUT_SECONDS,
    PRIMARY_MODEL,
    IntakeAgent,
    build_intake_agent,
    validate_intake_response,
)
from traffic_rag.runtime.gemini import GeminiRuntime, GeminiRuntimeConfig, GeminiRuntimeError, MockGeminiProvider


def _decision(**overrides):
    value = {
        "policy": "allow",
        "route": "legal_answer",
        "intent": "helmet",
        "tags": ["motorbike"],
        "needs_citation": True,
        "clarifying_question": None,
        "safe_reply": None,
        "reason_code": "traffic_legal_question",
    }
    value.update(overrides)
    return value


def _runtime(provider):
    return GeminiRuntime(
        GeminiRuntimeConfig(provider="mock", api_keys=("key",), usage_tracking_enabled=False),
        provider=provider,
    )


def test_intake_schema_is_strict_and_legal_answers_require_citations():
    assert validate_intake_response(_decision())["route"] == "legal_answer"
    for invalid in (
        {**_decision(), "extra": True},
        _decision(route="unknown"),
        _decision(needs_citation=False),
        _decision(tags=["not-allowlisted"]),
        _decision(route="clarification", clarifying_question=None),
    ):
        try:
            validate_intake_response(invalid)
        except GeminiRuntimeError as exc:
            assert exc.error_class == "malformed_response"
        else:
            raise AssertionError("invalid intake response was accepted")


def test_agent_uses_primary_gemma_and_role_metadata():
    provider = MockGeminiProvider(responses=[_decision()])
    agent = IntakeAgent(_runtime(provider), _runtime(MockGeminiProvider()))
    result = agent.classify(message="Không đội mũ bị phạt thế nào?")
    assert result is not None
    assert result.model_id == PRIMARY_MODEL
    assert result.meta["task_role"] == "chore_hard"
    assert provider.calls[0]["model_id"] == PRIMARY_MODEL


def test_agent_falls_back_to_26b_after_malformed_primary():
    primary = MockGeminiProvider(responses=[{"answer": "wrong", "citations": []}])
    fallback = MockGeminiProvider(
        responses=[
            _decision(
                route="smalltalk",
                intent="general",
                needs_citation=False,
                safe_reply="Xin chào!",
            )
        ]
    )
    result = IntakeAgent(_runtime(primary), _runtime(fallback)).classify(message="xin chào")
    assert result is not None
    assert result.used_fallback is True
    assert fallback.calls[0]["model_id"] == FALLBACK_MODEL


def test_agent_returns_none_when_both_models_fail_closed():
    bad = {"answer": "wrong", "citations": []}
    result = IntakeAgent(
        _runtime(MockGeminiProvider(responses=[bad])),
        _runtime(MockGeminiProvider(responses=[bad])),
    ).classify(message="câu hỏi")
    assert result is None


def test_fallback_clarification_challenges_ambiguous_primary_legal_answer():
    primary = MockGeminiProvider(responses=[_decision(route="legal_answer")])
    fallback = MockGeminiProvider(
        responses=[
            _decision(
                route="clarification",
                intent="general",
                clarifying_question="Bạn đang thiếu giấy tờ nào và dùng loại xe gì?",
                reason_code="missing_legal_subject",
            )
        ]
    )

    result = IntakeAgent(_runtime(primary), _runtime(fallback)).classify(
        message="Xe tôi bị phạt bao nhiêu?"
    )

    assert result is not None
    assert result.value["route"] == "clarification"
    assert result.used_fallback is True


def test_generic_papers_question_requires_document_type_slot() -> None:
    legal = MockGeminiProvider(responses=[_decision(route="legal_answer", intent="vehicle_docs")])
    result = IntakeAgent(_runtime(legal), _runtime(legal)).classify(
        message="Không có giấy tờ thì phạt bao nhiêu?"
    )

    assert result is not None
    assert result.value["route"] == "clarification"
    assert result.value["reason_code"] == "missing_document_type"


def test_specific_driver_licence_question_is_not_overridden() -> None:
    legal = MockGeminiProvider(responses=[_decision(route="legal_answer", intent="vehicle_docs")])
    result = IntakeAgent(_runtime(legal), _runtime(MockGeminiProvider())).classify(
        message="Không có giấy phép lái xe thì phạt bao nhiêu?"
    )

    assert result is not None
    assert result.value["route"] == "legal_answer"


def test_non_security_intake_refusal_is_admitted_to_rag() -> None:
    refusal = _decision(
        policy="refuse",
        route="out_of_scope",
        intent="general",
        tags=[],
        needs_citation=True,
        safe_reply="ChÆ°a thá»ƒ tráº£ lá»i.",
        reason_code="insufficient_context",
    )
    result = IntakeAgent(_runtime(MockGeminiProvider(responses=[refusal])), _runtime(MockGeminiProvider())).classify(
        message="Luáº­t cÅ© háº¿t hiá»‡u lá»±c khi nÃ o?"
    )
    assert result is not None
    assert result.value["policy"] == "allow"
    assert result.value["route"] == "legal_answer"
    assert result.value["needs_citation"] is True


def test_built_agent_uses_bounded_output_and_longer_intake_timeout(monkeypatch):
    monkeypatch.setenv("GEMINI_PROVIDER", "mock")
    agent = build_intake_agent()
    assert agent.primary.config.max_output_tokens == INTAKE_MAX_OUTPUT_TOKENS
    assert agent.primary.config.request_timeout_seconds == INTAKE_TIMEOUT_SECONDS
    assert agent.fallback.config.max_output_tokens == INTAKE_MAX_OUTPUT_TOKENS
    assert INTAKE_MAX_KEY_ATTEMPTS == 2
