"""Small security helpers for production API contracts."""

from __future__ import annotations

import hashlib
import hmac
import secrets
import time
from dataclasses import dataclass


def sha256_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def safe_token(byte_count: int = 32) -> str:
    return secrets.token_urlsafe(byte_count)


@dataclass(frozen=True)
class AnonymousSession:
    session_id: str
    csrf_token: str
    expires_at: float

    @property
    def session_hash(self) -> str:
        return sha256_text(self.session_id)


class InMemorySessionManager:
    """Launch-safe session primitive used until the SQLite-backed store lands."""

    def __init__(self, *, ttl_seconds: int = 1800) -> None:
        self.ttl_seconds = ttl_seconds
        self._sessions: dict[str, AnonymousSession] = {}

    def create(self) -> AnonymousSession:
        session = AnonymousSession(
            session_id=safe_token(),
            csrf_token=safe_token(),
            expires_at=time.time() + self.ttl_seconds,
        )
        self._sessions[session.session_hash] = session
        return session

    def verify(self, session_id: str, csrf_token: str) -> bool:
        session = self._sessions.get(sha256_text(session_id))
        if session is None or session.expires_at < time.time():
            return False
        return hmac.compare_digest(session.csrf_token, csrf_token)

