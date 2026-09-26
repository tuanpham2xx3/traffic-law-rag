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
    assert config.global_daily_limit == 10_000
    assert config.per_project_rpm == 12
    assert config.per_project_daily_limit == 10_000
    assert config.provider_daily_request_budget == 10_000
    assert config.memory_context_enabled is True
    assert config.memory_rebuild_enabled is True
    assert config.memory_conflict_max_attempts == 3
    assert config.memory_rebuild_max_attempts == 3
    assert config.memory_rebuild_lease_seconds == 60
    assert config.memory_rebuild_job_limit_per_user == 20
    assert config.memory_checkpoint_keep_count == 5
    assert config.memory_checkpoint_max_age_days == 30
    assert config.clarification_enabled is True
    assert config.clarification_max_rounds == 3
    assert config.clarification_classifier_enabled is False
    assert config.backup_enabled is False
    assert config.backup_r2_bucket == "traffic-rag-private"
    assert config.backup_r2_prefix == "supabase-backups"
    assert config.backup_health_path == Path("/home/daytona/traffic-rag/state/backup-health.json")
    assert config.backup_max_age_seconds == 129600
    assert config.restore_drill_max_age_seconds == 691200


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("TRAFFIC_RAG_MEMORY_CONFLICT_MAX_ATTEMPTS", "0"),
        ("TRAFFIC_RAG_MEMORY_REBUILD_MAX_ATTEMPTS", "11"),
        ("TRAFFIC_RAG_MEMORY_REBUILD_LEASE_SECONDS", "14"),
        ("TRAFFIC_RAG_MEMORY_REBUILD_JOB_LIMIT_PER_USER", "101"),
        ("TRAFFIC_RAG_MEMORY_CHECKPOINT_KEEP_COUNT", "0"),
        ("TRAFFIC_RAG_MEMORY_CHECKPOINT_MAX_AGE_DAYS", "366"),
        ("TRAFFIC_RAG_BACKUP_MAX_AGE_SECONDS", "3599"),
        ("TRAFFIC_RAG_RESTORE_DRILL_MAX_AGE_SECONDS", "86399"),
        ("TRAFFIC_RAG_BACKUP_RETENTION_DAILY", "0"),
    ],
)
def test_be14c_memory_config_rejects_values_outside_safe_bounds(name: str, value: str) -> None:
    with pytest.raises(ConfigError, match=name):
        load_production_config({name: value})


def test_be14c_memory_config_parses_rollback_flags() -> None:
    config = load_production_config(
        {
            "TRAFFIC_RAG_MEMORY_CONTEXT_ENABLED": "false",
            "TRAFFIC_RAG_MEMORY_REBUILD_ENABLED": "off",
            "TRAFFIC_RAG_CLARIFICATION_ENABLED": "0",
        }
    )

    assert config.memory_context_enabled is False
    assert config.memory_rebuild_enabled is False
    assert config.clarification_enabled is False


def test_be13_backup_config_parses_paths_and_private_r2_contract(tmp_path: Path) -> None:
    config = load_production_config(
        {
            "TRAFFIC_RAG_ROOT": str(tmp_path),
            "TRAFFIC_RAG_BACKUP_ENABLED": "true",
            "TRAFFIC_RAG_BACKUP_R2_BUCKET": "traffic-rag-private",
            "TRAFFIC_RAG_BACKUP_R2_PREFIX": "supabase-backups/nightly",
            "TRAFFIC_RAG_BACKUP_HEALTH_PATH": str(tmp_path / "state" / "be13-health.json"),
        }
    )

    assert config.backup_enabled is True
    assert config.backup_health_path == tmp_path / "state" / "be13-health.json"
    assert config.backup_r2_prefix == "supabase-backups/nightly"


def test_be13_backup_config_rejects_public_bucket_when_enabled() -> None:
    with pytest.raises(ConfigError, match="private traffic-rag bucket"):
        load_production_config(
            {
                "TRAFFIC_RAG_BACKUP_ENABLED": "true",
                "TRAFFIC_RAG_BACKUP_R2_BUCKET": "public-bucket",
            }
        )


def test_production_config_rejects_secret_like_public_env() -> None:
    with pytest.raises(ConfigError):
        load_production_config({"TRAFFIC_RAG_SESSION_SECRET": "do-not-put-secret-here"})


def test_production_config_rejects_permissive_origin() -> None:
    with pytest.raises(ConfigError):
        load_production_config({"TRAFFIC_RAG_ALLOWED_ORIGIN": "*"})


def test_production_config_rejects_non_bm25_default() -> None:
    with pytest.raises(ConfigError):
        ProductionConfig(default_retriever="routed_intent_rerank").validate()


def test_production_config_accepts_full_bm25_with_safe_rollback() -> None:
    config = ProductionConfig(default_retriever="bm25_baseline").validate()

    assert config.default_retriever == "bm25_baseline"
    assert config.rollback_retriever == "bm25_safe_router"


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
        {"global_daily_limit": 10_001},
        {"per_project_rpm": 13},
        {"per_project_daily_limit": 10_001},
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


def test_production_config_parses_cpu_reranker_settings(tmp_path: Path) -> None:
    model_path = tmp_path / "model-int8.onnx"
    config = load_production_config(
        {
            "TRAFFIC_RAG_RERANKER_ENABLED": "true",
            "TRAFFIC_RAG_RERANKER_MODEL_PATH": str(model_path),
            "TRAFFIC_RAG_RERANKER_CANDIDATE_K": "20",
            "TRAFFIC_RAG_RERANKER_BATCH_SIZE": "4",
            "TRAFFIC_RAG_RERANKER_MAX_LATENCY_MS": "2500",
            "TRAFFIC_RAG_RERANKER_THREADS": "2",
        }
    )

    assert config.reranker_enabled is True
    assert config.reranker_model_path == model_path
    assert config.reranker_candidate_k == 20
    assert config.reranker_batch_size == 4
    assert config.reranker_max_latency_ms == 2500
    assert config.reranker_threads == 2


def test_production_config_parses_hybrid_e5_settings(tmp_path: Path) -> None:
    config = load_production_config(
        {
            "TRAFFIC_RAG_HYBRID_E5_ENABLED": "true",
            "TRAFFIC_RAG_E5_EMBEDDINGS_PATH": str(tmp_path / "vectors.npz"),
            "TRAFFIC_RAG_E5_METADATA_PATH": str(tmp_path / "vectors.json"),
            "TRAFFIC_RAG_E5_MODEL_CACHE_DIR": str(tmp_path / "model-cache"),
            "TRAFFIC_RAG_E5_LOCAL_FILES_ONLY": "true",
        }
    )

    assert config.hybrid_e5_enabled is True
    assert config.e5_embeddings_path == tmp_path / "vectors.npz"
    assert config.e5_metadata_path == tmp_path / "vectors.json"
    assert config.e5_model_cache_dir == tmp_path / "model-cache"
    assert config.e5_local_files_only is True
