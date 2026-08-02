import asyncio
import json
import time

import httpx
import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from traffic_rag.auth.security import AccessVerifier, AuthError, SupabaseJWTVerifier


OWNER = "owner@example.com"
AUDIENCE = "access-audience"
ISSUER = "https://example.cloudflareaccess.com"
JWKS_URL = f"{ISSUER}/cdn-cgi/access/certs"


def _key_pair(kid: str) -> tuple[rsa.RSAPrivateKey, dict]:
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    jwk = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(private_key.public_key()))
    jwk.update({"kid": kid, "alg": "RS256", "use": "sig"})
    return private_key, jwk


def _claims(now: int, **overrides) -> dict:
    claims = {
        "email": OWNER,
        "aud": AUDIENCE,
        "iss": ISSUER,
        "iat": now,
        "nbf": now - 1,
        "exp": now + 300,
    }
    claims.update(overrides)
    return claims


def _token(private_key, kid: str, now: int, **claims) -> str:
    return jwt.encode(
        _claims(now, **claims),
        private_key,
        algorithm="RS256",
        headers={"kid": kid},
    )


def _transport(responses: list[dict]):
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        payload = responses[min(len(calls) - 1, len(responses) - 1)]
        return httpx.Response(200, json=payload)

    return httpx.MockTransport(handler), calls


def _verifier(transport, *, now=None, ttl=300) -> AccessVerifier:
    return AccessVerifier(
        owner_email=OWNER,
        audience=AUDIENCE,
        issuer=ISSUER,
        jwks_url=JWKS_URL,
        jwks_ttl_seconds=ttl,
        clock_skew_seconds=0,
        transport=transport,
        now=now or time.time,
    )


def _supabase_claims(now: int, **overrides) -> dict:
    claims = {
        "sub": "00000000-0000-0000-0000-000000000001",
        "aud": "authenticated",
        "iss": "https://example.supabase.co/auth/v1",
        "iat": now,
        "exp": now + 300,
        "role": "authenticated",
    }
    claims.update(overrides)
    return claims


def _supabase_verifier(transport, *, now=None) -> SupabaseJWTVerifier:
    return SupabaseJWTVerifier(
        issuer="https://example.supabase.co/auth/v1",
        audience="authenticated",
        jwks_url="https://example.supabase.co/auth/v1/.well-known/jwks.json",
        clock_skew_seconds=0,
        transport=transport,
        now=now or time.time,
    )


def test_valid_rs256_assertion_returns_owner_principal():
    now = int(time.time())
    private_key, jwk = _key_pair("current")
    transport, calls = _transport([{"keys": [jwk]}])

    principal = asyncio.run(_verifier(transport).verify(_token(private_key, "current", now)))

    assert principal.email == OWNER
    assert principal.role == "owner"
    assert len(calls) == 1


def test_supabase_user_jwt_accepts_tokens_without_nbf():
    now = int(time.time())
    private_key, jwk = _key_pair("supabase")
    transport, calls = _transport([{"keys": [jwk]}])
    assertion = jwt.encode(
        _supabase_claims(now),
        private_key,
        algorithm="RS256",
        headers={"kid": "supabase"},
    )

    principal = asyncio.run(_supabase_verifier(transport).verify(f"Bearer {assertion}"))

    assert principal.user_id == "00000000-0000-0000-0000-000000000001"
    assert principal.role == "authenticated"
    assert len(calls) == 1


@pytest.mark.parametrize(
    "override",
    [
        {"email": "someone-else@example.com"},
        {"aud": "wrong-audience"},
        {"iss": "https://wrong.example.com"},
        {"exp": 1},
        {"nbf": int(time.time()) + 300},
    ],
    ids=["wrong-owner", "wrong-audience", "wrong-issuer", "expired", "future-nbf"],
)
def test_rejects_invalid_claims(override):
    now = int(time.time())
    private_key, jwk = _key_pair("current")
    transport, _ = _transport([{"keys": [jwk]}])
    assertion = _token(private_key, "current", now, **override)

    with pytest.raises(AuthError, match="invalid access assertion"):
        asyncio.run(_verifier(transport).verify(assertion))


def test_rejects_future_iat():
    now = int(time.time())
    private_key, jwk = _key_pair("current")
    transport, _ = _transport([{"keys": [jwk]}])

    with pytest.raises(AuthError, match="invalid access assertion"):
        asyncio.run(
            _verifier(transport, now=lambda: now).verify(
                _token(private_key, "current", now, iat=now + 60)
            )
        )


