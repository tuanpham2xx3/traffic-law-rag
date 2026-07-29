from __future__ import annotations

from pathlib import Path

import pytest

from traffic_rag.config import (
    AppMode,
    ConfigError,
    DemoIdentityMode,
    HistoryBackend,
    ProductionConfig,
    RF15Mode,
    load_production_config,
    seal_rf15_config_fingerprint,
)
from traffic_rag.deploy_check import main as deploy_check_main
from traffic_rag.runtime.gemini import load_env_file


ROOT = Path(__file__).resolve().parents[2]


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


def _rf15_env(
    env: dict[str, str],
    *,
    mode: RF15Mode | str,
    percent: float,
    kill_switch: bool = False,
) -> dict[str, str]:
    mode_value = mode.value if isinstance(mode, RF15Mode) else mode
    version = "rf15-demo-test-v1"
    step = f"rf15:{mode_value}"
    env.update(
        {
            "TRAFFIC_RAG_RF15_MODE": mode_value,
            "TRAFFIC_RAG_RF15_CANARY_PERCENT": str(percent),
            "TRAFFIC_RAG_RF15_KILL_SWITCH": str(kill_switch).lower(),
            "TRAFFIC_RAG_RF15_CONFIG_VERSION": version,
            "TRAFFIC_RAG_RF15_ROLLOUT_STEP": step,
            "TRAFFIC_RAG_RF15_CONFIG_FINGERPRINT": seal_rf15_config_fingerprint(
                mode=mode_value,
                canary_percent=percent,
                kill_switch=kill_switch,
                config_version=version,
                rollout_step=step,
            ),
            "TRAFFIC_RAG_RF15_ASSIGNMENT_SECRET": "a" * 40,
        }
    )
    return env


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


def test_demo_profile_allows_sqlite_clarification_but_keeps_supabase_memory_disabled(
    tmp_path: Path,
) -> None:
    env = _demo_env(tmp_path)
    env["TRAFFIC_RAG_CLARIFICATION_ENABLED"] = "true"

    config = load_production_config(env)

    assert config.clarification_enabled is True
    assert config.history_backend is HistoryBackend.SQLITE_DEMO
    assert config.memory_compaction_enabled is False
    assert config.memory_context_enabled is False
    assert config.memory_rebuild_enabled is False


@pytest.mark.parametrize(
    ("mode", "percent"),
    [
        (RF15Mode.SHADOW, 0.0),
        (RF15Mode.CANARY, 0.0),
        (RF15Mode.CANARY, 5.0),
        (RF15Mode.CANARY, 100.0),
        (RF15Mode.SERVE, 100.0),
    ],
)
def test_demo_profile_accepts_sealed_rf15_rollout_modes(
    tmp_path: Path,
    mode: RF15Mode,
    percent: float,
) -> None:
    config = load_production_config(
        _rf15_env(_demo_env(tmp_path), mode=mode, percent=percent)
    )

    assert config.rf15_mode is mode
    assert config.rf15_canary_percent == percent
    assert config.rf15_kill_switch is False
    assert config.build_rf15_rollout_config().is_valid is True


@pytest.mark.parametrize(
    ("mode", "percent", "message"),
    [
        (RF15Mode.OFF, 1.0, "off/shadow"),
        (RF15Mode.SHADOW, 1.0, "off/shadow"),
        (RF15Mode.SERVE, 99.0, "serve mode"),
    ],
)
def test_demo_profile_rejects_rf15_mode_percent_mismatch(
    tmp_path: Path,
    mode: RF15Mode,
    percent: float,
    message: str,
) -> None:
    env = _rf15_env(_demo_env(tmp_path), mode=mode, percent=percent)

    with pytest.raises(ConfigError, match=message):
        load_production_config(env)


@pytest.mark.parametrize("percent", [-0.01, 100.01])
def test_demo_profile_rejects_rf15_canary_outside_bounds(
    tmp_path: Path,
    percent: float,
) -> None:
    env = _rf15_env(_demo_env(tmp_path), mode=RF15Mode.CANARY, percent=percent)

    with pytest.raises(ConfigError, match="TRAFFIC_RAG_RF15_CANARY_PERCENT"):
        load_production_config(env)


def test_demo_profile_rejects_torn_rf15_fingerprint(tmp_path: Path) -> None:
    env = _rf15_env(_demo_env(tmp_path), mode=RF15Mode.CANARY, percent=5.0)
    env["TRAFFIC_RAG_RF15_CANARY_PERCENT"] = "10"

    with pytest.raises(ConfigError, match="fingerprint does not match"):
        load_production_config(env)


def test_demo_profile_requires_fingerprint_and_assignment_secret_only_when_rf15_active(
    tmp_path: Path,
) -> None:
    off_config = load_production_config(_demo_env(tmp_path))
    assert off_config.rf15_mode is RF15Mode.OFF

    active = _rf15_env(_demo_env(tmp_path), mode=RF15Mode.SHADOW, percent=0.0)
    active.pop("TRAFFIC_RAG_RF15_CONFIG_FINGERPRINT")
    with pytest.raises(ConfigError, match="CONFIG_FINGERPRINT"):
        load_production_config(active)

    active = _rf15_env(_demo_env(tmp_path), mode=RF15Mode.SHADOW, percent=0.0)
    active.pop("TRAFFIC_RAG_RF15_ASSIGNMENT_SECRET")
    with pytest.raises(ConfigError, match="RF15_ASSIGNMENT_SECRET"):
        load_production_config(active)


