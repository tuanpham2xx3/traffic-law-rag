"""Host routing, anonymous sessions, CSRF, and operations auth helpers."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import time
from dataclasses import dataclass
from typing import Any

from traffic_rag.config import ProductionConfig


class AuthError(PermissionError):
    pass


def hash_token(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")


def _unb64(data: str) -> bytes:
    return base64.urlsafe_b64decode(data + ("=" * (-len(data) % 4)))


@dataclass(frozen=True)
class SessionBundle:
    cookie_value: str
    csrf_token: str
    session_hash: str
    csrf_hash: str
    expires_at: float


class SessionSigner:
    def __init__(self, secret: str) -> None:
        if len(secret) < 32:
            raise AuthError("session signing secret must be at least 32 characters")
        self.secret = secret.encode("utf-8")

    def issue(self, *, now: float | None = None, lifetime_seconds: int = 1800) -> SessionBundle:
        now = time.time() if now is None else now
        session_id = secrets.token_urlsafe(32)
        csrf_token = secrets.token_urlsafe(32)
        expires_at = now + lifetime_seconds
        payload = {"sid": session_id, "exp": expires_at}
        payload_b64 = _b64(json.dumps(payload, sort_keys=True).encode("utf-8"))
        sig = hmac.new(self.secret, payload_b64.encode("ascii"), hashlib.sha256).hexdigest()
        cookie_value = f"{payload_b64}.{sig}"
        return SessionBundle(
            cookie_value=cookie_value,
            csrf_token=csrf_token,
            session_hash=hash_token(session_id),
            csrf_hash=hash_token(csrf_token),
            expires_at=expires_at,
        )

    def verify(self, cookie_value: str, *, now: float | None = None) -> str:
        now = time.time() if now is None else now
        try:
            payload_b64, sig = cookie_value.split(".", 1)
            expected = hmac.new(self.secret, payload_b64.encode("ascii"), hashlib.sha256).hexdigest()
            if not hmac.compare_digest(sig, expected):
                raise AuthError("invalid session signature")
            payload = json.loads(_unb64(payload_b64).decode("utf-8"))
        except Exception as exc:
            raise AuthError("invalid session cookie") from exc
        if float(payload.get("exp") or 0) <= now:
            raise AuthError("expired session")
        return hash_token(str(payload.get("sid") or ""))


def verify_csrf(*, expected_hash: str, token: str) -> None:
    if not token or not hmac.compare_digest(expected_hash, hash_token(token)):
        raise AuthError("invalid csrf token")


def route_zone_for_host(config: ProductionConfig, host_header: str) -> str:
    host = host_header.split(":", 1)[0].lower()
    if host in config.public_hostnames:
        return "public"
    if host in config.api_hostnames:
        return "api"
    if host in config.ops_hostnames:
        return "ops"
    raise AuthError("unknown host")


def require_exact_origin(config: ProductionConfig, origin: str | None) -> None:
    if origin != config.allowed_origin:
        raise AuthError("invalid origin")


class TurnstileVerifier:
    def __init__(self, *, secret: str | None = None, test_mode: bool = False) -> None:
        self.secret = secret or ""
        self.test_mode = test_mode

    def verify(self, *, token: str, expected_action: str, expected_hostname: str) -> None:
        if self.test_mode:
            if token != "test-pass":
                raise AuthError("turnstile rejected")
            return
        if not self.secret:
            raise AuthError("turnstile secret missing")
        raise AuthError("live turnstile verification requires deployment adapter")


@dataclass(frozen=True)
class AccessPrincipal:
    email: str
    role: str


class AccessVerifier:
    """Small strict verifier for local tests and fail-closed production wiring.

    Production deployment will use Cloudflare JWKS verification. Until that
    adapter is configured, only deterministic HMAC test assertions are accepted.
    """

    def __init__(self, *, owner_email: str, audience: str = "", issuer: str = "", test_secret: str = "") -> None:
        self.owner_email = owner_email
        self.audience = audience
        self.issuer = issuer
        self.test_secret = test_secret

    def verify(self, assertion: str | None) -> AccessPrincipal:
        if not assertion:
            raise AuthError("missing access assertion")
        if not self.test_secret:
            raise AuthError("cloudflare access JWKS adapter is not configured")
        try:
            payload_b64, sig = assertion.split(".", 1)
            expected = hmac.new(self.test_secret.encode("utf-8"), payload_b64.encode("ascii"), hashlib.sha256).hexdigest()
            if not hmac.compare_digest(sig, expected):
                raise AuthError("bad access signature")
            payload = json.loads(_unb64(payload_b64).decode("utf-8"))
        except Exception as exc:
            raise AuthError("invalid access assertion") from exc
        if payload.get("aud") != self.audience or payload.get("iss") != self.issuer:
            raise AuthError("wrong access audience or issuer")
        if float(payload.get("exp") or 0) <= time.time():
            raise AuthError("expired access assertion")
        email = str(payload.get("email") or "")
        if email != self.owner_email:
            return AccessPrincipal(email=email, role="viewer")
        return AccessPrincipal(email=email, role="owner")


def make_test_access_assertion(*, email: str, audience: str, issuer: str, secret: str, expires_at: float | None = None) -> str:
    payload = {"email": email, "aud": audience, "iss": issuer, "exp": expires_at or (time.time() + 3600)}
    payload_b64 = _b64(json.dumps(payload, sort_keys=True).encode("utf-8"))
    sig = hmac.new(secret.encode("utf-8"), payload_b64.encode("ascii"), hashlib.sha256).hexdigest()
    return f"{payload_b64}.{sig}"
