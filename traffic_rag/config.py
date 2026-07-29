"""Typed production configuration with fail-fast validation."""

from __future__ import annotations

import hashlib
import hmac
import json
import math
import os
import re
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import TYPE_CHECKING, Mapping
from urllib.parse import urlparse

if TYPE_CHECKING:
    from traffic_rag.runtime.rf15_rollout import RF15RolloutConfig


PUBLIC_HOST = "hoidapgiaothong.pqt69.site"
API_HOST = "apihoidapgiaothong.pqt69.site"
OPS_HOST = "opshoidapgiaothong.pqt69.site"
DEFAULT_ALLOWED_ORIGIN = f"https://{PUBLIC_HOST}"
DEFAULT_ROOT = Path("/home/daytona/traffic-rag")
SUPPORTED_CORPUS_SCHEMA_VERSIONS = ("corpus-v1",)
SECRET_NAME_RE = re.compile(r"(SECRET|TOKEN|KEY|PASSWORD|CREDENTIAL)", re.IGNORECASE)
RF15_CONFIG_SCHEMA_VERSION = "rf15-rollout-config-v1"
RF15_ASSIGNMENT_SECRET_ENV = "TRAFFIC_RAG_RF15_ASSIGNMENT_SECRET"
RF15_DEFAULT_CONFIG_VERSION = "rf15-default-off"
RF15_DEFAULT_ROLLOUT_STEP = "rf15:off"
RF15_CONFIG_LABEL_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")
RF15_FINGERPRINT_RE = re.compile(r"^[0-9a-f]{64}$")
SECRET_PLACEHOLDER_MARKERS = ("<", ">", "CHANGE_ME", "REPLACE_ME", "TODO")


class ConfigError(ValueError):
    """Raised when production configuration is unsafe or incomplete."""


class AppMode(str, Enum):
    PRODUCTION = "production"
    DEMO_IP = "demo_ip"


class HistoryBackend(str, Enum):
    DISABLED = "disabled"
    SUPABASE = "supabase"
    SQLITE_DEMO = "sqlite_demo"


class DemoIdentityMode(str, Enum):
    IP_PLUS_COOKIE = "ip_plus_cookie"
    IP_ONLY = "ip_only"


class RF15Mode(str, Enum):
    OFF = "off"
    SHADOW = "shadow"
    CANARY = "canary"
    SERVE = "serve"


def _rf15_percent_fingerprint_value(value: float) -> str:
    return format(float(value), ".8f").rstrip("0").rstrip(".") or "0"


