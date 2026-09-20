"""Host routing, anonymous sessions, CSRF, and operations auth helpers."""

from __future__ import annotations

import base64
import asyncio
import hashlib
import hmac
import ipaddress
import json
import re
import secrets
import time
import uuid
from dataclasses import dataclass
from typing import Any, Callable, Mapping

import httpx
import jwt

from traffic_rag.config import ProductionConfig


class AuthError(PermissionError):
    pass


DEVICE_TOKEN_RE = re.compile(r"^[A-Za-z0-9_-]{43}$")


@dataclass(frozen=True)
class DemoIdentity:
    """Pseudonymous demo owner derived without retaining a raw client IP."""

    owner_hash: str
    network_hash: str
    device_token: str
    device_token_issued: bool


class DemoIdentityResolver:
    """Resolve a demo identity while trusting proxy headers only on loopback."""

    def __init__(self, secret: str) -> None:
        if len(secret) < 32:
            raise AuthError("demo identity secret must be at least 32 characters")
        self._secret = secret.encode("utf-8")

    @staticmethod
    def new_device_token() -> str:
        token = secrets.token_urlsafe(32)
        if not DEVICE_TOKEN_RE.fullmatch(token):  # defensive: token_urlsafe(32) is 43 chars
            raise AuthError("failed to generate device token")
        return token

    @staticmethod
    def validate_device_token(token: str) -> str:
        if not DEVICE_TOKEN_RE.fullmatch(token or ""):
            raise AuthError("invalid demo device token")
        return token

    @staticmethod
    def _header(headers: Mapping[str, str], name: str) -> str | None:
        wanted = name.casefold()
        for key, value in headers.items():
            if str(key).casefold() == wanted:
                return str(value).strip()
        return None

    @staticmethod
    def _network(value: str) -> str:
        try:
            address = ipaddress.ip_address(value.strip())
        except ValueError as exc:
            raise AuthError("invalid client IP address") from exc
        if isinstance(address, ipaddress.IPv4Address):
            return str(address)
        return str(ipaddress.ip_network(f"{address}/64", strict=False))

    def _digest(self, label: str, value: str) -> str:
        return hmac.new(
            self._secret,
            f"traffic-rag-demo:{label}\0{value}".encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()

    def resolve(
        self,
        *,
        peer_host: str,
        headers: Mapping[str, str],
        device_token: str | None,
    ) -> DemoIdentity:
        try:
            peer = ipaddress.ip_address(peer_host.strip())
        except ValueError as exc:
            raise AuthError("invalid peer IP address") from exc
        forwarded = self._header(headers, "CF-Connecting-IP")
        client_ip = forwarded if peer.is_loopback and forwarded else str(peer)
        network = self._network(client_ip)
        issued = device_token is None or device_token == ""
        token = self.new_device_token() if issued else self.validate_device_token(device_token)
        network_hash = self._digest("network", network)
        owner_hash = self._digest("owner", f"{token}\0{network}")
        return DemoIdentity(
            owner_hash=owner_hash,
            network_hash=network_hash,
            device_token=token,
            device_token_issued=issued,
        )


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


@dataclass(frozen=True)
class AccessPrincipal:
    email: str
    role: str


@dataclass(frozen=True)
class SupabasePrincipal:
    user_id: str
    role: str


class SupabaseJWTVerifier:
    """Fail-closed Supabase user JWT verifier with bounded JWKS caching."""

    ALGORITHMS = {"RS256", "ES256"}

    def __init__(
        self,
        *,
        issuer: str,
        audience: str,
        jwks_url: str,
        jwks_ttl_seconds: int = 300,
        clock_skew_seconds: int = 30,
        request_timeout_seconds: float = 5.0,
        transport: httpx.AsyncBaseTransport | None = None,
        test_secret: str = "",
        now: Callable[[], float] = time.time,
    ) -> None:
        self.issuer = issuer.rstrip("/")
        self.audience = audience
        self.jwks_url = jwks_url
        self.jwks_ttl_seconds = jwks_ttl_seconds
        self.clock_skew_seconds = clock_skew_seconds
        self.request_timeout_seconds = request_timeout_seconds
        self.transport = transport
        self.test_secret = test_secret
        self.now = now
        self._keys: dict[str, tuple[str, Any]] = {}
        self._jwks_expires_at = 0.0
        self._unknown_kids: dict[str, float] = {}
        self._refresh_lock = asyncio.Lock()

    async def verify(self, authorization: str | None) -> SupabasePrincipal:
        if not authorization or not authorization.startswith("Bearer "):
            raise AuthError("missing user assertion")
        assertion = authorization[7:].strip()
        if not assertion:
            raise AuthError("missing user assertion")
        if self.test_secret:
            payload = self._verify_test_assertion(assertion)
        else:
            payload = await self._verify_live_assertion(assertion)
        try:
            user_id = str(uuid.UUID(str(payload.get("sub") or "")))
        except (ValueError, AttributeError) as exc:
            raise AuthError("invalid user assertion") from exc
        role = str(payload.get("role") or "")
        if role != "authenticated":
            raise AuthError("invalid user assertion")
        return SupabasePrincipal(user_id=user_id, role=role)

    async def _verify_live_assertion(self, assertion: str) -> dict[str, Any]:
        if not all((self.issuer, self.audience, self.jwks_url)):
            raise AuthError("invalid user assertion")
        try:
            header = jwt.get_unverified_header(assertion)
            algorithm = str(header.get("alg") or "")
            kid = header.get("kid")
            if algorithm not in self.ALGORITHMS or not isinstance(kid, str) or not kid:
                raise AuthError("invalid user assertion")
            key_algorithm, key = await self._key_for(kid)
            if key_algorithm != algorithm:
                raise AuthError("invalid user assertion")
            payload = jwt.decode(
                assertion,
                key=key,
                algorithms=[algorithm],
                audience=self.audience,
                issuer=self.issuer,
                leeway=self.clock_skew_seconds,
                options={"require": ["exp", "iat", "iss", "aud", "sub", "role"]},
            )
            if float(payload["iat"]) > self.now() + self.clock_skew_seconds:
                raise AuthError("invalid user assertion")
            return payload
        except Exception as exc:
            if isinstance(exc, AuthError):
                raise
            raise AuthError("invalid user assertion") from exc

    async def _key_for(self, kid: str) -> tuple[str, Any]:
        now = self.now()
        if now < self._jwks_expires_at and kid in self._keys:
            return self._keys[kid]
        if now < self._unknown_kids.get(kid, 0):
            raise AuthError("invalid user assertion")
        async with self._refresh_lock:
            now = self.now()
            if now < self._jwks_expires_at and kid in self._keys:
                return self._keys[kid]
            await self._refresh_keys()
            if kid not in self._keys:
                self._unknown_kids[kid] = min(self._jwks_expires_at, self.now() + 30)
                raise AuthError("invalid user assertion")
            self._unknown_kids.pop(kid, None)
            return self._keys[kid]

    async def _refresh_keys(self) -> None:
        try:
            async with httpx.AsyncClient(
                transport=self.transport,
                timeout=self.request_timeout_seconds,
                follow_redirects=False,
            ) as client:
                response = await client.get(self.jwks_url)
            response.raise_for_status()
            raw_keys = response.json().get("keys")
            if not isinstance(raw_keys, list):
                raise ValueError
            keys: dict[str, tuple[str, Any]] = {}
            for raw in raw_keys:
                if not isinstance(raw, dict):
                    raise ValueError
                algorithm = str(raw.get("alg") or "")
                kid = raw.get("kid")
                if (
                    algorithm not in self.ALGORITHMS
                    or not isinstance(kid, str)
                    or not kid
                    or kid in keys
                    or raw.get("use") not in (None, "sig")
                ):
                    raise ValueError
                keys[kid] = (algorithm, jwt.PyJWK.from_dict(raw, algorithm=algorithm).key)
            if not keys:
                raise ValueError
        except Exception as exc:
            raise AuthError("invalid user assertion") from exc
        self._keys = keys
        self._jwks_expires_at = self.now() + self.jwks_ttl_seconds

    def _verify_test_assertion(self, assertion: str) -> dict[str, Any]:
        try:
            payload = jwt.decode(
                assertion,
                key=self.test_secret,
                algorithms=["HS256"],
                audience=self.audience,
                issuer=self.issuer,
                leeway=self.clock_skew_seconds,
                options={"require": ["exp", "iat", "iss", "aud", "sub", "role"]},
            )
            return payload
        except Exception as exc:
            raise AuthError("invalid user assertion") from exc


class AccessVerifier:
    """Strict Cloudflare Access RS256/JWKS verifier."""

    def __init__(
        self,
        *,
        owner_email: str,
        audience: str = "",
        issuer: str = "",
        jwks_url: str = "",
        jwks_ttl_seconds: int = 300,
        clock_skew_seconds: int = 30,
        request_timeout_seconds: float = 5.0,
        transport: httpx.AsyncBaseTransport | None = None,
        test_secret: str = "",
        now: Callable[[], float] = time.time,
    ) -> None:
        self.owner_email = owner_email
        self.audience = audience
        self.issuer = issuer
        self.jwks_url = jwks_url
        self.jwks_ttl_seconds = jwks_ttl_seconds
        self.clock_skew_seconds = clock_skew_seconds
        self.request_timeout_seconds = request_timeout_seconds
        self.transport = transport
        self.test_secret = test_secret
        self.now = now
        self._keys: dict[str, Any] = {}
        self._jwks_expires_at = 0.0
        self._unknown_kids: dict[str, float] = {}
        self._refresh_lock = asyncio.Lock()

    async def verify(self, assertion: str | None) -> AccessPrincipal:
        if not assertion:
            raise AuthError("missing access assertion")
        if self.test_secret:
            return self._verify_test_assertion(assertion)
        if not all((self.owner_email, self.audience, self.issuer, self.jwks_url)):
            raise AuthError("invalid access assertion")
        try:
            header = jwt.get_unverified_header(assertion)
            if header.get("alg") != "RS256" or not isinstance(header.get("kid"), str):
                raise AuthError("invalid access assertion")
            kid = header["kid"]
            key = await self._key_for(kid)
            payload = jwt.decode(
                assertion,
                key=key,
                algorithms=["RS256"],
                audience=self.audience,
                issuer=self.issuer,
                leeway=self.clock_skew_seconds,
                options={"require": ["exp", "nbf", "iat", "iss", "aud", "email"]},
            )
            if float(payload["iat"]) > self.now() + self.clock_skew_seconds:
                raise AuthError("invalid access assertion")
        except Exception as exc:
            if isinstance(exc, AuthError):
                raise
            raise AuthError("invalid access assertion") from exc
        email = str(payload.get("email") or "")
        if email != self.owner_email:
            raise AuthError("invalid access assertion")
        return AccessPrincipal(email=email, role="owner")

    async def _key_for(self, kid: str) -> Any:
        now = self.now()
        if now < self._jwks_expires_at and kid in self._keys:
            return self._keys[kid]
        if now < self._unknown_kids.get(kid, 0):
            raise AuthError("invalid access assertion")
        async with self._refresh_lock:
            now = self.now()
            if now < self._jwks_expires_at and kid in self._keys:
                return self._keys[kid]
            if now < self._unknown_kids.get(kid, 0):
                raise AuthError("invalid access assertion")
            await self._refresh_keys()
            if kid not in self._keys:
                self._unknown_kids[kid] = min(self._jwks_expires_at, self.now() + 30)
                raise AuthError("invalid access assertion")
            self._unknown_kids.pop(kid, None)
            return self._keys[kid]

    async def _refresh_keys(self) -> None:
        try:
            async with httpx.AsyncClient(
                transport=self.transport,
                timeout=self.request_timeout_seconds,
                follow_redirects=False,
            ) as client:
                response = await client.get(self.jwks_url)
            response.raise_for_status()
            payload = response.json()
            raw_keys = payload.get("keys")
            if not isinstance(raw_keys, list):
                raise ValueError
            keys: dict[str, Any] = {}
            for raw in raw_keys:
                if (
                    not isinstance(raw, dict)
                    or raw.get("alg") != "RS256"
                    or raw.get("kty") != "RSA"
                    or raw.get("use") not in (None, "sig")
                    or (
                        raw.get("key_ops") is not None
                        and (
                            not isinstance(raw.get("key_ops"), list)
                            or "verify" not in raw["key_ops"]
                        )
                    )
                    or not isinstance(raw.get("kid"), str)
                    or not raw["kid"]
                    or raw["kid"] in keys
                ):
                    raise ValueError
                keys[raw["kid"]] = jwt.PyJWK.from_dict(raw, algorithm="RS256").key
            if not keys:
                raise ValueError
        except Exception as exc:
            raise AuthError("invalid access assertion") from exc
        self._keys = keys
        self._unknown_kids = {
            kid: expires_at
            for kid, expires_at in self._unknown_kids.items()
            if expires_at > self.now() and kid not in keys
        }
        self._jwks_expires_at = self.now() + self.jwks_ttl_seconds

    def _verify_test_assertion(self, assertion: str) -> AccessPrincipal:
        try:
            payload_b64, sig = assertion.split(".", 1)
            expected = hmac.new(
                self.test_secret.encode("utf-8"),
                payload_b64.encode("ascii"),
                hashlib.sha256,
            ).hexdigest()
            if not hmac.compare_digest(sig, expected):
                raise ValueError
            payload = json.loads(_unb64(payload_b64).decode("utf-8"))
            if (
                payload.get("aud") != self.audience
                or payload.get("iss") != self.issuer
                or float(payload.get("exp") or 0) <= self.now()
                or payload.get("email") != self.owner_email
            ):
                raise ValueError
        except Exception as exc:
            raise AuthError("invalid access assertion") from exc
        return AccessPrincipal(email=self.owner_email, role="owner")


def make_test_access_assertion(*, email: str, audience: str, issuer: str, secret: str, expires_at: float | None = None) -> str:
    payload = {"email": email, "aud": audience, "iss": issuer, "exp": expires_at or (time.time() + 3600)}
    payload_b64 = _b64(json.dumps(payload, sort_keys=True).encode("utf-8"))
    sig = hmac.new(secret.encode("utf-8"), payload_b64.encode("ascii"), hashlib.sha256).hexdigest()
    return f"{payload_b64}.{sig}"