def test_demo_profile_rejects_short_or_placeholder_rf15_assignment_secret(
    tmp_path: Path,
) -> None:
    for secret in (
        "short",
        "<generate-at-least-32-random-bytes>",
        "change_me_with_32_placeholder_bytes",
    ):
        env = _rf15_env(_demo_env(tmp_path), mode=RF15Mode.CANARY, percent=5.0)
        env["TRAFFIC_RAG_RF15_ASSIGNMENT_SECRET"] = secret
        with pytest.raises(ConfigError, match="non-placeholder"):
            load_production_config(env)


@pytest.mark.parametrize(
    ("mode", "name", "value", "message"),
    [
        (
            RF15Mode.SHADOW,
            "TRAFFIC_RAG_RF15_SHADOW_DAILY_REQUEST_BUDGET",
            "51",
            "shadow budget",
        ),
        (
            RF15Mode.CANARY,
            "TRAFFIC_RAG_RF15_PROVIDER_DAILY_REQUEST_BUDGET",
            "51",
            "provider budget",
        ),
    ],
)
def test_demo_profile_rejects_active_rf15_budget_above_global_provider_budget(
    tmp_path: Path,
    mode: RF15Mode,
    name: str,
    value: str,
    message: str,
) -> None:
    percent = 0.0 if mode is RF15Mode.SHADOW else 5.0
    env = _rf15_env(_demo_env(tmp_path), mode=mode, percent=percent)
    env["TRAFFIC_RAG_PROVIDER_DAILY_REQUEST_BUDGET"] = "50"
    env[name] = value

    with pytest.raises(ConfigError, match=message):
        load_production_config(env)


def test_demo_template_locks_rf15_off_and_sqlite_clarification_defaults() -> None:
    env = load_env_file(ROOT / "config" / "env-templates" / "demo-local.env.template")

    assert env["TRAFFIC_RAG_RF15_MODE"] == "off"
    assert env["TRAFFIC_RAG_RF15_CANARY_PERCENT"] == "0"
    assert env["TRAFFIC_RAG_RF15_KILL_SWITCH"] == "true"
    assert env["TRAFFIC_RAG_RF15_SHADOW_DAILY_REQUEST_BUDGET"] == "50"
    assert env["TRAFFIC_RAG_RF15_PROVIDER_DAILY_REQUEST_BUDGET"] == "400"
    assert env["TRAFFIC_RAG_RF15_CANDIDATE_MAX_LEAVES"] == "4"
    assert env["TRAFFIC_RAG_CLARIFICATION_ENABLED"] == "true"
    assert env["TRAFFIC_RAG_MEMORY_CONTEXT_ENABLED"] == "false"
    assert env["TRAFFIC_RAG_MEMORY_REBUILD_ENABLED"] == "false"
    assert env["TRAFFIC_RAG_RF15_CONFIG_FINGERPRINT"] == seal_rf15_config_fingerprint(
        mode=env["TRAFFIC_RAG_RF15_MODE"],
        canary_percent=float(env["TRAFFIC_RAG_RF15_CANARY_PERCENT"]),
        kill_switch=env["TRAFFIC_RAG_RF15_KILL_SWITCH"] == "true",
        config_version=env["TRAFFIC_RAG_RF15_CONFIG_VERSION"],
        rollout_step=env["TRAFFIC_RAG_RF15_ROLLOUT_STEP"],
    )


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("TRAFFIC_RAG_APP_MODE", "anonymous"),
        ("TRAFFIC_RAG_HISTORY_BACKEND", "sqlite"),
        ("TRAFFIC_RAG_DEMO_IDENTITY_MODE", "cookie"),
        ("TRAFFIC_RAG_RF15_MODE", "enabled"),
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


def test_demo_deploy_check_rejects_active_rf15_without_assignment_secret(
    tmp_path: Path,
) -> None:
    env = _rf15_env(
        _demo_env(tmp_path),
        mode=RF15Mode.CANARY,
        percent=5.0,
    )
    env.update(
        {
            "GEMINI_API_KEYS": "gemini-test-key",
            "TELEGRAM_BOT_TOKEN": "123456:telegram-token",
            "TELEGRAM_ALERT_CHAT_ID": "-1001234567890",
        }
    )
    env_file = tmp_path / "demo-rf15.env"
    env_file.write_text(
        "\n".join(f"{key}={value}" for key, value in env.items()) + "\n",
        encoding="utf-8",
    )
    with pytest.raises(SystemExit, match="RF15 active deployment blocked"):
        deploy_check_main(["--env-file", str(env_file)])

    env.pop("TRAFFIC_RAG_RF15_ASSIGNMENT_SECRET")
    env_file.write_text(
        "\n".join(f"{key}={value}" for key, value in env.items()) + "\n",
        encoding="utf-8",
    )
    with pytest.raises(ConfigError, match="RF15_ASSIGNMENT_SECRET"):
        deploy_check_main(["--env-file", str(env_file)])
