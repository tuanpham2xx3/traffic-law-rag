import pytest

from traffic_rag.config import ConfigError, ProductionConfig
from traffic_rag.graphiti_sidecar.schema import GRAPHITI_SIDECAR_ROUTE, GraphitiSidecarConfig, validate_config
from traffic_rag.runtime.retriever import config_from_env


def test_rf9_graphiti_default_off_and_read_only():
    config = GraphitiSidecarConfig()
    report = validate_config(config)

    assert config.enabled is False
    assert config.mode == "disabled"
    assert report["checks"]["graphiti_default_off"] is True
    assert report["checks"]["read_only"] is True
    assert report["checks"]["online_writes_disabled"] is True


def test_rf9_graphiti_config_fail_closed_for_unsafe_flags():
    config = GraphitiSidecarConfig(enabled=True, mode="experimental_sidecar", read_only=False, allow_online_writes=True).with_fingerprint()
    report = validate_config(config)

    assert report["usable"] is False
    assert report["checks"]["read_only"] is False
    assert report["checks"]["online_writes_disabled"] is False


def test_rf9_graphiti_cannot_be_production_default_or_env_retriever():
    with pytest.raises(ConfigError):
        ProductionConfig(default_retriever=GRAPHITI_SIDECAR_ROUTE).validate()
    with pytest.raises(ValueError, match="unsupported RETRIEVER_VARIANT"):
        config_from_env({"RETRIEVER_VARIANT": GRAPHITI_SIDECAR_ROUTE})
