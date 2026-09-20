"""Local-only Uvicorn entrypoint used by the GP demo rehearsal.

This mirrors the stable GP legacy entrypoint while keeping secret-shaped
environment variables out of the public configuration loader. Production must
continue to use :mod:`traffic_rag.api.main`.
"""

from __future__ import annotations

import os

from traffic_rag.api import create_app
from traffic_rag.config import SECRET_NAME_RE, ConfigError, load_production_config


def _local_public_environment() -> dict[str, str]:
    return {
        name: value
        for name, value in os.environ.items()
        if not (
            name.startswith("TRAFFIC_RAG_")
            and SECRET_NAME_RE.search(name)
            and name != "TRAFFIC_RAG_DEMO_IDENTITY_SECRET"
        )
        and name != "GEMINI_API_KEYS"
    }


if os.environ.get("TRAFFIC_RAG_ENV", "").casefold() == "production":
    raise ConfigError("local_main must never be used for production")


app = create_app(
    config=load_production_config(_local_public_environment()),
    session_secret=os.environ.get("TRAFFIC_RAG_SESSION_SECRET", ""),
)
