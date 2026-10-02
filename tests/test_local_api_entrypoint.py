from __future__ import annotations

import importlib
import sys

import pytest


def _reload_local_main():
    sys.modules.pop("traffic_rag.api.local_main", None)
    return importlib.import_module("traffic_rag.api.local_main")


def test_local_entrypoint_keeps_secret_out_of_public_config(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("TRAFFIC_RAG_ENV", raising=False)
    monkeypatch.setenv("TRAFFIC_RAG_SESSION_SECRET", "s" * 40)

    module = _reload_local_main()

    assert module.app is not None
    assert "TRAFFIC_RAG_SESSION_SECRET" not in module._local_public_environment()


def test_local_entrypoint_refuses_production(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TRAFFIC_RAG_ENV", "production")
    monkeypatch.setenv("TRAFFIC_RAG_SESSION_SECRET", "s" * 40)

    with pytest.raises(ValueError, match="must never be used for production"):
        _reload_local_main()

    sys.modules.pop("traffic_rag.api.local_main", None)
