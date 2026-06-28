"""FastAPI application factories for Traffic-RAG production."""

from traffic_rag.api.app import create_app, create_fastapi_app

__all__ = ["create_app", "create_fastapi_app"]