def test_rejects_wrong_algorithm_missing_kid_and_bad_signature():
    now = int(time.time())
    private_key, jwk = _key_pair("current")
    other_key, _ = _key_pair("other")
    transport, _ = _transport([{"keys": [jwk]}])
    verifier = _verifier(transport)
    assertions = [
        jwt.encode(
            _claims(now),
            "shared-secret-that-is-at-least-32-bytes",
            algorithm="HS256",
            headers={"kid": "current"},
        ),
        jwt.encode(_claims(now), private_key, algorithm="RS256"),
        _token(other_key, "current", now),
    ]

    for assertion in assertions:
        with pytest.raises(AuthError, match="invalid access assertion"):
            asyncio.run(verifier.verify(assertion))


def test_caches_jwks_until_ttl_expires():
    wall_now = int(time.time())
    clock = [float(wall_now)]
    private_key, jwk = _key_pair("current")
    transport, calls = _transport([{"keys": [jwk]}])
    verifier = _verifier(transport, now=lambda: clock[0], ttl=60)
    assertion = _token(private_key, "current", wall_now)

    asyncio.run(verifier.verify(assertion))
    clock[0] += 30
    asyncio.run(verifier.verify(assertion))
    assert len(calls) == 1

    clock[0] += 31
    asyncio.run(verifier.verify(assertion))
    assert len(calls) == 2


def test_unknown_kid_forces_refresh_and_accepts_rotated_key():
    now = int(time.time())
    old_private, old_jwk = _key_pair("old")
    new_private, new_jwk = _key_pair("new")
    transport, calls = _transport([{"keys": [old_jwk]}, {"keys": [old_jwk, new_jwk]}])
    verifier = _verifier(transport)

    asyncio.run(verifier.verify(_token(old_private, "old", now)))
    principal = asyncio.run(verifier.verify(_token(new_private, "new", now)))

    assert principal.email == OWNER
    assert len(calls) == 2


def test_unknown_kid_is_rejected_after_one_refresh():
    now = int(time.time())
    known_private, known_jwk = _key_pair("known")
    unknown_private, _ = _key_pair("unknown")
    transport, calls = _transport([{"keys": [known_jwk]}])
    verifier = _verifier(transport)

    asyncio.run(verifier.verify(_token(known_private, "known", now)))
    with pytest.raises(AuthError, match="invalid access assertion"):
        asyncio.run(verifier.verify(_token(unknown_private, "unknown", now)))

    assert len(calls) == 2


def test_repeated_unknown_kid_is_negative_cached():
    now = int(time.time())
    known_private, known_jwk = _key_pair("known")
    unknown_private, _ = _key_pair("unknown")
    transport, calls = _transport([{"keys": [known_jwk]}])
    verifier = _verifier(transport)

    asyncio.run(verifier.verify(_token(known_private, "known", now)))
    for _ in range(3):
        with pytest.raises(AuthError, match="invalid access assertion"):
            asyncio.run(verifier.verify(_token(unknown_private, "unknown", now)))

    assert len(calls) == 2


def test_jwks_outage_uses_only_unexpired_cached_known_key():
    wall_now = int(time.time())
    clock = [float(wall_now)]
    private_key, jwk = _key_pair("current")
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        if calls == 1:
            return httpx.Response(200, json={"keys": [jwk]})
        raise httpx.ConnectError("jwks unavailable", request=request)

    verifier = _verifier(httpx.MockTransport(handler), now=lambda: clock[0], ttl=60)
    assertion = _token(private_key, "current", wall_now)
    asyncio.run(verifier.verify(assertion))
    clock[0] += 30
    asyncio.run(verifier.verify(assertion))
    assert calls == 1

    clock[0] += 31
    with pytest.raises(AuthError, match="invalid access assertion"):
        asyncio.run(verifier.verify(assertion))
    assert calls == 2


@pytest.mark.parametrize(
    "payload_factory",
    [
        lambda jwk: {},
        lambda jwk: {"keys": "not-a-list"},
        lambda jwk: {"keys": []},
        lambda jwk: {"keys": ["not-an-object"]},
        lambda jwk: {"keys": [{**jwk, "alg": "HS256"}]},
        lambda jwk: {"keys": [{**jwk, "kty": "EC"}]},
        lambda jwk: {"keys": [jwk, dict(jwk)]},
    ],
    ids=[
        "missing-keys",
        "keys-not-list",
        "empty",
        "non-object-key",
        "wrong-alg",
        "wrong-kty",
        "duplicate-kid",
    ],
)
def test_rejects_malformed_or_duplicate_jwks(payload_factory):
    now = int(time.time())
    private_key, jwk = _key_pair("current")
    transport, _ = _transport([payload_factory(jwk)])

    with pytest.raises(AuthError, match="invalid access assertion"):
        asyncio.run(_verifier(transport).verify(_token(private_key, "current", now)))
