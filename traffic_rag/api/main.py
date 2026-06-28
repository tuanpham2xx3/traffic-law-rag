"""Uvicorn entrypoint for the production API."""

from traffic_rag.api import create_fastapi_app

app = create_fastapi_app()

