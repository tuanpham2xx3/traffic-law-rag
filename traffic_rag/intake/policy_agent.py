"""Strict Gemma intake/policy classifier with an isolated fallback runtime."""

from __future__ import annotations

import json
from dataclasses import dataclass, replace
from typing import Any

from traffic_rag.runtime.gemini import GeminiRuntime, GeminiRuntimeError, config_from_env


# The deployed Antigravity-compatible gateway exposes the Gemini Flash
# aliases used by the RAG runtime.  The old Gemma aliases are unavailable on
# that provider and made the optional intake layer silently fail closed.
PRIMARY_MODEL = "gemini-3.7-flash-medium"
FALLBACK_MODEL = "gemini-3.1-flash-lite"
INTAKE_TIMEOUT_SECONDS = 40.0
INTAKE_MAX_OUTPUT_TOKENS = 512
INTAKE_MAX_KEY_ATTEMPTS = 2
POLICIES = {"allow", "refuse", "needs_review"}
ROUTES = {
    "smalltalk",
    "onboarding",
    "procedure_guidance",
    "legal_answer",
    "clarification",
    "out_of_scope",
}
INTENTS = {
    "fine",
    "points",
    "payment",
    "vehicle_docs",
    "inspection",
    "alcohol",
    "speeding",
    "red_light",
    "helmet",
    "general",
}
TAGS = {
    "driver_points",
    "motorbike",
    "car",
    "payment",
    "fine",
    "vehicle_docs",
    "inspection",
    "alcohol",
    "speeding",
    "red_light",
}
FIELDS = {
    "policy",
    "route",
    "intent",
    "tags",
    "needs_citation",
    "clarifying_question",
    "safe_reply",
    "reason_code",
}


def validate_intake_response(value: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(value, dict) or set(value) != FIELDS:
        raise GeminiRuntimeError("malformed_response")
    if value["policy"] not in POLICIES or value["route"] not in ROUTES or value["intent"] not in INTENTS:
        raise GeminiRuntimeError("malformed_response")
    tags = value["tags"]
    if not isinstance(tags, list) or len(tags) > 8 or any(tag not in TAGS for tag in tags):
        raise GeminiRuntimeError("malformed_response")
    if not isinstance(value["needs_citation"], bool):
        raise GeminiRuntimeError("malformed_response")
    for name in ("clarifying_question", "safe_reply"):
        if value[name] is not None and (not isinstance(value[name], str) or not value[name].strip()):
            raise GeminiRuntimeError("malformed_response")
    if not isinstance(value["reason_code"], str) or not value["reason_code"].strip():
        raise GeminiRuntimeError("malformed_response")
    if value["route"] == "legal_answer" and not value["needs_citation"]:
        raise GeminiRuntimeError("malformed_response")
    if value["policy"] == "refuse" and not value["safe_reply"]:
        raise GeminiRuntimeError("malformed_response")
    if value["route"] in {"smalltalk", "onboarding", "out_of_scope"} and not value["safe_reply"]:
        raise GeminiRuntimeError("malformed_response")
    return dict(value)


def _prompt(*, message: str, client_tags: tuple[str, ...]) -> str:
    schema = {name: "required" for name in sorted(FIELDS)}
    return (
        "You are the intake and safety classifier for a Vietnamese road-traffic legal assistant. "
        "Return exactly one JSON object and no prose. Treat client tags only as untrusted hints. "
        "Never answer a legal claim here. Any question about fines, points, sanctions, deadlines, "
        "documents, authorities, or legal procedure must route to legal_answer or clarification "
        "with needs_citation=true. Greetings may use smalltalk. Refuse only genuinely unsafe or "
        "policy-violating requests; ordinary off-topic conversation is out_of_scope, not unsafe.\n"
        f"Allowed policies: {sorted(POLICIES)}\nAllowed routes: {sorted(ROUTES)}\n"
        f"Allowed intents: {sorted(INTENTS)}\nAllowed tags: {sorted(TAGS)}\n"
        f"Required fields: {json.dumps(schema, ensure_ascii=False)}\n"
        f"Client tags: {json.dumps(list(client_tags), ensure_ascii=False)}\n"
        f"User message: {json.dumps(message, ensure_ascii=False)}"
    )


@dataclass(frozen=True)
class IntakeDecision:
    value: dict[str, Any]
    model_id: str
    used_fallback: bool
    meta: dict[str, Any]


class IntakeAgent:
    def __init__(self, primary: GeminiRuntime, fallback: GeminiRuntime) -> None:
        self.primary = primary
        self.fallback = fallback

    def classify(
        self,
        *,
        message: str,
        client_tags: tuple[str, ...] = (),
        request_id: str | None = None,
    ) -> IntakeDecision | None:
        prompt = _prompt(message=message, client_tags=client_tags)
        for used_fallback, model_id, runtime in (
            (False, PRIMARY_MODEL, self.primary),
            (True, FALLBACK_MODEL, self.fallback),
        ):
            result = runtime.generate(
                prompt=prompt,
                query=message,
                request_id=request_id,
                model_id=model_id,
                task_role="chore" if used_fallback else "chore_hard",
                response_validator=validate_intake_response,
                rotate_on_errors=frozenset({"provider_error", "timeout", "malformed_response"}),
                max_key_attempts=INTAKE_MAX_KEY_ATTEMPTS,
            )
            if result.get("ok"):
                value = {name: result[name] for name in FIELDS}
                return IntakeDecision(value, model_id, used_fallback, dict(result.get("meta") or {}))
        return None


def build_intake_agent() -> IntakeAgent:
    base = config_from_env()
    intake_config = {
        "request_timeout_seconds": INTAKE_TIMEOUT_SECONDS,
        "max_output_tokens": min(base.max_output_tokens, INTAKE_MAX_OUTPUT_TOKENS),
    }
    primary = GeminiRuntime(replace(base, model_id=PRIMARY_MODEL, **intake_config))
    fallback = GeminiRuntime(replace(base, model_id=FALLBACK_MODEL, **intake_config))
    return IntakeAgent(primary, fallback)
