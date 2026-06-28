from pathlib import Path

import pytest

from traffic_rag.config import ConfigError, ProductionConfig, load_production_config


def test_production_config_defaults_are_locked() -> None:
    config = load_production_config({})

    assert config.public_host == "hoidapgiaothong.pqt69.site"
    assert config.api_host == "apihoidapgiaothong.pqt69.site"
    assert config.ops_host == "opshoidapgiaothong.pqt69.site"
    assert config.allowed_origin == "https://hoidapgiaothong.pqt69.site"
    assert config.default_retriever == "bm25_safe_router"
    assert config.router_variant == "rule_router"
    assert config.expose_docs is False
    assert config.bind_host == "127.0.0.1"
    assert config.bind_port == 8000
    assert config.uvicorn_workers == 1
    assert config.cloudflared_protocol == "http2"
    assert config.deployment_runtime == "direct_python"
    assert config.process_supervisor == "supervisor_daytona_entrypoint"
    assert config.rollback_retriever == "bm25_safe_router"
    assert config.global_daily_limit == 4000
    assert config.per_project_rpm == 12
    assert config.per_project_daily_limit == 400


def test_production_config_rejects_secret_like_public_env() -> None:
    with pytest.raises(ConfigError):
        load_production_config({"TRAFFIC_RAG_SESSION_SECRET": "do-not-put-secret-here"})


def test_production_config_rejects_permissive_origin() -> None:
    with pytest.raises(ConfigError):
        load_production_config({"TRAFFIC_RAG_ALLOWED_ORIGIN": "*"})


def test_production_config_rejects_non_bm25_default() -> None:
    with pytest.raises(ConfigError):
        ProductionConfig(default_retriever="routed_intent_rerank").validate()


@pytest.mark.parametrize(
    "kwargs",
    [
        {"bind_host": "0.0.0.0"},
        {"bind_port": 8080},
        {"uvicorn_workers": 2},
        {"cloudflared_protocol": "quic"},
        {"deployment_runtime": "docker"},
        {"process_supervisor": "systemd"},
        {"rollback_retriever": "routed_intent_rerank"},
        {"global_daily_limit": 4001},
        {"per_project_rpm": 13},
        {"per_project_daily_limit": 401},
    ],
)
def test_production_config_rejects_deployment_drift(kwargs) -> None:
    with pytest.raises(ConfigError):
        ProductionConfig(**kwargs).validate()


def test_production_config_accepts_tmp_paths(tmp_path: Path) -> None:
    config = load_production_config(
        {
            "TRAFFIC_RAG_ROOT": str(tmp_path),
            "TRAFFIC_RAG_SQLITE_PATH": str(tmp_path / "state" / "runtime.sqlite3"),
            "TRAFFIC_RAG_CORPUS_DIR": str(tmp_path / "corpus" / "current"),
        }
    )

    assert config.sqlite_path == tmp_path / "state" / "runtime.sqlite3"
    assert config.corpus_dir == tmp_path / "corpus" / "current"
