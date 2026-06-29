"""Gemini runtime foundation for Phase 7.

Tests use the mock provider. The real provider is deliberately optional and
uses only the standard library so the repository does not gain a new runtime
dependency at this stage.
"""

from __future__ import annotations

import json
import os
import threading
import time
import urllib.error
import urllib.request
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Protocol

from traffic_rag.runtime.cache import sha256_text


DEFAULT_ENV_PATH = Path("config/gemini.keys.env")
DEFAULT_MODEL_ID = "gemini-3.1-flash-lite"
CONFIG_VERSION = "phase7-gemini-runtime-v1"
RATE_LIMIT_ERRORS = {"rate_limit", "quota_exceeded"}


class GeminiRuntimeError(RuntimeError):
    def __init__(self, error_class: str, message: str = "") -> None:
        super().__init__(message or error_class)
        self.error_class = error_class


class GeminiProvider(Protocol):
    def generate(self, *, prompt: str, model_id: str, api_key: str, timeout_seconds: float) -> dict[str, Any]:
        ...


@dataclass(frozen=True)
class GeminiRuntimeConfig:
    provider: str = "mock"
    model_id: str = DEFAULT_MODEL_ID
    api_keys: tuple[str, ...] = ()
    request_timeout_seconds: float = 30.0
    max_retries_per_key: int = 1
    rotate_on_rate_limit: bool = True
    rotate_on_quota_exceeded: bool = True
    rate_limit_cooldown_seconds: float = 60.0
    quota_cooldown_seconds: float = 21600.0
    fail_closed_on_all_keys_exhausted: bool = True
    config_version: str = CONFIG_VERSION


def load_env_file(path: Path | str = DEFAULT_ENV_PATH) -> dict[str, str]:
    env_path = Path(path)
    if not env_path.exists():
        return {}
    values: dict[str, str] = {}
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        name, value = line.split("=", 1)
        values[name.strip()] = value.strip().strip('"').strip("'")
    return values


def parse_bool(value: str | None, *, default: bool) -> bool:
    if value is None:
        return default
    return value.strip().casefold() in {"1", "true", "yes", "y", "on"}


def parse_key_pool(raw: str | None) -> tuple[str, ...]:
    if not raw:
        return ()
    normalized = raw.replace(";", ",").replace("\n", ",")
    keys = []
    seen = set()
    for item in normalized.split(","):
        key = item.strip()
        if key and key not in seen:
            keys.append(key)
            seen.add(key)
    return tuple(keys)


def redacted_key_id(api_key: str) -> str:
    return f"key_sha256:{sha256_text(api_key)[:12]}"


def config_from_env(
    env: dict[str, str] | None = None,
    *,
    env_path: Path | str = DEFAULT_ENV_PATH,
) -> GeminiRuntimeConfig:
    values = dict(load_env_file(env_path))
    values.update(env if env is not None else os.environ)
    return GeminiRuntimeConfig(
        provider=values.get("GEMINI_PROVIDER", "mock"),
        model_id=values.get("GEMINI_PRIMARY_MODEL", DEFAULT_MODEL_ID),
        api_keys=parse_key_pool(values.get("GEMINI_API_KEYS")),
        request_timeout_seconds=float(values.get("GEMINI_REQUEST_TIMEOUT_SECONDS", "30")),
        max_retries_per_key=int(values.get("GEMINI_MAX_RETRIES_PER_KEY", "1")),
        rotate_on_rate_limit=parse_bool(values.get("GEMINI_ROTATE_ON_RATE_LIMIT"), default=True),
        rotate_on_quota_exceeded=parse_bool(values.get("GEMINI_ROTATE_ON_QUOTA_EXCEEDED"), default=True),
        rate_limit_cooldown_seconds=float(values.get("GEMINI_RATE_LIMIT_COOLDOWN_SECONDS", "60")),
        quota_cooldown_seconds=float(values.get("GEMINI_QUOTA_COOLDOWN_SECONDS", "21600")),
        fail_closed_on_all_keys_exhausted=parse_bool(
            values.get("GEMINI_FAIL_CLOSED_ON_ALL_KEYS_EXHAUSTED"),
            default=True,
        ),
    )


