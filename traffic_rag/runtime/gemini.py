"""Gemini runtime foundation for Phase 7.

Tests use the mock provider. The real provider is deliberately optional and
uses only the standard library so the repository does not gain a new runtime
dependency at this stage.
"""

from __future__ import annotations

import json
import math
import os
import threading
import time
import urllib.error
import urllib.request
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Protocol

from traffic_rag.api_usage import UsageTracker, load_usage_profiles
from traffic_rag.runtime.cache import sha256_text


DEFAULT_ENV_PATH = Path("config/gemini.keys.env")
DEFAULT_MODEL_ID = "gemini-3.5-flash-lite"
CONFIG_VERSION = "phase7-gemini-runtime-v1"
RATE_LIMIT_ERRORS = {"rate_limit", "quota_exceeded"}
GEMMA4_MODELS = {"gemma-4-26b-a4b-it", "gemma-4-31b-it"}


def default_usage_limits(model_id: str) -> tuple[int, int, int | None]:
    """Return safe 90%-RPD profiles; RPM remains capped at 12."""
    if model_id in GEMMA4_MODELS:
        return 12, 1350, None
    if model_id in {"gemini-3.1-flash-lite", "gemini-3.5-flash-lite"}:
        return 12, 450, 225_000
    return 12, 400, 200_000


class GeminiRuntimeError(RuntimeError):
    def __init__(self, error_class: str, message: str = "") -> None:
        super().__init__(message or error_class)
        self.error_class = error_class


def final_response_text(body: dict[str, Any]) -> str:
    try:
        parts = body["candidates"][0]["content"]["parts"]
    except (KeyError, IndexError, TypeError) as exc:
        raise GeminiRuntimeError("malformed_response") from exc
    final_parts = [
        part.get("text", "")
        for part in parts
        if isinstance(part, dict) and not part.get("thought") and isinstance(part.get("text"), str)
    ]
    text = "".join(final_parts).strip()
    if not text:
        raise GeminiRuntimeError("malformed_response")
    return text


def parse_json_object_text(text: str) -> dict[str, Any] | None:
    candidate = str(text).strip()
    if candidate.startswith("```"):
        lines = candidate.splitlines()
        if lines and lines[0].strip().casefold() in {"```", "```json"}:
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        candidate = "\n".join(lines).strip()
    try:
        parsed = json.loads(candidate)
    except json.JSONDecodeError:
        return None
    return parsed if isinstance(parsed, dict) else None


class GeminiProvider(Protocol):
    def generate(self, *, prompt: str, model_id: str, api_key: str, timeout_seconds: float) -> dict[str, Any]:
        ...


@dataclass(frozen=True)
class GeminiRuntimeConfig:
    provider: str = "mock"
    model_id: str = DEFAULT_MODEL_ID
    api_keys: tuple[str, ...] = ()
    antigravity_base_url: str = "http://127.0.0.1:8877/v1"
    request_timeout_seconds: float = 30.0
    max_output_tokens: int = 8192
    provider_streaming_enabled: bool = False
    max_retries_per_key: int = 1
    rotate_on_rate_limit: bool = True
    rotate_on_quota_exceeded: bool = True
    rate_limit_cooldown_seconds: float = 60.0
    quota_cooldown_seconds: float = 21600.0
    fail_closed_on_all_keys_exhausted: bool = True
    project_ids: tuple[str, ...] = ()
    usage_tracking_enabled: bool = True
    usage_database_path: Path = Path("state/gemini_api_usage.sqlite3")
    usage_profiles_path: Path = Path("config/gemini.usage-profiles.json")
    usage_rpm_limit: int | None = None
    usage_daily_limit: int | None = None
    usage_tpm_limit: int | None = None
    config_version: str = CONFIG_VERSION

    def __post_init__(self) -> None:
        default_rpm, default_daily, default_tpm = default_usage_limits(self.model_id)
        if self.usage_rpm_limit is None:
            object.__setattr__(self, "usage_rpm_limit", default_rpm)
        if self.usage_daily_limit is None:
            object.__setattr__(self, "usage_daily_limit", default_daily)
        if self.usage_tpm_limit is None and self.model_id not in GEMMA4_MODELS:
            object.__setattr__(self, "usage_tpm_limit", default_tpm)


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


