"""Uvicorn entrypoint for the production API."""

import os

from traffic_rag.api import create_app
from traffic_rag.auth.security import TurnstileVerifier


app = create_app(
    turnstile=TurnstileVerifier(test_mode=True)
    if os.environ.get("TRAFFIC_RAG_SANDBOX_TURNSTILE_TEST_MODE") == "true"
    else None
)