class MockGeminiProvider:
    def __init__(self, responses: list[dict[str, Any]] | None = None, errors: list[str] | None = None) -> None:
        self.responses = list(responses or [{"answer": "mock answer", "citations": []}])
        self.errors = list(errors or [])
        self.calls: list[dict[str, Any]] = []

    def generate(self, *, prompt: str, model_id: str, api_key: str, timeout_seconds: float) -> dict[str, Any]:
        self.calls.append(
            {
                "prompt_sha256": sha256_text(prompt),
                "prompt": prompt,
                "model_id": model_id,
                "key_id": redacted_key_id(api_key),
                "timeout_seconds": timeout_seconds,
            }
        )
        if self.errors:
            raise GeminiRuntimeError(self.errors.pop(0))
        if len(self.responses) > 1:
            return self.responses.pop(0)
        return dict(self.responses[0])


class UrlLibGeminiProvider:
    endpoint_template = "https://generativelanguage.googleapis.com/v1beta/models/{model_id}:generateContent?key={api_key}"

    def generate(self, *, prompt: str, model_id: str, api_key: str, timeout_seconds: float) -> dict[str, Any]:
        payload = {
            "contents": [
                {
                    "parts": [
                        {"text": prompt},
                    ]
                }
            ]
        }
        request = urllib.request.Request(
            self.endpoint_template.format(model_id=model_id, api_key=api_key),
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=timeout_seconds) as response:
                body = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            error_class = "provider_error"
            if exc.code == 429:
                error_class = "rate_limit"
            elif exc.code in {401, 403}:
                error_class = "quota_exceeded"
            raise GeminiRuntimeError(error_class) from exc
        except TimeoutError as exc:
            raise GeminiRuntimeError("timeout") from exc
        except OSError as exc:
            raise GeminiRuntimeError("provider_error") from exc

        try:
            text = body["candidates"][0]["content"]["parts"][0]["text"]
        except (KeyError, IndexError, TypeError) as exc:
            raise GeminiRuntimeError("malformed_response") from exc
        try:
            parsed = json.loads(text)
        except json.JSONDecodeError:
            parsed = {"answer": text, "citations": []}
        return parsed


