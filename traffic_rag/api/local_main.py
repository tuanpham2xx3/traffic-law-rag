"""Local-only Uvicorn entrypoint with secrets kept out of public config.

Production must continue to use :mod:`traffic_rag.api.main`.  This module exists
because development ``.env`` files share a process environment with Uvicorn,
while the public configuration loader intentionally rejects secret-shaped keys.
"""

from __future__ import annotations

import os

from traffic_rag.api import create_app
from traffic_rag.config import SECRET_NAME_RE, ConfigError, load_production_config


def _local_public_environment() -> dict[str, str]:
    """Return app configuration without leaking secret values into it."""

    demo_mode = os.environ.get("TRAFFIC_RAG_APP_MODE", "").casefold() == "demo_ip"
    return {
        name: value
        for name, value in os.environ.items()
        if not (
            name.startswith("TRAFFIC_RAG_")
            and SECRET_NAME_RE.search(name)
            and not (demo_mode and name == "TRAFFIC_RAG_DEMO_IDENTITY_SECRET")
        )
    }


if os.environ.get("TRAFFIC_RAG_ENV", "").casefold() == "production":
    raise ConfigError("local_main must never be used for production")

app = create_app(
    config=load_production_config(_local_public_environment()),
    session_secret=os.environ.get("TRAFFIC_RAG_SESSION_SECRET", ""),
)