def seal_rf15_config_fingerprint(
    *,
    mode: RF15Mode | str,
    canary_percent: float,
    kill_switch: bool,
    config_version: str,
    rollout_step: str,
) -> str:
    """Return the canonical RF15 rollout fingerprint shared with runtime."""

    if isinstance(canary_percent, bool) or not isinstance(canary_percent, (int, float)):
        raise ConfigError("RF15 canary percent must be a finite number")
    if not math.isfinite(float(canary_percent)):
        raise ConfigError("RF15 canary percent must be a finite number")
    rendered_mode = mode.value if isinstance(mode, RF15Mode) else str(mode)
    payload = {
        "canary_percent": _rf15_percent_fingerprint_value(canary_percent),
        "config_version": config_version,
        "kill_switch": kill_switch,
        "mode": rendered_mode,
        "rollout_step": rollout_step,
        "schema_version": RF15_CONFIG_SCHEMA_VERSION,
    }
    canonical = json.dumps(
        payload,
        ensure_ascii=True,
        allow_nan=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


def _env(env: Mapping[str, str] | None) -> Mapping[str, str]:
    return os.environ if env is None else env


def _path(value: str | None, default: Path) -> Path:
    raw = value.strip() if isinstance(value, str) else ""
    return Path(raw) if raw else default


def _int_between(name: str, value: str | None, *, default: int, minimum: int, maximum: int) -> int:
    raw = value.strip() if isinstance(value, str) else ""
    if not raw:
        result = default
    else:
        if raw.casefold() in {"true", "false"} or not raw.isdigit():
            raise ConfigError(f"{name} must be an integer")
        result = int(raw)
    if not minimum <= result <= maximum:
        raise ConfigError(f"{name} must be between {minimum} and {maximum}")
    return result


def _bool(name: str, value: str | None, *, default: bool) -> bool:
    raw = value.strip().casefold() if isinstance(value, str) else ""
    if not raw:
        return default
    if raw in {"1", "true", "yes", "y", "on"}:
        return True
    if raw in {"0", "false", "no", "n", "off"}:
        return False
    raise ConfigError(f"{name} must be true or false")


def _float_between(name: str, value: str | None, *, default: float, minimum: float, maximum: float) -> float:
    raw = value.strip() if isinstance(value, str) else ""
    try:
        result = default if not raw else float(raw)
    except ValueError as exc:
        raise ConfigError(f"{name} must be a number") from exc
    if not minimum <= result <= maximum:
        raise ConfigError(f"{name} must be between {minimum} and {maximum}")
    return result


def _csv(value: str | None, default: tuple[str, ...]) -> tuple[str, ...]:
    raw = value.strip() if isinstance(value, str) else ""
    if not raw:
        return default
    result = tuple(item.strip() for item in raw.split(",") if item.strip())
    if not result:
        raise ConfigError("comma-separated value cannot be empty")
    return result


def _enum_value(name: str, value: str | None, enum_type: type[Enum], *, default: Enum) -> Enum:
    raw = value.strip().casefold() if isinstance(value, str) else ""
    try:
        return enum_type(raw) if raw else default
    except ValueError as exc:
        allowed = ", ".join(str(item.value) for item in enum_type)
        raise ConfigError(f"{name} must be one of: {allowed}") from exc


def _validate_hostname(name: str, host: str) -> None:
    if host == "*":
        raise ConfigError("wildcard hosts are forbidden")
    if not host or "/" in host or ":" in host or host.startswith(".") or host.endswith("."):
        raise ConfigError(f"{name} must be a bare hostname")


def _validate_no_secret_in_public_config(values: Mapping[str, str]) -> None:
    for name, value in values.items():
        if not name.startswith("TRAFFIC_RAG_"):
            continue
        if SECRET_NAME_RE.search(name) and value:
            raise ConfigError(f"{name} must not be supplied through public app config")


@dataclass(frozen=True)
class ProductionConfig:
    app_mode: AppMode = AppMode.PRODUCTION
    history_backend: HistoryBackend = HistoryBackend.DISABLED
    demo_identity_mode: DemoIdentityMode = DemoIdentityMode.IP_PLUS_COOKIE
    public_host: str = PUBLIC_HOST
    api_host: str = API_HOST
    ops_host: str = OPS_HOST
    public_hosts: tuple[str, ...] = ()
    api_hosts: tuple[str, ...] = ()
    ops_hosts: tuple[str, ...] = ()
    allowed_origin: str = DEFAULT_ALLOWED_ORIGIN
    app_root: Path = DEFAULT_ROOT
    corpus_dir: Path = DEFAULT_ROOT / "corpus" / "current"
    sqlite_path: Path = DEFAULT_ROOT / "state" / "runtime.sqlite3"
    demo_history_path: Path = DEFAULT_ROOT / "state" / "demo-history.sqlite3"
    chunks_path: Path | None = None
    state_db_path: Path | None = None
    frontend_dist: Path = Path("frontend/dist")
    session_cookie_name: str = "__Host-traffic_rag_session"
    session_lifetime_seconds: int = 1800
    session_signing_secret_env: str = "TRAFFIC_RAG_SESSION_SECRET"
    turnstile_secret_env: str = "TRAFFIC_RAG_TURNSTILE_SECRET"
    demo_identity_secret_env: str = "TRAFFIC_RAG_DEMO_IDENTITY_SECRET"
    access_audience_env: str = "TRAFFIC_RAG_CF_ACCESS_AUDIENCE"
    access_issuer_env: str = "TRAFFIC_RAG_CF_ACCESS_ISSUER"
    access_owner_email_env: str = "TRAFFIC_RAG_CF_ACCESS_OWNER_EMAIL"
    turnstile_verify_timeout_seconds: int = 5
    turnstile_connect_timeout_seconds: int = 2
    turnstile_max_age_seconds: int = 300
    access_jwks_url: str = ""
    access_jwks_ttl_seconds: int = 300
    auth_clock_skew_seconds: int = 30
    auth_request_timeout_seconds: int = 5
    queue_capacity: int = 40
    max_queue_wait_seconds: int = 20
    gemini_concurrency: int = 8
    global_rpm: int = 60
    session_rpm: int = 6
    session_daily_limit: int = 30
    demo_owner_rpm: int = 12
    demo_network_rpm: int = 30
    demo_session_attempts_per_5m: int = 30
    demo_history_read_rpm: int = 120
    demo_history_mutation_rpm: int = 30
    demo_network_history_read_rpm: int = 240
    demo_network_history_mutation_rpm: int = 60
    demo_network_sse_concurrency: int = 8
    global_sse_concurrency: int = 40
    max_body_bytes: int = 32 * 1024
    max_context_messages: int = 6
    max_context_chars: int = 4000
    default_retriever: str = "bm25_safe_router"
    candidate_retriever: str = "routed_intent_rerank"
    router_variant: str = "rule_router"
    rollback_retriever: str = "bm25_safe_router"
    rollback_retriever_variant: str = "bm25_safe_router"
    rf15_mode: RF15Mode = RF15Mode.OFF
    rf15_canary_percent: float = 0.0
    rf15_kill_switch: bool = True
    rf15_config_version: str = RF15_DEFAULT_CONFIG_VERSION
    rf15_rollout_step: str = RF15_DEFAULT_ROLLOUT_STEP
    rf15_config_fingerprint: str = ""
    rf15_assignment_secret_env: str = RF15_ASSIGNMENT_SECRET_ENV
    rf15_shadow_daily_request_budget: int = 50
    rf15_provider_daily_request_budget: int = 400
    rf15_candidate_max_leaves: int = 4
    live_canary_enabled: bool = False
    live_canary_capture_enabled: bool = False
    live_canary_percent: float = 5.0
    live_canary_candidate_retriever: str = "bm25_validity_location_locked_candidate"
    live_canary_control_retriever: str = "bm25_safe_router"
    live_canary_rollback_retriever: str = "bm25_safe_router"
    live_canary_environment: str = "local"
    live_canary_observation_window_id: str = ""
    live_canary_observation_log_path: Path | None = None
    live_canary_router_access_log_path: Path | None = None
    live_canary_rollback_log_path: Path | None = None
    live_canary_kill_switch: bool = False
    live_canary_candidate_disabled: bool = False
    model_id: str = "gemini-3.1-flash-lite"
    supported_corpus_schema_versions: tuple[str, ...] = SUPPORTED_CORPUS_SCHEMA_VERSIONS
    expose_docs: bool = False
    docs_enabled: bool = False
    dry_run_auth: bool = True
    bind_host: str = "127.0.0.1"
    bind_port: int = 8000
    uvicorn_workers: int = 1
    cloudflared_protocol: str = "http2"
    deployment_runtime: str = "direct_python"
    process_supervisor: str = "supervisor_daytona_entrypoint"
    global_daily_limit: int = 4000
    per_project_rpm: int = 12
    per_project_daily_limit: int = 400
    request_timeout_seconds: float = 45.0
    sse_max_seconds: float = 60.0
    sse_poll_interval: float = 0.5
    sse_event_max_bytes: int = 65_536
    sse_per_session: int = 2
    provider_daily_request_budget: int = 400
    request_result_ttl_seconds: int = 3600
    idempotency_ttl_seconds: int = 3600
    session_retention_seconds: int = 86_400
    quota_ttl_seconds: int = 172_800
    feedback_ttl_seconds: int = 90 * 24 * 60 * 60
    audit_ttl_seconds: int = 30 * 24 * 60 * 60
    cache_ttl_seconds: int = 24 * 60 * 60
    cleanup_interval_seconds: int = 300
    api_usage_alert_interval_seconds: int = 60
    history_enabled: bool = False
    demo_history_ttl_seconds: int = 7 * 24 * 60 * 60
    demo_device_cookie_name: str = "__Host-traffic_rag_demo_device"
    demo_device_cookie_lifetime_seconds: int = 7 * 24 * 60 * 60
    demo_ipv6_prefix_length: int = 64
    supabase_url: str = ""
    supabase_jwks_url: str = ""
    supabase_jwt_issuer: str = ""
    supabase_jwt_audience: str = "authenticated"
    supabase_jwks_ttl_seconds: int = 300
    supabase_service_role_key_env: str = "TRAFFIC_RAG_SUPABASE_SERVICE_ROLE_KEY"
    chat_encryption_key_env: str = "TRAFFIC_RAG_CHAT_ENCRYPTION_KEY"
    chat_encryption_key_version: int = 1
    chat_content_ttl_seconds: int = 90 * 24 * 60 * 60
    new_conversations_per_minute: int = 10
    max_active_conversations_per_user: int = 100
    memory_compaction_enabled: bool = True
    memory_context_enabled: bool = True
    memory_rebuild_enabled: bool = True
    memory_context_token_budget: int = 800
    memory_compaction_message_threshold: int = 4
    memory_compaction_token_threshold: int = 600
    memory_conflict_max_attempts: int = 3
    memory_rebuild_max_attempts: int = 3
    memory_rebuild_lease_seconds: int = 60
    memory_rebuild_job_limit_per_user: int = 20
    memory_checkpoint_keep_count: int = 5
    memory_checkpoint_max_age_days: int = 30
    clarification_enabled: bool = True
    clarification_catalog_path: Path = Path("config/clarification_intents.yaml")
    clarification_max_rounds: int = 3
    clarification_ttl_seconds: int = 1800
    clarification_messages_per_minute: int = 20
    clarification_classifier_enabled: bool = False
    backup_enabled: bool = False
    backup_r2_bucket: str = "traffic-rag-private"
    backup_r2_prefix: str = "supabase-backups"
    backup_r2_endpoint_url: str = ""
    backup_encryption_key_env: str = "TRAFFIC_RAG_BACKUP_ENCRYPTION_KEY"
    backup_database_url_env: str = "TRAFFIC_RAG_BACKUP_DATABASE_URL"
    backup_health_path: Path | None = None
    backup_max_age_seconds: int = 36 * 60 * 60
    restore_drill_max_age_seconds: int = 8 * 24 * 60 * 60
    backup_retention_daily: int = 7
    backup_retention_weekly: int = 4
    backup_retention_monthly: int = 6
    commercial_catalog_path: Path = Path("config/commercial/catalog.json")

    def __post_init__(self) -> None:
        try:
            object.__setattr__(self, "app_mode", AppMode(self.app_mode))
            object.__setattr__(self, "history_backend", HistoryBackend(self.history_backend))
            object.__setattr__(self, "demo_identity_mode", DemoIdentityMode(self.demo_identity_mode))
            object.__setattr__(self, "rf15_mode", RF15Mode(self.rf15_mode))
        except ValueError as exc:
            raise ConfigError("invalid app/history/identity/RF15 mode") from exc
        if not str(self.rf15_config_fingerprint or "").strip() and self.rf15_mode == RF15Mode.OFF:
            object.__setattr__(
                self,
                "rf15_config_fingerprint",
                seal_rf15_config_fingerprint(
                    mode=self.rf15_mode,
                    canary_percent=self.rf15_canary_percent,
                    kill_switch=self.rf15_kill_switch,
                    config_version=self.rf15_config_version,
                    rollout_step=self.rf15_rollout_step,
                ),
            )
        if self.history_enabled and self.history_backend == HistoryBackend.DISABLED:
            object.__setattr__(self, "history_backend", HistoryBackend.SUPABASE)
        if self.history_backend != HistoryBackend.DISABLED and not self.history_enabled:
            object.__setattr__(self, "history_enabled", True)
        if self.state_db_path is not None:
            object.__setattr__(self, "sqlite_path", Path(self.state_db_path))
        if self.chunks_path is not None:
            object.__setattr__(self, "chunks_path", Path(self.chunks_path))
        else:
            object.__setattr__(self, "chunks_path", self.corpus_dir / "corpus_v1_chunks.jsonl")
        if self.backup_health_path is None:
            object.__setattr__(self, "backup_health_path", self.app_root / "state" / "backup-health.json")

    @property
    def public_hostnames(self) -> tuple[str, ...]:
        return self.public_hosts or (self.public_host,)

    @property
    def api_hostnames(self) -> tuple[str, ...]:
        return self.api_hosts or (self.api_host,)

    @property
    def ops_hostnames(self) -> tuple[str, ...]:
        return self.ops_hosts or (self.ops_host,)

    @property
    def allowed_hosts(self) -> tuple[str, ...]:
        return tuple(dict.fromkeys((*self.public_hostnames, *self.api_hostnames, *self.ops_hostnames)))

    @property
    def allowed_cors_origins(self) -> tuple[str, ...]:
        return (self.allowed_origin,)

    @property
    def effective_sqlite_path(self) -> Path:
        return self.state_db_path or self.sqlite_path

    @property
    def retriever_variant(self) -> str:
        return self.default_retriever

    @property
    def rf15_active(self) -> bool:
        return self.rf15_mode != RF15Mode.OFF and not self.rf15_kill_switch

    def build_rf15_rollout_config(self) -> "RF15RolloutConfig":
        """Build the runtime contract from the already sealed startup config."""

        from traffic_rag.runtime.rf15_rollout import RF15RolloutConfig

        rollout = RF15RolloutConfig(
            mode=self.rf15_mode.value,
            canary_percent=self.rf15_canary_percent,
            kill_switch=self.rf15_kill_switch,
            config_version=self.rf15_config_version,
            rollout_step=self.rf15_rollout_step,
            config_fingerprint=self.rf15_config_fingerprint,
        )
        if not rollout.is_valid:
            raise ConfigError(
                "RF15 rollout config is invalid: "
                + ", ".join(rollout.validation_errors)
            )
        return rollout

    @property
    def is_production(self) -> bool:
        return not self.dry_run_auth

    @property
    def is_demo(self) -> bool:
        return self.app_mode == AppMode.DEMO_IP

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> "ProductionConfig":
        return load_production_config(env)

    def validate(self) -> "ProductionConfig":
        for name, hosts in (
            ("public_host", self.public_hostnames),
            ("api_host", self.api_hostnames),
            ("ops_host", self.ops_hostnames),
        ):
            for host in hosts:
                _validate_hostname(name, host)
        if self.allowed_origin != f"https://{self.public_host}":
            raise ConfigError("allowed_origin must exactly match the public hostname over HTTPS")
        if not self.public_hosts and not self.api_hosts and not self.ops_hosts and len(set(self.allowed_hosts)) != 3:
            raise ConfigError("public/api/ops hosts must be distinct")
        if self.session_cookie_name != "__Host-traffic_rag_session":
            raise ConfigError("session cookie must use the locked __Host- prefix")
        if self.queue_capacity < 1 or self.queue_capacity > 100:
            raise ConfigError("queue_capacity must be between 1 and 100")
        if self.gemini_concurrency < 1 or self.gemini_concurrency > self.queue_capacity:
            raise ConfigError("gemini_concurrency must fit within queue_capacity")
        if self.default_retriever not in {"bm25_safe_router", "langgraph_scenario_candidate"}:
            raise ConfigError("production default retriever must remain bm25_safe_router or approved langgraph_scenario_candidate")
        if self.router_variant != "rule_router":
            raise ConfigError("production router_variant must be rule_router")
        if self.rollback_retriever != "bm25_safe_router" or self.rollback_retriever_variant != "bm25_safe_router":
            raise ConfigError("rollback retriever must remain bm25_safe_router")
        if not isinstance(self.rf15_kill_switch, bool):
            raise ConfigError("RF15 kill switch must be a boolean")
        if (
            isinstance(self.rf15_canary_percent, bool)
            or not isinstance(self.rf15_canary_percent, (int, float))
            or not math.isfinite(float(self.rf15_canary_percent))
            or not 0.0 <= float(self.rf15_canary_percent) <= 100.0
        ):
            raise ConfigError("RF15 canary percent must be between 0 and 100")
        if self.rf15_mode in {RF15Mode.OFF, RF15Mode.SHADOW} and float(self.rf15_canary_percent) != 0.0:
            raise ConfigError("RF15 off/shadow mode requires canary percent 0")
        if self.rf15_mode == RF15Mode.SERVE and float(self.rf15_canary_percent) != 100.0:
            raise ConfigError("RF15 serve mode requires canary percent 100")
        if (
            not isinstance(self.rf15_config_version, str)
            or not RF15_CONFIG_LABEL_RE.fullmatch(self.rf15_config_version)
        ):
            raise ConfigError("RF15 config version is invalid")
        if (
            not isinstance(self.rf15_rollout_step, str)
            or not RF15_CONFIG_LABEL_RE.fullmatch(self.rf15_rollout_step)
        ):
            raise ConfigError("RF15 rollout step is invalid")
        if self.rf15_assignment_secret_env != RF15_ASSIGNMENT_SECRET_ENV:
            raise ConfigError(
                f"RF15 assignment secret env must remain {RF15_ASSIGNMENT_SECRET_ENV}"
            )
        expected_rf15_fingerprint = seal_rf15_config_fingerprint(
            mode=self.rf15_mode,
            canary_percent=self.rf15_canary_percent,
            kill_switch=self.rf15_kill_switch,
            config_version=self.rf15_config_version,
            rollout_step=self.rf15_rollout_step,
        )
        supplied_rf15_fingerprint = (
            self.rf15_config_fingerprint.casefold()
            if isinstance(self.rf15_config_fingerprint, str)
            else ""
        )
        if not RF15_FINGERPRINT_RE.fullmatch(supplied_rf15_fingerprint):
            raise ConfigError("RF15 config fingerprint must be a lowercase SHA-256 value")
        if not hmac.compare_digest(
            supplied_rf15_fingerprint,
            expected_rf15_fingerprint,
        ):
            raise ConfigError("RF15 config fingerprint does not match the rollout config")
        for name, value, minimum, maximum in (
            ("rf15_shadow_daily_request_budget", self.rf15_shadow_daily_request_budget, 0, 400),
            ("rf15_provider_daily_request_budget", self.rf15_provider_daily_request_budget, 0, 400),
            ("rf15_candidate_max_leaves", self.rf15_candidate_max_leaves, 1, 4),
        ):
            if isinstance(value, bool) or not isinstance(value, int) or not minimum <= value <= maximum:
                raise ConfigError(f"{name} must be between {minimum} and {maximum}")
        if (
            self.rf15_mode == RF15Mode.SHADOW
            and self.rf15_shadow_daily_request_budget > self.provider_daily_request_budget
        ):
            raise ConfigError("RF15 shadow budget cannot exceed the provider request budget")
        if (
            self.rf15_mode in {RF15Mode.CANARY, RF15Mode.SERVE}
            and self.rf15_provider_daily_request_budget > self.provider_daily_request_budget
        ):
            raise ConfigError("RF15 provider budget cannot exceed the provider request budget")
        if self.live_canary_candidate_retriever != "bm25_validity_location_locked_candidate":
            raise ConfigError("live canary candidate must remain bm25_validity_location_locked_candidate")
        if self.live_canary_control_retriever != "bm25_safe_router" or self.live_canary_rollback_retriever != "bm25_safe_router":
            raise ConfigError("live canary control and rollback retrievers must remain bm25_safe_router")
        if not 0.0 < float(self.live_canary_percent) <= 5.0:
            raise ConfigError("live canary percent must be > 0 and <= 5")
        if self.live_canary_enabled and not self.live_canary_capture_enabled:
            raise ConfigError("live canary requires live canary capture")
        if self.live_canary_capture_enabled and not self.live_canary_enabled:
            raise ConfigError("live canary capture requires live_canary_enabled")
        if self.live_canary_enabled and not str(self.live_canary_observation_window_id or "").strip():
            raise ConfigError("live canary observation window id is required when canary is enabled")
        if self.live_canary_capture_enabled and (
            self.live_canary_observation_log_path is None or self.live_canary_router_access_log_path is None
        ):
            raise ConfigError("live canary capture requires observation and router access log paths")
        if self.expose_docs or self.docs_enabled:
            raise ConfigError("public API docs must stay disabled in production")
        if self.bind_host != "127.0.0.1":
            raise ConfigError("origin must bind only to loopback")
        expected_port = 8010 if self.is_demo else 8000
        expected_supervisor = "supervisor_demo_entrypoint" if self.is_demo else "supervisor_daytona_entrypoint"
        if self.bind_port != expected_port:
            raise ConfigError(f"{self.app_mode.value} origin must bind to 127.0.0.1:{expected_port}")
        if self.uvicorn_workers != 1:
            raise ConfigError("uvicorn_workers must be 1 for singleton queue/quota state")
        if self.cloudflared_protocol != "http2":
            raise ConfigError("cloudflared_protocol must be http2")
        if self.deployment_runtime != "direct_python":
            raise ConfigError("deployment_runtime must be direct_python")
        if self.process_supervisor != expected_supervisor:
            raise ConfigError(f"process_supervisor must be {expected_supervisor}")
        if self.global_daily_limit > 4000 or self.per_project_daily_limit > 400:
            raise ConfigError("Gemini daily limits exceed approved launch guardrails")
        if not self.is_demo and self.per_project_rpm > 12:
            raise ConfigError("per-project RPM exceeds approved launch guardrail")
        if self.is_production:
            parsed = urlparse(self.access_jwks_url)
            if parsed.scheme != "https" or not parsed.netloc or parsed.query or parsed.fragment:
                raise ConfigError("Cloudflare Access JWKS URL must be an absolute HTTPS URL")
        if self.is_demo:
            if not self.is_production:
                raise ConfigError("demo_ip must run with TRAFFIC_RAG_ENV=production")
            if self.history_backend != HistoryBackend.SQLITE_DEMO:
                raise ConfigError("demo_ip requires sqlite_demo history backend")
            if self.demo_identity_mode != DemoIdentityMode.IP_PLUS_COOKIE:
                raise ConfigError("public demo requires ip_plus_cookie identity")
            if self.demo_history_path.resolve() == self.effective_sqlite_path.resolve():
                raise ConfigError("demo history database must be separate from operational SQLite")
            if self.demo_device_cookie_name != "__Host-traffic_rag_demo_device":
                raise ConfigError("demo device cookie must use the locked __Host- prefix")
            if self.demo_ipv6_prefix_length != 64:
                raise ConfigError("demo IPv6 identity prefix must be /64")
            if not (
                self.demo_owner_rpm
                < self.demo_network_rpm
                < self.per_project_rpm
                < self.global_rpm
            ):
                raise ConfigError("demo RPM hierarchy must be owner < network < project < global")
            if self.memory_compaction_enabled or self.memory_context_enabled or self.memory_rebuild_enabled:
                raise ConfigError("demo_ip must disable durable Supabase memory features")
        elif self.history_backend == HistoryBackend.SQLITE_DEMO:
            raise ConfigError("sqlite_demo history backend is only valid in demo_ip mode")
        if self.history_backend == HistoryBackend.SUPABASE:
            for name, value in (
                ("supabase_url", self.supabase_url),
                ("supabase_jwks_url", self.supabase_jwks_url),
                ("supabase_jwt_issuer", self.supabase_jwt_issuer),
                ("supabase_jwt_audience", self.supabase_jwt_audience),
            ):
                parsed = urlparse(value)
                if not value or (name != "supabase_jwt_audience" and (parsed.scheme != "https" or not parsed.netloc)):
                    raise ConfigError(f"{name} must be configured for history")
            if not self.supabase_jwks_url.startswith(self.supabase_url.rstrip("/") + "/"):
                raise ConfigError("Supabase JWKS URL must belong to the configured project")
        if self.backup_enabled:
            if self.backup_r2_bucket != "traffic-rag-private":
                raise ConfigError("backup_r2_bucket must remain the private traffic-rag bucket")
            if not self.backup_r2_prefix or self.backup_r2_prefix.startswith("/") or ".." in self.backup_r2_prefix:
                raise ConfigError("backup_r2_prefix must be a safe relative object prefix")
            if self.backup_health_path is None:
                raise ConfigError("backup_health_path is required when backup is enabled")
        return self


def load_production_config(env: Mapping[str, str] | None = None) -> ProductionConfig:
    values = _env(env)
    app_mode = _enum_value(
        "TRAFFIC_RAG_APP_MODE",
        values.get("TRAFFIC_RAG_APP_MODE"),
        AppMode,
        default=AppMode.PRODUCTION,
    )
    identity_mode = _enum_value(
        "TRAFFIC_RAG_DEMO_IDENTITY_MODE",
        values.get("TRAFFIC_RAG_DEMO_IDENTITY_MODE"),
        DemoIdentityMode,
        default=DemoIdentityMode.IP_PLUS_COOKIE,
    )
    legacy_history_present = bool(str(values.get("TRAFFIC_RAG_HISTORY_ENABLED", "")).strip())
    legacy_history_enabled = _bool(
        "TRAFFIC_RAG_HISTORY_ENABLED",
        values.get("TRAFFIC_RAG_HISTORY_ENABLED"),
        default=False,
    )
    raw_history_backend = str(values.get("TRAFFIC_RAG_HISTORY_BACKEND", "")).strip()
    history_backend = _enum_value(
        "TRAFFIC_RAG_HISTORY_BACKEND",
        raw_history_backend,
        HistoryBackend,
        default=HistoryBackend.SUPABASE if legacy_history_enabled else HistoryBackend.DISABLED,
    )
    if legacy_history_present and legacy_history_enabled != (history_backend != HistoryBackend.DISABLED):
        raise ConfigError("TRAFFIC_RAG_HISTORY_ENABLED conflicts with TRAFFIC_RAG_HISTORY_BACKEND")
    rf15_mode = _enum_value(
        "TRAFFIC_RAG_RF15_MODE",
        values.get("TRAFFIC_RAG_RF15_MODE"),
        RF15Mode,
        default=RF15Mode.OFF,
    )
    rf15_canary_percent = _float_between(
        "TRAFFIC_RAG_RF15_CANARY_PERCENT",
        values.get("TRAFFIC_RAG_RF15_CANARY_PERCENT"),
        default=0.0,
        minimum=0.0,
        maximum=100.0,
    )
    rf15_kill_switch = _bool(
        "TRAFFIC_RAG_RF15_KILL_SWITCH",
        values.get("TRAFFIC_RAG_RF15_KILL_SWITCH"),
        default=True,
    )
    raw_rf15_config_version = str(values.get("TRAFFIC_RAG_RF15_CONFIG_VERSION", "")).strip()
    raw_rf15_rollout_step = str(values.get("TRAFFIC_RAG_RF15_ROLLOUT_STEP", "")).strip()
    rf15_config_version = raw_rf15_config_version or RF15_DEFAULT_CONFIG_VERSION
    rf15_rollout_step = raw_rf15_rollout_step or RF15_DEFAULT_ROLLOUT_STEP
    rf15_config_fingerprint = str(
        values.get("TRAFFIC_RAG_RF15_CONFIG_FINGERPRINT", "")
    ).strip().casefold()
    if rf15_mode != RF15Mode.OFF:
        for name, raw_value in (
            ("TRAFFIC_RAG_RF15_CONFIG_VERSION", raw_rf15_config_version),
            ("TRAFFIC_RAG_RF15_ROLLOUT_STEP", raw_rf15_rollout_step),
            ("TRAFFIC_RAG_RF15_CONFIG_FINGERPRINT", rf15_config_fingerprint),
        ):
            if not raw_value:
                raise ConfigError(f"{name} is required for active RF15 mode")
    elif not rf15_config_fingerprint:
        rf15_config_fingerprint = seal_rf15_config_fingerprint(
            mode=rf15_mode,
            canary_percent=rf15_canary_percent,
            kill_switch=rf15_kill_switch,
            config_version=rf15_config_version,
            rollout_step=rf15_rollout_step,
        )
    production_env = values.get("TRAFFIC_RAG_ENV", "").casefold() == "production"
    if app_mode == AppMode.DEMO_IP and not production_env:
        raise ConfigError("demo_ip requires TRAFFIC_RAG_ENV=production")
    if rf15_mode != RF15Mode.OFF and not production_env:
        raise ConfigError("active RF15 mode requires TRAFFIC_RAG_ENV=production")
    if production_env:
        required_values = [
            "TRAFFIC_RAG_SESSION_SECRET",
            "TRAFFIC_RAG_TURNSTILE_SECRET",
            "TRAFFIC_RAG_CF_ACCESS_ISSUER",
            "TRAFFIC_RAG_CF_ACCESS_AUDIENCE",
            "TRAFFIC_RAG_CF_ACCESS_OWNER_EMAIL",
            "TRAFFIC_RAG_CF_ACCESS_JWKS_URL",
        ]
        if app_mode == AppMode.DEMO_IP:
            required_values.extend(
                (
                    "TRAFFIC_RAG_DEMO_IDENTITY_SECRET",
                    "TRAFFIC_RAG_CHAT_ENCRYPTION_KEY",
                )
            )
        if rf15_mode != RF15Mode.OFF:
            required_values.append(RF15_ASSIGNMENT_SECRET_ENV)
        for required in required_values:
            if not values.get(required):
                raise ConfigError(f"{required} is required in production")
        if app_mode == AppMode.DEMO_IP and len(values["TRAFFIC_RAG_DEMO_IDENTITY_SECRET"].encode("utf-8")) < 32:
            raise ConfigError("TRAFFIC_RAG_DEMO_IDENTITY_SECRET must be at least 32 bytes")
        if rf15_mode != RF15Mode.OFF:
            assignment_secret = values[RF15_ASSIGNMENT_SECRET_ENV].strip()
            folded_assignment_secret = assignment_secret.casefold()
            if (
                len(assignment_secret.encode("utf-8")) < 32
                or any(
                    marker.casefold() in folded_assignment_secret
                    for marker in SECRET_PLACEHOLDER_MARKERS
                )
            ):
                raise ConfigError(
                    f"{RF15_ASSIGNMENT_SECRET_ENV} must contain at least 32 non-placeholder bytes"
                )
        issuer = urlparse(values["TRAFFIC_RAG_CF_ACCESS_ISSUER"])
        jwks = urlparse(values["TRAFFIC_RAG_CF_ACCESS_JWKS_URL"])
        try:
            invalid_access_urls = (
                issuer.scheme != "https"
                or jwks.scheme != "https"
                or issuer.hostname != jwks.hostname
                or issuer.port not in (None, 443)
                or jwks.port not in (None, 443)
                or issuer.username is not None
                or jwks.username is not None
                or jwks.path != "/cdn-cgi/access/certs"
                or jwks.query
                or jwks.fragment
            )
        except ValueError:
            invalid_access_urls = True
        if invalid_access_urls:
            raise ConfigError("Cloudflare Access JWKS URL must match the HTTPS issuer origin and certs path")
    else:
        _validate_no_secret_in_public_config(values)

    root = _path(values.get("TRAFFIC_RAG_ROOT"), DEFAULT_ROOT)
    config = ProductionConfig(
        app_mode=app_mode,
        history_backend=history_backend,
        demo_identity_mode=identity_mode,
        public_host=values.get("TRAFFIC_RAG_PUBLIC_HOST", PUBLIC_HOST),
        api_host=values.get("TRAFFIC_RAG_API_HOST", API_HOST),
        ops_host=values.get("TRAFFIC_RAG_OPS_HOST", OPS_HOST),
        public_hosts=_csv(values.get("TRAFFIC_RAG_PUBLIC_HOSTS"), ()),
        api_hosts=_csv(values.get("TRAFFIC_RAG_API_HOSTS"), ()),
        ops_hosts=_csv(values.get("TRAFFIC_RAG_OPS_HOSTS"), ()),
        allowed_origin=values.get("TRAFFIC_RAG_ALLOWED_ORIGIN", DEFAULT_ALLOWED_ORIGIN),
        app_root=root,
        corpus_dir=_path(values.get("TRAFFIC_RAG_CORPUS_DIR"), root / "corpus" / "current"),
        sqlite_path=_path(values.get("TRAFFIC_RAG_SQLITE_PATH"), root / "state" / "runtime.sqlite3"),
        demo_history_path=_path(
            values.get("TRAFFIC_RAG_DEMO_HISTORY_PATH"),
            root / "state" / "demo-history.sqlite3",
        ),
        state_db_path=_path(values.get("TRAFFIC_RAG_STATE_DB_PATH"), root / "state" / "runtime.sqlite3")
        if values.get("TRAFFIC_RAG_STATE_DB_PATH")
        else None,
        chunks_path=_path(values.get("TRAFFIC_RAG_CHUNKS_PATH"), Path(""))
        if values.get("TRAFFIC_RAG_CHUNKS_PATH")
        else None,
        frontend_dist=_path(values.get("TRAFFIC_RAG_FRONTEND_DIST"), Path("frontend/dist")),
        queue_capacity=_int_between("TRAFFIC_RAG_QUEUE_CAPACITY", values.get("TRAFFIC_RAG_QUEUE_CAPACITY"), default=40, minimum=1, maximum=100),
        max_queue_wait_seconds=_int_between(
            "TRAFFIC_RAG_MAX_QUEUE_WAIT_SECONDS",
            values.get("TRAFFIC_RAG_MAX_QUEUE_WAIT_SECONDS"),
            default=20,
            minimum=1,
            maximum=120,
        ),
        gemini_concurrency=_int_between("TRAFFIC_RAG_GEMINI_CONCURRENCY", values.get("TRAFFIC_RAG_GEMINI_CONCURRENCY"), default=8, minimum=1, maximum=32),
        supported_corpus_schema_versions=_csv(values.get("TRAFFIC_RAG_SUPPORTED_CORPUS_SCHEMA_VERSIONS"), SUPPORTED_CORPUS_SCHEMA_VERSIONS),
        bind_host=values.get("TRAFFIC_RAG_BIND_HOST", "127.0.0.1"),
        bind_port=_int_between(
            "TRAFFIC_RAG_BIND_PORT",
            values.get("TRAFFIC_RAG_BIND_PORT"),
            default=8010 if app_mode == AppMode.DEMO_IP else 8000,
            minimum=1,
            maximum=65535,
        ),
        uvicorn_workers=_int_between("TRAFFIC_RAG_UVICORN_WORKERS", values.get("TRAFFIC_RAG_UVICORN_WORKERS"), default=1, minimum=1, maximum=8),
        cloudflared_protocol=values.get("TRAFFIC_RAG_CLOUDFLARED_PROTOCOL", "http2"),
        deployment_runtime=values.get("TRAFFIC_RAG_DEPLOYMENT_RUNTIME", "direct_python"),
        process_supervisor=values.get(
            "TRAFFIC_RAG_PROCESS_SUPERVISOR",
            "supervisor_demo_entrypoint"
            if app_mode == AppMode.DEMO_IP
            else "supervisor_daytona_entrypoint",
        ),
        default_retriever=values.get("TRAFFIC_RAG_DEFAULT_RETRIEVER", "bm25_safe_router"),
        rollback_retriever=values.get("TRAFFIC_RAG_ROLLBACK_RETRIEVER", "bm25_safe_router"),
        rollback_retriever_variant=values.get("TRAFFIC_RAG_ROLLBACK_RETRIEVER", "bm25_safe_router"),
        rf15_mode=rf15_mode,
        rf15_canary_percent=rf15_canary_percent,
        rf15_kill_switch=rf15_kill_switch,
        rf15_config_version=rf15_config_version,
        rf15_rollout_step=rf15_rollout_step,
        rf15_config_fingerprint=rf15_config_fingerprint,
        rf15_shadow_daily_request_budget=_int_between(
            "TRAFFIC_RAG_RF15_SHADOW_DAILY_REQUEST_BUDGET",
            values.get("TRAFFIC_RAG_RF15_SHADOW_DAILY_REQUEST_BUDGET"),
            default=50,
            minimum=0,
            maximum=400,
        ),
        rf15_provider_daily_request_budget=_int_between(
            "TRAFFIC_RAG_RF15_PROVIDER_DAILY_REQUEST_BUDGET",
            values.get("TRAFFIC_RAG_RF15_PROVIDER_DAILY_REQUEST_BUDGET"),
            default=400,
            minimum=0,
            maximum=400,
        ),
        rf15_candidate_max_leaves=_int_between(
            "TRAFFIC_RAG_RF15_CANDIDATE_MAX_LEAVES",
            values.get("TRAFFIC_RAG_RF15_CANDIDATE_MAX_LEAVES"),
            default=4,
            minimum=1,
            maximum=4,
        ),
        live_canary_enabled=_bool(
            "TRAFFIC_RAG_LIVE_CANARY_ENABLED",
            values.get("TRAFFIC_RAG_LIVE_CANARY_ENABLED"),
            default=False,
        ),
        live_canary_capture_enabled=_bool(
            "TRAFFIC_RAG_LIVE_CANARY_CAPTURE_ENABLED",
            values.get("TRAFFIC_RAG_LIVE_CANARY_CAPTURE_ENABLED"),
            default=False,
        ),
        live_canary_percent=_float_between(
            "TRAFFIC_RAG_LIVE_CANARY_PERCENT",
            values.get("TRAFFIC_RAG_LIVE_CANARY_PERCENT"),
            default=5.0,
            minimum=0.000001,
            maximum=5.0,
        ),
        live_canary_candidate_retriever=values.get(
            "TRAFFIC_RAG_LIVE_CANARY_CANDIDATE_RETRIEVER",
            "bm25_validity_location_locked_candidate",
        ),
        live_canary_control_retriever=values.get("TRAFFIC_RAG_LIVE_CANARY_CONTROL_RETRIEVER", "bm25_safe_router"),
        live_canary_rollback_retriever=values.get("TRAFFIC_RAG_LIVE_CANARY_ROLLBACK_RETRIEVER", "bm25_safe_router"),
        live_canary_environment=values.get("TRAFFIC_RAG_LIVE_CANARY_ENVIRONMENT", "local"),
        live_canary_observation_window_id=values.get("TRAFFIC_RAG_LIVE_CANARY_OBSERVATION_WINDOW_ID", ""),
        live_canary_observation_log_path=_path(values.get("TRAFFIC_RAG_LIVE_CANARY_OBSERVATION_LOG"), Path(""))
        if values.get("TRAFFIC_RAG_LIVE_CANARY_OBSERVATION_LOG")
        else None,
        live_canary_router_access_log_path=_path(values.get("TRAFFIC_RAG_LIVE_CANARY_ROUTER_ACCESS_LOG"), Path(""))
        if values.get("TRAFFIC_RAG_LIVE_CANARY_ROUTER_ACCESS_LOG")
        else None,
        live_canary_rollback_log_path=_path(values.get("TRAFFIC_RAG_LIVE_CANARY_ROLLBACK_LOG"), Path(""))
        if values.get("TRAFFIC_RAG_LIVE_CANARY_ROLLBACK_LOG")
        else None,
        live_canary_kill_switch=_bool(
            "TRAFFIC_RAG_LIVE_CANARY_KILL_SWITCH",
            values.get("TRAFFIC_RAG_LIVE_CANARY_KILL_SWITCH"),
            default=False,
        ),
        live_canary_candidate_disabled=_bool(
            "TRAFFIC_RAG_LIVE_CANARY_CANDIDATE_DISABLED",
            values.get("TRAFFIC_RAG_LIVE_CANARY_CANDIDATE_DISABLED"),
            default=False,
        ),
        docs_enabled=_bool("TRAFFIC_RAG_DOCS_ENABLED", values.get("TRAFFIC_RAG_DOCS_ENABLED"), default=False),
        dry_run_auth=not production_env,
        global_rpm=_int_between(
            "TRAFFIC_RAG_GLOBAL_RPM",
            values.get("TRAFFIC_RAG_GLOBAL_RPM"),
            default=60,
            minimum=1,
            maximum=10_000,
        ),
        session_rpm=_int_between(
            "TRAFFIC_RAG_SESSION_RPM",
            values.get("TRAFFIC_RAG_SESSION_RPM"),
            default=6,
            minimum=1,
            maximum=1_000,
        ),
        session_daily_limit=_int_between(
            "TRAFFIC_RAG_SESSION_DAILY_LIMIT",
            values.get("TRAFFIC_RAG_SESSION_DAILY_LIMIT"),
            default=30,
            minimum=1,
            maximum=100_000,
        ),
        demo_owner_rpm=_int_between(
            "TRAFFIC_RAG_DEMO_OWNER_RPM",
            values.get("TRAFFIC_RAG_DEMO_OWNER_RPM"),
            default=12,
            minimum=1,
            maximum=1_000,
        ),
        demo_network_rpm=_int_between(
            "TRAFFIC_RAG_DEMO_NETWORK_RPM",
            values.get("TRAFFIC_RAG_DEMO_NETWORK_RPM"),
            default=30,
            minimum=1,
            maximum=5_000,
        ),
        demo_session_attempts_per_5m=_int_between(
            "TRAFFIC_RAG_DEMO_SESSION_ATTEMPTS_PER_5M",
            values.get("TRAFFIC_RAG_DEMO_SESSION_ATTEMPTS_PER_5M"),
            default=30,
            minimum=1,
            maximum=5_000,
        ),
        demo_history_read_rpm=_int_between(
            "TRAFFIC_RAG_DEMO_HISTORY_READ_RPM",
            values.get("TRAFFIC_RAG_DEMO_HISTORY_READ_RPM"),
            default=120,
            minimum=1,
            maximum=10_000,
        ),
        demo_history_mutation_rpm=_int_between(
            "TRAFFIC_RAG_DEMO_HISTORY_MUTATION_RPM",
            values.get("TRAFFIC_RAG_DEMO_HISTORY_MUTATION_RPM"),
            default=30,
            minimum=1,
            maximum=5_000,
        ),
        demo_network_history_read_rpm=_int_between(
            "TRAFFIC_RAG_DEMO_NETWORK_HISTORY_READ_RPM",
            values.get("TRAFFIC_RAG_DEMO_NETWORK_HISTORY_READ_RPM"),
            default=240,
            minimum=1,
            maximum=20_000,
        ),
        demo_network_history_mutation_rpm=_int_between(
            "TRAFFIC_RAG_DEMO_NETWORK_HISTORY_MUTATION_RPM",
            values.get("TRAFFIC_RAG_DEMO_NETWORK_HISTORY_MUTATION_RPM"),
            default=60,
            minimum=1,
            maximum=10_000,
        ),
        demo_network_sse_concurrency=_int_between(
            "TRAFFIC_RAG_DEMO_NETWORK_SSE_CONCURRENCY",
            values.get("TRAFFIC_RAG_DEMO_NETWORK_SSE_CONCURRENCY"),
            default=8,
            minimum=1,
            maximum=1_000,
        ),
        global_sse_concurrency=_int_between(
            "TRAFFIC_RAG_GLOBAL_SSE_CONCURRENCY",
            values.get("TRAFFIC_RAG_GLOBAL_SSE_CONCURRENCY"),
            default=40,
            minimum=1,
            maximum=10_000,
        ),
        turnstile_verify_timeout_seconds=_int_between(
            "TRAFFIC_RAG_TURNSTILE_VERIFY_TIMEOUT_SECONDS",
            values.get("TRAFFIC_RAG_TURNSTILE_VERIFY_TIMEOUT_SECONDS"),
            default=5,
            minimum=1,
            maximum=15,
        ),
        turnstile_connect_timeout_seconds=_int_between(
            "TRAFFIC_RAG_TURNSTILE_CONNECT_TIMEOUT_SECONDS",
            values.get("TRAFFIC_RAG_TURNSTILE_CONNECT_TIMEOUT_SECONDS"),
            default=2,
            minimum=1,
            maximum=10,
        ),
        turnstile_max_age_seconds=_int_between(
            "TRAFFIC_RAG_TURNSTILE_MAX_AGE_SECONDS",
            values.get("TRAFFIC_RAG_TURNSTILE_MAX_AGE_SECONDS"),
            default=300,
            minimum=60,
            maximum=300,
        ),
        access_jwks_url=values.get("TRAFFIC_RAG_CF_ACCESS_JWKS_URL", ""),
        access_jwks_ttl_seconds=_int_between(
            "TRAFFIC_RAG_CF_ACCESS_JWKS_TTL_SECONDS",
            values.get("TRAFFIC_RAG_CF_ACCESS_JWKS_TTL_SECONDS"),
            default=300,
            minimum=30,
            maximum=3600,
        ),
        auth_clock_skew_seconds=_int_between(
            "TRAFFIC_RAG_AUTH_CLOCK_SKEW_SECONDS",
            values.get("TRAFFIC_RAG_AUTH_CLOCK_SKEW_SECONDS"),
            default=30,
            minimum=0,
            maximum=60,
        ),
        auth_request_timeout_seconds=_int_between(
            "TRAFFIC_RAG_AUTH_REQUEST_TIMEOUT_SECONDS",
            values.get("TRAFFIC_RAG_AUTH_REQUEST_TIMEOUT_SECONDS"),
            default=5,
            minimum=1,
            maximum=15,
        ),
        global_daily_limit=_int_between("TRAFFIC_RAG_GLOBAL_DAILY_LIMIT", values.get("TRAFFIC_RAG_GLOBAL_DAILY_LIMIT"), default=4000, minimum=1, maximum=4000),
        per_project_rpm=_int_between(
            "TRAFFIC_RAG_PER_PROJECT_RPM",
            values.get("TRAFFIC_RAG_PER_PROJECT_RPM"),
            default=45 if app_mode == AppMode.DEMO_IP else 12,
            minimum=1,
            maximum=60,
        ),
        per_project_daily_limit=_int_between(
            "TRAFFIC_RAG_PER_PROJECT_DAILY_LIMIT",
            values.get("TRAFFIC_RAG_PER_PROJECT_DAILY_LIMIT"),
            default=400,
            minimum=1,
            maximum=400,
        ),
        request_timeout_seconds=_float_between(
            "TRAFFIC_RAG_REQUEST_TIMEOUT_SECONDS",
            values.get("TRAFFIC_RAG_REQUEST_TIMEOUT_SECONDS"),
            default=45.0,
            minimum=1.0,
            maximum=120.0,
        ),
        sse_max_seconds=_float_between(
            "TRAFFIC_RAG_SSE_MAX_SECONDS",
            values.get("TRAFFIC_RAG_SSE_MAX_SECONDS"),
            default=60.0,
            minimum=1.0,
            maximum=300.0,
        ),
        sse_poll_interval=_float_between(
            "TRAFFIC_RAG_SSE_POLL_INTERVAL_SECONDS",
            values.get("TRAFFIC_RAG_SSE_POLL_INTERVAL_SECONDS"),
            default=0.5,
            minimum=0.05,
            maximum=5.0,
        ),
        sse_event_max_bytes=_int_between(
            "TRAFFIC_RAG_SSE_EVENT_MAX_BYTES",
            values.get("TRAFFIC_RAG_SSE_EVENT_MAX_BYTES"),
            default=65_536,
            minimum=1024,
            maximum=262_144,
        ),
        sse_per_session=_int_between(
            "TRAFFIC_RAG_SSE_PER_SESSION",
            values.get("TRAFFIC_RAG_SSE_PER_SESSION"),
            default=2,
            minimum=1,
            maximum=10,
        ),
        provider_daily_request_budget=_int_between(
            "TRAFFIC_RAG_PROVIDER_DAILY_REQUEST_BUDGET",
            values.get("TRAFFIC_RAG_PROVIDER_DAILY_REQUEST_BUDGET"),
            default=400,
            minimum=1,
            maximum=4000,
        ),
        request_result_ttl_seconds=_int_between(
            "TRAFFIC_RAG_REQUEST_RESULT_TTL_SECONDS",
            values.get("TRAFFIC_RAG_REQUEST_RESULT_TTL_SECONDS"),
            default=3600,
            minimum=60,
            maximum=86_400,
        ),
        idempotency_ttl_seconds=_int_between(
            "TRAFFIC_RAG_IDEMPOTENCY_TTL_SECONDS",
            values.get("TRAFFIC_RAG_IDEMPOTENCY_TTL_SECONDS"),
            default=3600,
            minimum=60,
            maximum=86_400,
        ),
        session_retention_seconds=_int_between(
            "TRAFFIC_RAG_SESSION_RETENTION_SECONDS",
            values.get("TRAFFIC_RAG_SESSION_RETENTION_SECONDS"),
            default=86_400,
            minimum=60,
            maximum=30 * 86_400,
        ),
        quota_ttl_seconds=_int_between(
            "TRAFFIC_RAG_QUOTA_TTL_SECONDS",
            values.get("TRAFFIC_RAG_QUOTA_TTL_SECONDS"),
            default=172_800,
            minimum=3600,
            maximum=30 * 86_400,
        ),
        feedback_ttl_seconds=_int_between(
            "TRAFFIC_RAG_FEEDBACK_TTL_SECONDS",
            values.get("TRAFFIC_RAG_FEEDBACK_TTL_SECONDS"),
            default=90 * 24 * 60 * 60,
            minimum=86_400,
            maximum=180 * 86_400,
        ),
        audit_ttl_seconds=_int_between(
            "TRAFFIC_RAG_AUDIT_TTL_SECONDS",
            values.get("TRAFFIC_RAG_AUDIT_TTL_SECONDS"),
            default=30 * 24 * 60 * 60,
            minimum=86_400,
            maximum=180 * 86_400,
        ),
        cache_ttl_seconds=_int_between(
            "TRAFFIC_RAG_CACHE_TTL_SECONDS",
            values.get("TRAFFIC_RAG_CACHE_TTL_SECONDS"),
            default=24 * 60 * 60,
            minimum=60,
            maximum=30 * 86_400,
        ),
        cleanup_interval_seconds=_int_between(
            "TRAFFIC_RAG_CLEANUP_INTERVAL_SECONDS",
            values.get("TRAFFIC_RAG_CLEANUP_INTERVAL_SECONDS"),
            default=300,
            minimum=30,
            maximum=86_400,
        ),
        api_usage_alert_interval_seconds=_int_between(
            "TRAFFIC_RAG_API_USAGE_ALERT_INTERVAL_SECONDS",
            values.get("TRAFFIC_RAG_API_USAGE_ALERT_INTERVAL_SECONDS"),
            default=60,
            minimum=10,
            maximum=3600,
        ),
        history_enabled=history_backend != HistoryBackend.DISABLED,
        demo_history_ttl_seconds=_int_between(
            "TRAFFIC_RAG_DEMO_HISTORY_TTL_SECONDS",
            values.get("TRAFFIC_RAG_DEMO_HISTORY_TTL_SECONDS"),
            default=7 * 24 * 60 * 60,
            minimum=3600,
            maximum=30 * 24 * 60 * 60,
        ),
        demo_device_cookie_name=values.get(
            "TRAFFIC_RAG_DEMO_DEVICE_COOKIE_NAME",
            "__Host-traffic_rag_demo_device",
        ),
        demo_device_cookie_lifetime_seconds=_int_between(
            "TRAFFIC_RAG_DEMO_DEVICE_COOKIE_LIFETIME_SECONDS",
            values.get("TRAFFIC_RAG_DEMO_DEVICE_COOKIE_LIFETIME_SECONDS"),
            default=7 * 24 * 60 * 60,
            minimum=3600,
            maximum=30 * 24 * 60 * 60,
        ),
        demo_ipv6_prefix_length=_int_between(
            "TRAFFIC_RAG_DEMO_IPV6_PREFIX_LENGTH",
            values.get("TRAFFIC_RAG_DEMO_IPV6_PREFIX_LENGTH"),
            default=64,
            minimum=48,
            maximum=128,
        ),
        supabase_url=values.get("TRAFFIC_RAG_SUPABASE_URL", ""),
        supabase_jwks_url=values.get("TRAFFIC_RAG_SUPABASE_JWKS_URL", ""),
        supabase_jwt_issuer=values.get("TRAFFIC_RAG_SUPABASE_JWT_ISSUER", ""),
        supabase_jwt_audience=values.get("TRAFFIC_RAG_SUPABASE_JWT_AUDIENCE", "authenticated"),
        supabase_jwks_ttl_seconds=_int_between(
            "TRAFFIC_RAG_SUPABASE_JWKS_TTL_SECONDS",
            values.get("TRAFFIC_RAG_SUPABASE_JWKS_TTL_SECONDS"),
            default=300,
            minimum=30,
            maximum=3600,
        ),
        chat_encryption_key_version=_int_between(
            "TRAFFIC_RAG_CHAT_ENCRYPTION_KEY_VERSION",
            values.get("TRAFFIC_RAG_CHAT_ENCRYPTION_KEY_VERSION"),
            default=1,
            minimum=1,
            maximum=1_000_000,
        ),
        chat_content_ttl_seconds=_int_between(
            "TRAFFIC_RAG_CHAT_CONTENT_TTL_SECONDS",
            values.get("TRAFFIC_RAG_CHAT_CONTENT_TTL_SECONDS"),
            default=90 * 24 * 60 * 60,
            minimum=86_400,
            maximum=365 * 86_400,
        ),
        new_conversations_per_minute=_int_between(
            "TRAFFIC_RAG_NEW_CONVERSATIONS_PER_MINUTE",
            values.get("TRAFFIC_RAG_NEW_CONVERSATIONS_PER_MINUTE"),
            default=10,
            minimum=1,
            maximum=60,
        ),
        max_active_conversations_per_user=_int_between(
            "TRAFFIC_RAG_MAX_ACTIVE_CONVERSATIONS_PER_USER",
            values.get("TRAFFIC_RAG_MAX_ACTIVE_CONVERSATIONS_PER_USER"),
            default=100,
            minimum=1,
            maximum=1000,
        ),
        memory_compaction_enabled=_bool(
            "TRAFFIC_RAG_MEMORY_COMPACTION_ENABLED",
            values.get("TRAFFIC_RAG_MEMORY_COMPACTION_ENABLED"),
            default=app_mode != AppMode.DEMO_IP,
        ),
        memory_context_enabled=_bool(
            "TRAFFIC_RAG_MEMORY_CONTEXT_ENABLED",
            values.get("TRAFFIC_RAG_MEMORY_CONTEXT_ENABLED"),
            default=app_mode != AppMode.DEMO_IP,
        ),
        memory_rebuild_enabled=_bool(
            "TRAFFIC_RAG_MEMORY_REBUILD_ENABLED",
            values.get("TRAFFIC_RAG_MEMORY_REBUILD_ENABLED"),
            default=app_mode != AppMode.DEMO_IP,
        ),
        memory_context_token_budget=_int_between(
            "TRAFFIC_RAG_MEMORY_CONTEXT_TOKEN_BUDGET",
            values.get("TRAFFIC_RAG_MEMORY_CONTEXT_TOKEN_BUDGET"),
            default=800,
            minimum=100,
            maximum=4000,
        ),
        memory_compaction_message_threshold=_int_between(
            "TRAFFIC_RAG_MEMORY_COMPACTION_MESSAGE_THRESHOLD",
            values.get("TRAFFIC_RAG_MEMORY_COMPACTION_MESSAGE_THRESHOLD"),
            default=4,
            minimum=1,
            maximum=50,
        ),
        memory_compaction_token_threshold=_int_between(
            "TRAFFIC_RAG_MEMORY_COMPACTION_TOKEN_THRESHOLD",
            values.get("TRAFFIC_RAG_MEMORY_COMPACTION_TOKEN_THRESHOLD"),
            default=600,
            minimum=100,
            maximum=8000,
        ),
        memory_conflict_max_attempts=_int_between(
            "TRAFFIC_RAG_MEMORY_CONFLICT_MAX_ATTEMPTS",
            values.get("TRAFFIC_RAG_MEMORY_CONFLICT_MAX_ATTEMPTS"),
            default=3,
            minimum=1,
            maximum=5,
        ),
        memory_rebuild_max_attempts=_int_between(
            "TRAFFIC_RAG_MEMORY_REBUILD_MAX_ATTEMPTS",
            values.get("TRAFFIC_RAG_MEMORY_REBUILD_MAX_ATTEMPTS"),
            default=3,
            minimum=1,
            maximum=10,
        ),
        memory_rebuild_lease_seconds=_int_between(
            "TRAFFIC_RAG_MEMORY_REBUILD_LEASE_SECONDS",
            values.get("TRAFFIC_RAG_MEMORY_REBUILD_LEASE_SECONDS"),
            default=60,
            minimum=15,
            maximum=900,
        ),
        memory_rebuild_job_limit_per_user=_int_between(
            "TRAFFIC_RAG_MEMORY_REBUILD_JOB_LIMIT_PER_USER",
            values.get("TRAFFIC_RAG_MEMORY_REBUILD_JOB_LIMIT_PER_USER"),
            default=20,
            minimum=1,
            maximum=100,
        ),
        memory_checkpoint_keep_count=_int_between(
            "TRAFFIC_RAG_MEMORY_CHECKPOINT_KEEP_COUNT",
            values.get("TRAFFIC_RAG_MEMORY_CHECKPOINT_KEEP_COUNT"),
            default=5,
            minimum=1,
            maximum=50,
        ),
        memory_checkpoint_max_age_days=_int_between(
            "TRAFFIC_RAG_MEMORY_CHECKPOINT_MAX_AGE_DAYS",
            values.get("TRAFFIC_RAG_MEMORY_CHECKPOINT_MAX_AGE_DAYS"),
            default=30,
            minimum=1,
            maximum=365,
        ),
        clarification_enabled=_bool(
            "TRAFFIC_RAG_CLARIFICATION_ENABLED",
            values.get("TRAFFIC_RAG_CLARIFICATION_ENABLED"),
            default=app_mode != AppMode.DEMO_IP,
        ),
        clarification_catalog_path=Path(
            values.get("TRAFFIC_RAG_CLARIFICATION_CATALOG_PATH", "config/clarification_intents.yaml")
        ),
        clarification_max_rounds=_int_between(
            "TRAFFIC_RAG_CLARIFICATION_MAX_ROUNDS",
            values.get("TRAFFIC_RAG_CLARIFICATION_MAX_ROUNDS"),
            default=3,
            minimum=1,
            maximum=5,
        ),
        clarification_ttl_seconds=_int_between(
            "TRAFFIC_RAG_CLARIFICATION_TTL_SECONDS",
            values.get("TRAFFIC_RAG_CLARIFICATION_TTL_SECONDS"),
            default=1800,
            minimum=60,
            maximum=86400,
        ),
        clarification_messages_per_minute=_int_between(
            "TRAFFIC_RAG_CLARIFICATION_MESSAGES_PER_MINUTE",
            values.get("TRAFFIC_RAG_CLARIFICATION_MESSAGES_PER_MINUTE"),
            default=20,
            minimum=1,
            maximum=120,
        ),
        clarification_classifier_enabled=_bool(
            "TRAFFIC_RAG_CLARIFICATION_CLASSIFIER_ENABLED",
            values.get("TRAFFIC_RAG_CLARIFICATION_CLASSIFIER_ENABLED"),
            default=False,
        ),
        backup_enabled=_bool(
            "TRAFFIC_RAG_BACKUP_ENABLED",
            values.get("TRAFFIC_RAG_BACKUP_ENABLED"),
            default=False,
        ),
        backup_r2_bucket=values.get("TRAFFIC_RAG_BACKUP_R2_BUCKET", values.get("R2_BUCKET", "traffic-rag-private")),
        backup_r2_prefix=values.get("TRAFFIC_RAG_BACKUP_R2_PREFIX", "supabase-backups"),
        backup_r2_endpoint_url=values.get("TRAFFIC_RAG_BACKUP_R2_ENDPOINT_URL", values.get("R2_ENDPOINT_URL", "")),
        backup_encryption_key_env=values.get(
            "TRAFFIC_RAG_BACKUP_ENCRYPTION_KEY_ENV",
            "TRAFFIC_RAG_BACKUP_ENCRYPTION_KEY",
        ),
        backup_database_url_env=values.get(
            "TRAFFIC_RAG_BACKUP_DATABASE_URL_ENV",
            "TRAFFIC_RAG_BACKUP_DATABASE_URL",
        ),
        backup_health_path=_path(
            values.get("TRAFFIC_RAG_BACKUP_HEALTH_PATH"),
            root / "state" / "backup-health.json",
        ),
        backup_max_age_seconds=_int_between(
            "TRAFFIC_RAG_BACKUP_MAX_AGE_SECONDS",
            values.get("TRAFFIC_RAG_BACKUP_MAX_AGE_SECONDS"),
            default=36 * 60 * 60,
            minimum=3600,
            maximum=7 * 86_400,
        ),
        restore_drill_max_age_seconds=_int_between(
            "TRAFFIC_RAG_RESTORE_DRILL_MAX_AGE_SECONDS",
            values.get("TRAFFIC_RAG_RESTORE_DRILL_MAX_AGE_SECONDS"),
            default=8 * 24 * 60 * 60,
            minimum=86_400,
            maximum=30 * 86_400,
        ),
        backup_retention_daily=_int_between(
            "TRAFFIC_RAG_BACKUP_RETENTION_DAILY",
            values.get("TRAFFIC_RAG_BACKUP_RETENTION_DAILY"),
            default=7,
            minimum=1,
            maximum=90,
        ),
        backup_retention_weekly=_int_between(
            "TRAFFIC_RAG_BACKUP_RETENTION_WEEKLY",
            values.get("TRAFFIC_RAG_BACKUP_RETENTION_WEEKLY"),
            default=4,
            minimum=1,
            maximum=52,
        ),
        backup_retention_monthly=_int_between(
            "TRAFFIC_RAG_BACKUP_RETENTION_MONTHLY",
            values.get("TRAFFIC_RAG_BACKUP_RETENTION_MONTHLY"),
            default=6,
            minimum=1,
            maximum=24,
        ),
        commercial_catalog_path=Path(
            values.get("TRAFFIC_RAG_COMMERCIAL_CATALOG_PATH", "config/commercial/catalog.json")
        ),
    )
    return config.validate()
