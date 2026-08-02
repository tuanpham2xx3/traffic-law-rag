"""Uvicorn entrypoint for the production API."""

from traffic_rag.api import create_app


app = create_app()