def parse_project_ids(raw: str | None, *, api_keys: tuple[str, ...]) -> tuple[str, ...]:
    if raw:
        projects = tuple(item.strip() for item in raw.replace(";", ",").split(",") if item.strip())
        if len(projects) != len(api_keys):
            raise ValueError("GEMINI_API_PROJECTS must contain one project id per API key")
        return projects
    return tuple(redacted_key_id(key) for key in api_keys)


def redacted_key_id(api_key: str) -> str:
    return f"key_sha256:{sha256_text(api_key)[:12]}"


def config_from_env(
    env: dict[str, str] | None = None,
    *,
    env_path: Path | str = DEFAULT_ENV_PATH,
) -> GeminiRuntimeConfig:
    values = dict(load_env_file(env_path))
    values.update(env if env is not None else os.environ)
    api_keys = parse_key_pool(values.get("GEMINI_API_KEYS") or values.get("GEMINI_API_KEY"))
    model_id = values.get("GEMINI_PRIMARY_MODEL", DEFAULT_MODEL_ID)
    default_rpm, default_daily, default_tpm = default_usage_limits(model_id)
    profiles_path = Path(
        values.get("GEMINI_USAGE_PROFILES_PATH", "config/gemini.usage-profiles.json")
    )
    configured_profile = load_usage_profiles(profiles_path).get(model_id)
    if configured_profile is not None:
        default_rpm = configured_profile.rpm
        default_daily = configured_profile.rpd
        default_tpm = configured_profile.tpm
    tpm_raw = values.get("GEMINI_USAGE_TPM_LIMIT")
    tpm_limit = default_tpm
    if tpm_raw:
        tpm_limit = None if tpm_raw.strip().casefold() in {"unlimited", "none"} else int(tpm_raw)
    return GeminiRuntimeConfig(
        provider=values.get("GEMINI_PROVIDER", "mock"),
        model_id=model_id,
        api_keys=api_keys,
        antigravity_base_url=values.get("GEMINI_ANTIGRAVITY_BASE_URL", "http://127.0.0.1:8877/v1"),
        request_timeout_seconds=float(values.get("GEMINI_REQUEST_TIMEOUT_SECONDS", "30")),
        max_output_tokens=int(values.get("GEMINI_MAX_OUTPUT_TOKENS", "8192")),
        provider_streaming_enabled=parse_bool(values.get("GEMINI_PROVIDER_STREAMING_ENABLED"), default=False),
        max_retries_per_key=int(values.get("GEMINI_MAX_RETRIES_PER_KEY", "1")),
        rotate_on_rate_limit=parse_bool(values.get("GEMINI_ROTATE_ON_RATE_LIMIT"), default=True),
        rotate_on_quota_exceeded=parse_bool(values.get("GEMINI_ROTATE_ON_QUOTA_EXCEEDED"), default=True),
        rate_limit_cooldown_seconds=float(values.get("GEMINI_RATE_LIMIT_COOLDOWN_SECONDS", "60")),
        quota_cooldown_seconds=float(values.get("GEMINI_QUOTA_COOLDOWN_SECONDS", "21600")),
        fail_closed_on_all_keys_exhausted=parse_bool(
            values.get("GEMINI_FAIL_CLOSED_ON_ALL_KEYS_EXHAUSTED"),
            default=True,
        ),
        project_ids=parse_project_ids(values.get("GEMINI_API_PROJECTS"), api_keys=api_keys),
        usage_tracking_enabled=parse_bool(values.get("GEMINI_USAGE_TRACKING_ENABLED"), default=True),
        usage_database_path=Path(
            values.get("GEMINI_USAGE_DATABASE_PATH", "state/gemini_api_usage.sqlite3")
        ),
        usage_profiles_path=profiles_path,
        usage_rpm_limit=int(values.get("GEMINI_USAGE_RPM_LIMIT", str(default_rpm))),
        usage_daily_limit=int(values.get("GEMINI_USAGE_DAILY_LIMIT", str(default_daily))),
        usage_tpm_limit=tpm_limit,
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
        response = self.responses.pop(0) if len(self.responses) > 1 else self.responses[0]
        return response if hasattr(response, "usage") else dict(response)


class GeminiProviderResponse(dict[str, Any]):
    """Structured answer carrying non-serialized provider usage metadata."""

    def __init__(
        self,
        value: dict[str, Any],
        *,
        usage: dict[str, Any] | None = None,
        stream_metrics: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(value)
        self.usage = dict(usage or {})
        self.stream_metrics = dict(stream_metrics or {})


class UrlLibGeminiProvider:
    endpoint_template = "https://generativelanguage.googleapis.com/v1beta/models/{model_id}:generateContent?key={api_key}"
    stream_endpoint_template = "https://generativelanguage.googleapis.com/v1beta/models/{model_id}:streamGenerateContent?alt=sse&key={api_key}"

    def __init__(self, *, max_output_tokens: int = 8192, streaming_enabled: bool = False, thinking_level: str | None = None) -> None:
        self.max_output_tokens = max(1, int(max_output_tokens))
        self.streaming_enabled = bool(streaming_enabled)
        self.thinking_level = thinking_level or os.environ.get("GEMINI_THINKING_LEVEL")

    def generate(self, *, prompt: str, model_id: str, api_key: str, timeout_seconds: float) -> dict[str, Any]:
        generation_config: dict[str, Any] = {
            "maxOutputTokens": self.max_output_tokens,
            # The runtime contract is JSON-shaped for every model, not only
            # Gemma.  Enforce that at the provider boundary so legal-candidate
            # responses do not drift between JSON objects, prose, and markdown.
            "responseMimeType": "application/json",
        }
        if model_id in GEMMA4_MODELS:
            generation_config.update(
                {
                    "thinkingConfig": {"thinkingLevel": "minimal"},
                }
            )
        elif self.thinking_level and self.thinking_level.lower() in {"minimal", "low", "medium", "high"}:
            generation_config["thinkingConfig"] = {"thinkingLevel": self.thinking_level.lower()}
        payload = {
            "contents": [
                {
                    "parts": [
                        {"text": prompt},
                    ]
                }
            ],
            "generationConfig": generation_config,
        }
        endpoint = self.stream_endpoint_template if self.streaming_enabled else self.endpoint_template
        request = urllib.request.Request(
            endpoint.format(model_id=model_id, api_key=api_key),
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=timeout_seconds) as response:
                if self.streaming_enabled:
                    return self._read_stream(response)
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

        text = final_response_text(body)
        parsed = parse_json_object_text(text)
        if parsed is None:
            parsed = {"answer": text, "citations": []}
        return GeminiProviderResponse(parsed, usage=body.get("usageMetadata"))

    @staticmethod
    def _read_stream(response: Any) -> GeminiProviderResponse:
        started = time.perf_counter()
        first_chunk_ms: float | None = None
        text_parts: list[str] = []
        usage: dict[str, Any] = {}
        chunk_count = 0
        for raw_line in response:
            line = raw_line.decode("utf-8").strip()
            if not line.startswith("data:"):
                continue
            try:
                body = json.loads(line.removeprefix("data:").strip())
            except json.JSONDecodeError as exc:
                raise GeminiRuntimeError("malformed_response") from exc
            chunk_count += 1
            if first_chunk_ms is None:
                first_chunk_ms = (time.perf_counter() - started) * 1000
            usage_metadata = body.get("usageMetadata")
            if isinstance(usage_metadata, dict):
                usage = usage_metadata
            candidates = body.get("candidates") or []
            parts = ((candidates[0].get("content") or {}).get("parts") or []) if candidates else []
            text_parts.extend(
                part.get("text", "")
                for part in parts
                if isinstance(part, dict) and not part.get("thought") and isinstance(part.get("text"), str)
            )
        text = "".join(text_parts).strip()
        if not text:
            raise GeminiRuntimeError("malformed_response")
        parsed = parse_json_object_text(text)
        if parsed is None:
            parsed = {"answer": text, "citations": []}
        return GeminiProviderResponse(
            parsed,
            usage=usage,
            stream_metrics={
                "enabled": True,
                "chunk_count": chunk_count,
                "first_chunk_ms": round(first_chunk_ms or 0.0, 3),
                "duration_ms": round((time.perf_counter() - started) * 1000, 3),
            },
        )


class AntigravityProvider:
    """OpenAI-compatible adapter for the local rotating Antigravity account pool."""

    def __init__(self, *, base_url: str, max_output_tokens: int = 8192) -> None:
        self.base_url = base_url.rstrip("/")
        self.max_output_tokens = max(1, int(max_output_tokens))

    def generate(self, *, prompt: str, model_id: str, api_key: str, timeout_seconds: float) -> dict[str, Any]:
        payload = {
            "model": model_id,
            "temperature": 0,
            "max_tokens": self.max_output_tokens,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": "Chỉ trả về một JSON object hợp lệ đúng schema được yêu cầu."},
                {"role": "user", "content": prompt},
            ],
        }
        request = urllib.request.Request(
            f"{self.base_url}/chat/completions",
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {api_key or 'local-antigravity'}",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=timeout_seconds) as response:
                body = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            error_class = "rate_limit" if exc.code == 429 else "quota_exceeded" if exc.code in {401, 403} else "provider_error"
            raise GeminiRuntimeError(error_class) from exc
        except TimeoutError as exc:
            raise GeminiRuntimeError("timeout") from exc
        except (OSError, ValueError) as exc:
            raise GeminiRuntimeError("provider_error") from exc

        choices = body.get("choices") or []
        content = ((choices[0].get("message") or {}).get("content") or "") if choices else ""
        parsed = parse_json_object_text(content)
        if parsed is None:
            parsed = {"answer": str(content), "citations": []}
        usage = body.get("usage") or {}
        return GeminiProviderResponse(parsed, usage={
            "promptTokenCount": usage.get("prompt_tokens", 0),
            "candidatesTokenCount": usage.get("completion_tokens", 0),
            "totalTokenCount": usage.get("total_tokens", 0),
        })


def validate_structured_response(response: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(response, dict):
        raise GeminiRuntimeError("malformed_response")
    if not set(response) <= {"answer", "citations", "claim_support"} or not {"answer", "citations"} <= set(response):
        raise GeminiRuntimeError("malformed_response")
    answer = response.get("answer")
    citations = response.get("citations", [])
    if not isinstance(answer, str) or not answer.strip():
        raise GeminiRuntimeError("malformed_response")
    if not isinstance(citations, list) or not all(isinstance(item, str) for item in citations):
        raise GeminiRuntimeError("malformed_response")
    parsed: dict[str, Any] = {"answer": answer, "citations": citations}
    if "claim_support" in response:
        claim_support = response.get("claim_support")
        if not isinstance(claim_support, dict):
            raise GeminiRuntimeError("malformed_response")
        if not all(
            isinstance(claim_id, str)
            and isinstance(chunk_ids, list)
            and all(isinstance(chunk_id, str) for chunk_id in chunk_ids)
            for claim_id, chunk_ids in claim_support.items()
        ):
            raise GeminiRuntimeError("malformed_response")
        parsed["claim_support"] = claim_support
    return parsed


def usage_projection(response: dict[str, Any] | None = None) -> dict[str, int]:
    usage = getattr(response, "usage", None) if response is not None else None
    if not isinstance(usage, dict):
        usage = {}

    def _count(name: str) -> int:
        try:
            return max(0, int(usage.get(name) or 0))
        except (TypeError, ValueError):
            return 0

    return {
        "input_tokens": _count("promptTokenCount"),
        "output_tokens": _count("candidatesTokenCount"),
        "thought_tokens": _count("thoughtsTokenCount"),
        "total_tokens": _count("totalTokenCount"),
        "cached_tokens": _count("cachedContentTokenCount"),
    }


class GeminiRuntime:
    def __init__(
        self,
        config: GeminiRuntimeConfig | None = None,
        provider: GeminiProvider | None = None,
        *,
        monotonic: Any = time.monotonic,
        provider_call_gate: Callable[[], None] | None = None,
        usage_tracker: UsageTracker | None = None,
    ) -> None:
        self.config = config or config_from_env()
        self._monotonic = monotonic
        self._pool_lock = threading.Lock()
        self._next_key_index = 0
        self._cooldown_until: dict[str, float] = {}
        self.provider_call_gate = provider_call_gate
        self.usage_tracker = usage_tracker
        if (
            self.usage_tracker is None
            and self.config.provider == "google_gemini"
            and self.config.usage_tracking_enabled
        ):
            self.usage_tracker = UsageTracker(
                self.config.usage_database_path,
                rpm_limit=int(self.config.usage_rpm_limit),
                daily_limit=int(self.config.usage_daily_limit),
                tpm_limit=self.config.usage_tpm_limit,
            )
        if provider is not None:
            self.provider = provider
        elif self.config.provider == "google_gemini":
            self.provider = UrlLibGeminiProvider(
                max_output_tokens=self.config.max_output_tokens,
                streaming_enabled=self.config.provider_streaming_enabled,
                thinking_level=os.environ.get("GEMINI_THINKING_LEVEL"),
            )
        elif self.config.provider == "antigravity":
            self.provider = AntigravityProvider(
                base_url=self.config.antigravity_base_url,
                max_output_tokens=self.config.max_output_tokens,
            )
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
        model_id: str | None = None,
        task_role: str = "rag",
        response_validator: Callable[[dict[str, Any]], dict[str, Any]] = validate_structured_response,
        rotate_on_errors: frozenset[str] = frozenset(),
        max_key_attempts: int | None = None,
        timeout_seconds: float | None = None,
    ) -> dict[str, Any]:
        selected_model_id = str(model_id or self.config.model_id)
        request_id = request_id or str(uuid.uuid4())
        started = time.perf_counter()
        keys = self.config.api_keys or ("mock-key",)
        ordered_keys = self._available_keys(keys)
        if max_key_attempts is not None:
            ordered_keys = ordered_keys[: max(1, int(max_key_attempts))]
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
                model_id=selected_model_id,
                task_role=task_role,
            )

        for key_index, api_key in enumerate(ordered_keys):
            project_id = self._project_id_for_key(api_key, keys)
            for _ in range(max(1, self.config.max_retries_per_key)):
                estimated_input_tokens = self._estimate_input_tokens(prompt)
                reservation_id: str | None = None
                if self.usage_tracker is not None:
                    decision = self.usage_tracker.reserve(
                        project_id=project_id,
                        model_id=selected_model_id,
                        estimated_input_tokens=estimated_input_tokens,
                    )
                    if not decision.allowed:
                        last_error = "local_usage_threshold"
                        break
                    reservation_id = decision.reservation_id
                attempts += 1
                provider_call_started = False
                try:
                    if self.provider_call_gate is not None:
                        self.provider_call_gate()
                    provider_call_started = True
                    response = self.provider.generate(
                        prompt=prompt,
                        model_id=selected_model_id,
                        api_key=api_key,
                        timeout_seconds=float(timeout_seconds if timeout_seconds is not None else self.config.request_timeout_seconds),
                    )
                    self._record_provider_usage(
                        response=response,
                        reservation_id=reservation_id,
                        estimated_input_tokens=estimated_input_tokens,
                    )
                    parsed = response_validator(response)
                    self._mark_key_success(api_key, keys)
                    return {
                        "ok": True,
                        **parsed,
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
                            usage=usage_projection(response),
                            stream_metrics=getattr(response, "stream_metrics", None),
                            model_id=selected_model_id,
                            task_role=task_role,
                        ),
                        "error": None,
                    }
                except GeminiRuntimeError as exc:
                    if self.usage_tracker is not None and reservation_id is not None:
                        if provider_call_started:
                            self.usage_tracker.commit(
                                reservation_id,
                                input_tokens=estimated_input_tokens,
                                total_tokens=estimated_input_tokens,
                            )
                        else:
                            self.usage_tracker.cancel(reservation_id)
                    last_error = exc.error_class
                    if not self._should_rotate(exc.error_class) and exc.error_class not in rotate_on_errors:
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
                            model_id=selected_model_id,
                            task_role=task_role,
                        )
                    if exc.error_class in RATE_LIMIT_ERRORS:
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
            model_id=selected_model_id,
            task_role=task_role,
        )

    def _should_rotate(self, error_class: str) -> bool:
        if error_class == "rate_limit":
            return self.config.rotate_on_rate_limit
        if error_class == "quota_exceeded":
            return self.config.rotate_on_quota_exceeded
        return False

    def _project_id_for_key(self, api_key: str, keys: tuple[str, ...]) -> str:
        if self.config.project_ids:
            return self.config.project_ids[keys.index(api_key)]
        return redacted_key_id(api_key)

    @staticmethod
    def _estimate_input_tokens(prompt: str) -> int:
        # Deliberately conservative for Vietnamese and mixed legal text.
        return max(1, math.ceil(len(str(prompt)) / 2))

    def _record_provider_usage(
        self,
        *,
        response: dict[str, Any],
        reservation_id: str | None,
        estimated_input_tokens: int,
    ) -> None:
        if self.usage_tracker is None or reservation_id is None:
            return
        usage = getattr(response, "usage", None)
        if not isinstance(usage, dict) or not usage:
            self.usage_tracker.commit(
                reservation_id,
                input_tokens=estimated_input_tokens,
                total_tokens=estimated_input_tokens,
            )
            return
        self.usage_tracker.commit(
            reservation_id,
            input_tokens=int(usage.get("promptTokenCount") or 0),
            output_tokens=int(usage.get("candidatesTokenCount") or 0),
            thought_tokens=int(usage.get("thoughtsTokenCount") or 0),
            total_tokens=int(usage.get("totalTokenCount") or 0),
        )

    def _available_keys(self, keys: tuple[str, ...]) -> list[str]:
        now = float(self._monotonic())
        with self._pool_lock:
            start = self._next_key_index % len(keys)
            ordered = list(keys[start:] + keys[:start])
            return [key for key in ordered if self._cooldown_until.get(redacted_key_id(key), 0.0) <= now]

    def usage_status(self) -> list[dict[str, object]]:
        if self.usage_tracker is None:
            return []
        keys = self.config.api_keys or ()
        projects = self.config.project_ids or tuple(redacted_key_id(key) for key in keys)
        return [
            self.usage_tracker.status(project_id=project_id, model_id=self.config.model_id)
            for project_id in dict.fromkeys(projects)
        ]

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
        usage: dict[str, int] | None = None,
        stream_metrics: dict[str, Any] | None = None,
        model_id: str | None = None,
        task_role: str = "rag",
    ) -> dict[str, Any]:
        latency_ms = (time.perf_counter() - started) * 1000
        return {
            "request_id": request_id,
            "query_sha256": sha256_text(query),
            "retriever_variant": retriever_variant,
            "answer_generator_variant": answer_generator_variant,
            "model_id": model_id or self.config.model_id,
            "config_version": self.config.config_version,
            "cache_key_sha256": cache_key_sha256,
            "cache_hit": cache_hit,
            "latency_ms": latency_ms,
            "latency_ms_by_stage": {"gemini_generate": latency_ms},
            "provider_error_class": provider_error_class,
            "key_rotation_count": key_rotation_count,
            "provider_attempts": attempts,
            "task_role": task_role,
            "usage": usage or usage_projection(),
            "provider_stream": dict(stream_metrics or {"enabled": False}),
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
        model_id: str | None = None,
        task_role: str = "rag",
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
                usage=usage_projection(),
                model_id=model_id,
                task_role=task_role,
            ),
            "error": {"class": provider_error_class, "message": "gemini runtime failed closed"},
        }
