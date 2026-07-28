from __future__ import annotations

from pathlib import Path

import pytest

from traffic_rag.config import (
    AppMode,
    ConfigError,
    DemoIdentityMode,
    HistoryBackend,
    ProductionConfig,
    load_production_config,
)
from traffic_rag.deploy_check import main as deploy_check_main


def _demo_env(tmp_path: Path) -> dict[str, str]:
    return {
        "TRAFFIC_RAG_ENV": "production",
        "TRAFFIC_RAG_APP_MODE": "demo_ip",
        "TRAFFIC_RAG_HISTORY_BACKEND": "sqlite_demo",
        "TRAFFIC_RAG_DEMO_IDENTITY_MODE": "ip_plus_cookie",
        "TRAFFIC_RAG_PUBLIC_HOST": "demo.example.test",
        "TRAFFIC_RAG_API_HOST": "demo-api.example.test",
        "TRAFFIC_RAG_OPS_HOST": "demo-ops.example.test",
        "TRAFFIC_RAG_ALLOWED_ORIGIN": "https://demo.example.test",
        "TRAFFIC_RAG_ROOT": str(tmp_path),
        "TRAFFIC_RAG_SESSION_SECRET": "s" * 40,
        "TRAFFIC_RAG_TURNSTILE_SECRET": "turnstile-secret",
        "TRAFFIC_RAG_DEMO_IDENTITY_SECRET": "i" * 40,
        "TRAFFIC_RAG_CHAT_ENCRYPTION_KEY": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
        "TRAFFIC_RAG_CF_ACCESS_ISSUER": "https://team.cloudflareaccess.com",
        "TRAFFIC_RAG_CF_ACCESS_AUDIENCE": "demo-ops-audience",
        "TRAFFIC_RAG_CF_ACCESS_OWNER_EMAIL": "owner@example.test",
        "TRAFFIC_RAG_CF_ACCESS_JWKS_URL": "https://team.cloudflareaccess.com/cdn-cgi/access/certs",
    }


def test_demo_profile_parses_with_isolated_defaults(tmp_path: Path) -> None:
    config = load_production_config(_demo_env(tmp_path))

    assert config.app_mode is AppMode.DEMO_IP
    assert config.history_backend is HistoryBackend.SQLITE_DEMO
    assert config.demo_identity_mode is DemoIdentityMode.IP_PLUS_COOKIE
    assert config.history_enabled is True
    assert config.bind_host == "127.0.0.1"
    assert config.bind_port == 8010
    assert config.process_supervisor == "supervisor_demo_entrypoint"
    assert config.sqlite_path == tmp_path / "state" / "runtime.sqlite3"
    assert config.demo_history_path == tmp_path / "state" / "demo-history.sqlite3"
    assert config.demo_owner_rpm == 12
    assert config.demo_network_rpm == 30
    assert config.per_project_rpm == 45
    assert config.global_rpm == 60
    assert config.memory_compaction_enabled is False
    assert config.memory_context_enabled is False
    assert config.memory_rebuild_enabled is False
    assert config.clarification_enabled is False


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("TRAFFIC_RAG_APP_MODE", "anonymous"),
        ("TRAFFIC_RAG_HISTORY_BACKEND", "sqlite"),
        ("TRAFFIC_RAG_DEMO_IDENTITY_MODE", "cookie"),
    ],
)
def test_demo_profile_rejects_unknown_modes(tmp_path: Path, name: str, value: str) -> None:
    env = _demo_env(tmp_path)
    env[name] = value

    with pytest.raises(ConfigError, match=name):
        load_production_config(env)


def test_demo_profile_requires_production_security_environment(tmp_path: Path) -> None:
    env = _demo_env(tmp_path)
    env.pop("TRAFFIC_RAG_ENV")

    with pytest.raises(ConfigError, match="TRAFFIC_RAG_ENV=production"):
        load_production_config(env)


@pytest.mark.parametrize(
    "name",
    [
        "TRAFFIC_RAG_DEMO_IDENTITY_SECRET",
        "TRAFFIC_RAG_CHAT_ENCRYPTION_KEY",
    ],
)
def test_demo_profile_requires_demo_secrets(tmp_path: Path, name: str) -> None:
    env = _demo_env(tmp_path)
    env.pop(name)

    with pytest.raises(ConfigError, match=name):
        load_production_config(env)


def test_demo_profile_rejects_mixed_history_and_deployment_contracts(tmp_path: Path) -> None:
    env = _demo_env(tmp_path)
    env["TRAFFIC_RAG_HISTORY_BACKEND"] = "supabase"
    with pytest.raises(ConfigError, match="requires sqlite_demo"):
        load_production_config(env)

    env = _demo_env(tmp_path)
    env["TRAFFIC_RAG_BIND_PORT"] = "8000"
    with pytest.raises(ConfigError, match="8010"):
        load_production_config(env)

    env = _demo_env(tmp_path)
    env["TRAFFIC_RAG_PROCESS_SUPERVISOR"] = "supervisor_daytona_entrypoint"
    with pytest.raises(ConfigError, match="supervisor_demo_entrypoint"):
        load_production_config(env)


def test_production_rejects_demo_history_backend() -> None:
    with pytest.raises(ConfigError, match="only valid in demo_ip"):
        ProductionConfig(
            history_backend=HistoryBackend.SQLITE_DEMO,
            history_enabled=True,
        ).validate()


def test_legacy_history_flag_maps_to_supabase() -> None:
    config = load_production_config(
        {
            "TRAFFIC_RAG_HISTORY_ENABLED": "true",
            "TRAFFIC_RAG_SUPABASE_URL": "https://project.supabase.co",
            "TRAFFIC_RAG_SUPABASE_JWKS_URL": "https://project.supabase.co/auth/v1/.well-known/jwks.json",
            "TRAFFIC_RAG_SUPABASE_JWT_ISSUER": "https://project.supabase.co/auth/v1",
        }
    )

    assert config.app_mode is AppMode.PRODUCTION
    assert config.history_backend is HistoryBackend.SUPABASE
    assert config.history_enabled is True


def test_explicit_history_backend_rejects_conflicting_legacy_flag(tmp_path: Path) -> None:
    env = _demo_env(tmp_path)
    env["TRAFFIC_RAG_HISTORY_ENABLED"] = "false"

    with pytest.raises(ConfigError, match="conflicts"):
        load_production_config(env)


def test_demo_deploy_check_does_not_require_supabase(tmp_path: Path) -> None:
    env = _demo_env(tmp_path)
    env.update(
        {
            "GEMINI_API_KEYS": "gemini-test-key",
            "TELEGRAM_BOT_TOKEN": "123456:telegram-token",
            "TELEGRAM_ALERT_CHAT_ID": "-1001234567890",
        }
    )
    env_file = tmp_path / "demo.env"
    env_file.write_text(
        "\n".join(f"{key}={value}" for key, value in env.items()) + "\n",
        encoding="utf-8",
    )

    assert deploy_check_main(["--env-file", str(env_file)]) == 0