def validate_structured_response(response: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(response, dict):
        raise GeminiRuntimeError("malformed_response")
    if set(response) != {"answer", "citations"}:
        raise GeminiRuntimeError("malformed_response")
    answer = response.get("answer")
    citations = response.get("citations", [])
    if not isinstance(answer, str) or not answer.strip():
        raise GeminiRuntimeError("malformed_response")
    if not isinstance(citations, list) or not all(isinstance(item, str) for item in citations):
        raise GeminiRuntimeError("malformed_response")
    return {"answer": answer, "citations": citations}


class GeminiRuntime:
    def __init__(
        self,
        config: GeminiRuntimeConfig | None = None,
        provider: GeminiProvider | None = None,
        *,
        monotonic: Any = time.monotonic,
        provider_call_gate: Callable[[], None] | None = None,
    ) -> None:
        self.config = config or config_from_env()
        self._monotonic = monotonic
        self._pool_lock = threading.Lock()
        self._next_key_index = 0
        self._cooldown_until: dict[str, float] = {}
        self.provider_call_gate = provider_call_gate
        if provider is not None:
            self.provider = provider
        elif self.config.provider == "google_gemini":
            self.provider = UrlLibGeminiProvider()
        else:
            self.provider = MockGeminiProvider()

    def generate(
        self,
        *,
        prompt: str,
        query: str,
        request_id: str | None = None,
        retriever_variant: str | None = None,
        answer_generator_variant: str | None = None,
        cache_key_sha256: str | None = None,
        cache_hit: bool = False,
    ) -> dict[str, Any]:
        request_id = request_id or str(uuid.uuid4())
        started = time.perf_counter()
        keys = self.config.api_keys or ("mock-key",)
        ordered_keys = self._available_keys(keys)
        attempts = 0
        key_rotation_count = 0
        last_error = "not_attempted"

        if not ordered_keys:
            return self._fail_closed(
                request_id=request_id,
                query=query,
                started=started,
                retriever_variant=retriever_variant,
                answer_generator_variant=answer_generator_variant,
                cache_key_sha256=cache_key_sha256,
                cache_hit=cache_hit,
                provider_error_class="all_keys_exhausted",
                key_rotation_count=0,
                attempts=0,
            )

        for key_index, api_key in enumerate(ordered_keys):
            for _ in range(max(1, self.config.max_retries_per_key)):
                attempts += 1
                try:
                    if self.provider_call_gate is not None:
                        self.provider_call_gate()
                    response = self.provider.generate(
                        prompt=prompt,
                        model_id=self.config.model_id,
                        api_key=api_key,
                        timeout_seconds=self.config.request_timeout_seconds,
                    )
                    parsed = validate_structured_response(response)
                    self._mark_key_success(api_key, keys)
                    return {
                        "ok": True,
                        "answer": parsed["answer"],
                        "citations": parsed["citations"],
                        "meta": self._metadata(
                            request_id=request_id,
                            query=query,
                            started=started,
                            retriever_variant=retriever_variant,
                            answer_generator_variant=answer_generator_variant,
                            cache_key_sha256=cache_key_sha256,
                            cache_hit=cache_hit,
                            provider_error_class=None,
                            key_rotation_count=key_rotation_count,
                            attempts=attempts,
                        ),
                        "error": None,
                    }
                except GeminiRuntimeError as exc:
                    last_error = exc.error_class
                    if not self._should_rotate(exc.error_class):
                        return self._fail_closed(
                            request_id=request_id,
                            query=query,
                            started=started,
                            retriever_variant=retriever_variant,
                            answer_generator_variant=answer_generator_variant,
                            cache_key_sha256=cache_key_sha256,
                            cache_hit=cache_hit,
                            provider_error_class=exc.error_class,
                            key_rotation_count=key_rotation_count,
                            attempts=attempts,
                        )
                    self._mark_key_cooldown(api_key, exc.error_class)
                    break
            if key_index < len(ordered_keys) - 1:
                key_rotation_count += 1

        return self._fail_closed(
            request_id=request_id,
            query=query,
            started=started,
            retriever_variant=retriever_variant,
            answer_generator_variant=answer_generator_variant,
            cache_key_sha256=cache_key_sha256,
            cache_hit=cache_hit,
            provider_error_class="all_keys_exhausted" if last_error in RATE_LIMIT_ERRORS else last_error,
            key_rotation_count=key_rotation_count,
            attempts=attempts,
        )

    def _should_rotate(self, error_class: str) -> bool:
        if error_class == "rate_limit":
            return self.config.rotate_on_rate_limit
        if error_class == "quota_exceeded":
            return self.config.rotate_on_quota_exceeded
        return False

    def _available_keys(self, keys: tuple[str, ...]) -> list[str]:
        now = float(self._monotonic())
        with self._pool_lock:
            start = self._next_key_index % len(keys)
            ordered = list(keys[start:] + keys[:start])
            return [key for key in ordered if self._cooldown_until.get(redacted_key_id(key), 0.0) <= now]

    def _mark_key_success(self, api_key: str, keys: tuple[str, ...]) -> None:
        with self._pool_lock:
            self._cooldown_until.pop(redacted_key_id(api_key), None)
            self._next_key_index = (keys.index(api_key) + 1) % len(keys)

    def _mark_key_cooldown(self, api_key: str, error_class: str) -> None:
        seconds = (
            self.config.rate_limit_cooldown_seconds
            if error_class == "rate_limit"
            else self.config.quota_cooldown_seconds
        )
        with self._pool_lock:
            self._cooldown_until[redacted_key_id(api_key)] = float(self._monotonic()) + max(0.0, seconds)

    def _metadata(
        self,
        *,
        request_id: str,
        query: str,
        started: float,
        retriever_variant: str | None,
        answer_generator_variant: str | None,
        cache_key_sha256: str | None,
        cache_hit: bool,
        provider_error_class: str | None,
        key_rotation_count: int,
        attempts: int,
    ) -> dict[str, Any]:
        return {
            "request_id": request_id,
            "query_sha256": sha256_text(query),
            "retriever_variant": retriever_variant,
            "answer_generator_variant": answer_generator_variant,
            "model_id": self.config.model_id,
            "config_version": self.config.config_version,
            "cache_key_sha256": cache_key_sha256,
            "cache_hit": cache_hit,
            "latency_ms_by_stage": {"gemini_generate": (time.perf_counter() - started) * 1000},
            "provider_error_class": provider_error_class,
            "key_rotation_count": key_rotation_count,
            "provider_attempts": attempts,
        }

    def _fail_closed(
        self,
        *,
        request_id: str,
        query: str,
        started: float,
        retriever_variant: str | None,
        answer_generator_variant: str | None,
        cache_key_sha256: str | None,
        cache_hit: bool,
        provider_error_class: str,
        key_rotation_count: int,
        attempts: int,
    ) -> dict[str, Any]:
        return {
            "ok": False,
            "answer": "",
            "citations": [],
            "meta": self._metadata(
                request_id=request_id,
                query=query,
                started=started,
                retriever_variant=retriever_variant,
                answer_generator_variant=answer_generator_variant,
                cache_key_sha256=cache_key_sha256,
                cache_hit=cache_hit,
                provider_error_class=provider_error_class,
                key_rotation_count=key_rotation_count,
                attempts=attempts,
            ),
            "error": {"class": provider_error_class, "message": "gemini runtime failed closed"},
        }
