import pytest

from traffic_rag.config import ConfigError, ProductionConfig


def _production_env(**overrides):
    env = {
        "TRAFFIC_RAG_ENV": "production",
        "TRAFFIC_RAG_PUBLIC_HOSTS": "hoidapgiaothong.pqt69.site",
        "TRAFFIC_RAG_API_HOSTS": "apihoidapgiaothong.pqt69.site",
        "TRAFFIC_RAG_OPS_HOSTS": "opshoidapgiaothong.pqt69.site",
        "TRAFFIC_RAG_SESSION_SECRET": "x" * 40,
        "TRAFFIC_RAG_TURNSTILE_SECRET": "turnstile-secret",
        "TRAFFIC_RAG_CF_ACCESS_ISSUER": "https://team.cloudflareaccess.com",
        "TRAFFIC_RAG_CF_ACCESS_AUDIENCE": "audience",
        "TRAFFIC_RAG_CF_ACCESS_OWNER_EMAIL": "owner@example.test",
        "TRAFFIC_RAG_CF_ACCESS_JWKS_URL": "https://team.cloudflareaccess.com/cdn-cgi/access/certs",
    }
    env.update(overrides)
    return env


def test_local_config_defaults_to_approved_router_and_rollback():
    config = ProductionConfig.from_env({})

    assert config.router_variant == "rule_router"
    assert config.rollback_retriever_variant == "bm25_safe_router"
    assert "apihoidapgiaothong.pqt69.site" in config.allowed_hosts
    assert config.docs_enabled is False


def test_production_config_requires_secret_and_access_settings():
    env = _production_env()
    env.pop("TRAFFIC_RAG_TURNSTILE_SECRET")

    with pytest.raises(ConfigError, match="TRAFFIC_RAG_TURNSTILE_SECRET"):
        ProductionConfig.from_env(env)


def test_production_config_requires_jwks_url_to_match_access_issuer():
    with pytest.raises(ConfigError, match="match the HTTPS issuer"):
        ProductionConfig.from_env(
            _production_env(
                TRAFFIC_RAG_CF_ACCESS_JWKS_URL="https://attacker.example/cdn-cgi/access/certs"
            )
        )


def test_production_config_rejects_docs_and_wildcard_hosts():
    with pytest.raises(ConfigError, match="docs"):
        ProductionConfig.from_env(_production_env(TRAFFIC_RAG_DOCS_ENABLED="true"))

    with pytest.raises(ConfigError, match="wildcard"):
        ProductionConfig.from_env(_production_env(TRAFFIC_RAG_API_HOSTS="*"))


def test_numeric_config_rejects_bool_like_values():
    with pytest.raises(ConfigError, match="TRAFFIC_RAG_QUEUE_CAPACITY"):
        ProductionConfig.from_env({"TRAFFIC_RAG_QUEUE_CAPACITY": "true"})
