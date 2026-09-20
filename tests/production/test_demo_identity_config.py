from pathlib import Path

import pytest

from traffic_rag.auth.security import AuthError, DemoIdentityResolver
from traffic_rag.config import ConfigError, ProductionConfig, load_production_config


SECRET = "demo-identity-secret-with-at-least-32-characters"


def _demo_env(**overrides: str) -> dict[str, str]:
    return {
        "TRAFFIC_RAG_APP_MODE": "demo_ip",
        "TRAFFIC_RAG_HISTORY_BACKEND": "sqlite_demo",
        "TRAFFIC_RAG_DEMO_IDENTITY_SECRET": SECRET,
        **overrides,
    }


def test_defaults_preserve_production_mode_with_disabled_history() -> None:
    config = load_production_config({})
    assert config.app_mode == "production"
    assert config.history_backend == "disabled"
    assert config.history_enabled is False


def test_legacy_history_flag_maps_to_supabase() -> None:
    config = ProductionConfig(
        history_enabled=True,
        supabase_url="https://example.supabase.co",
        supabase_jwks_url="https://example.supabase.co/auth/v1/.well-known/jwks.json",
        supabase_jwt_issuer="https://example.supabase.co/auth/v1",
    ).validate()
    assert config.history_backend == "supabase"
    assert config.history_enabled is True


def test_demo_env_loads_bounded_seven_day_settings(tmp_path: Path) -> None:
    history_path = tmp_path / "guest.sqlite3"
    config = load_production_config(
        _demo_env(TRAFFIC_RAG_DEMO_HISTORY_PATH=str(history_path))
    )
    assert config.app_mode == "demo_ip"
    assert config.history_backend == "sqlite_demo"
    assert config.history_enabled is True
    assert config.demo_history_path == history_path
    assert config.demo_history_ttl_seconds == 7 * 24 * 60 * 60
    assert config.demo_device_cookie_max_age_seconds == 7 * 24 * 60 * 60


@pytest.mark.parametrize(
    "env",
    [
        _demo_env(TRAFFIC_RAG_HISTORY_BACKEND="supabase"),
        {
            "TRAFFIC_RAG_APP_MODE": "production",
            "TRAFFIC_RAG_HISTORY_BACKEND": "sqlite_demo",
            "TRAFFIC_RAG_HISTORY_ENABLED": "true",
        },
        _demo_env(TRAFFIC_RAG_HISTORY_ENABLED="false"),
    ],
)
def test_mixed_or_conflicting_modes_fail_closed(env: dict[str, str]) -> None:
    with pytest.raises(ConfigError):
        load_production_config(env)


def test_demo_mode_requires_strong_identity_secret() -> None:
    with pytest.raises(ConfigError, match="at least 32"):
        load_production_config(
            {
                "TRAFFIC_RAG_APP_MODE": "demo_ip",
                "TRAFFIC_RAG_HISTORY_BACKEND": "sqlite_demo",
            }
        )


def test_demo_mode_can_run_on_production_infrastructure_without_access_jwt() -> None:
    config = load_production_config(_demo_env(TRAFFIC_RAG_ENV="production"))
    assert config.app_mode == "demo_ip"
    assert config.dry_run_auth is True


def test_device_token_is_exactly_43_urlsafe_characters() -> None:
    resolver = DemoIdentityResolver(SECRET)
    token = resolver.new_device_token()
    assert len(token) == 43
    assert resolver.validate_device_token(token) == token
    with pytest.raises(AuthError):
        resolver.validate_device_token(token + "x")
    with pytest.raises(AuthError):
        resolver.validate_device_token("!" * 43)


def test_cf_connecting_ip_is_trusted_only_from_loopback() -> None:
    resolver = DemoIdentityResolver(SECRET)
    token = resolver.new_device_token()
    via_proxy = resolver.resolve(
        peer_host="127.0.0.1",
        headers={"CF-Connecting-IP": "203.0.113.8"},
        device_token=token,
    )
    direct = resolver.resolve(peer_host="203.0.113.8", headers={}, device_token=token)
    spoofed = resolver.resolve(
        peer_host="198.51.100.4",
        headers={"CF-Connecting-IP": "203.0.113.8"},
        device_token=token,
    )
    assert via_proxy == direct
    assert spoofed.network_hash != via_proxy.network_hash
    assert spoofed.owner_hash != via_proxy.owner_hash


def test_ipv4_is_exact_and_ipv6_is_normalized_to_slash_64() -> None:
    resolver = DemoIdentityResolver(SECRET)
    token = resolver.new_device_token()
    ipv4_a = resolver.resolve(peer_host="192.0.2.10", headers={}, device_token=token)
    ipv4_b = resolver.resolve(peer_host="192.0.2.11", headers={}, device_token=token)
    ipv6_a = resolver.resolve(peer_host="2001:db8:abcd:12::1", headers={}, device_token=token)
    ipv6_b = resolver.resolve(peer_host="2001:db8:abcd:12::beef", headers={}, device_token=token)
    ipv6_other = resolver.resolve(peer_host="2001:db8:abcd:13::1", headers={}, device_token=token)
    assert ipv4_a.network_hash != ipv4_b.network_hash
    assert ipv6_a.network_hash == ipv6_b.network_hash
    assert ipv6_a.owner_hash == ipv6_b.owner_hash
    assert ipv6_a.network_hash != ipv6_other.network_hash


def test_missing_device_token_is_issued_but_invalid_present_token_is_rejected() -> None:
    resolver = DemoIdentityResolver(SECRET)
    identity = resolver.resolve(peer_host="127.0.0.1", headers={}, device_token=None)
    assert identity.device_token_issued is True
    assert len(identity.device_token) == 43
    with pytest.raises(AuthError, match="invalid demo device token"):
        resolver.resolve(peer_host="127.0.0.1", headers={}, device_token="short")
