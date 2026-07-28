from __future__ import annotations

import re

import pytest

from traffic_rag.auth.demo_identity import (
    DemoIdentityError,
    DemoIpIdentityResolver,
)


SECRET = "identity-secret-that-is-at-least-32-bytes"


def _resolve(
    resolver: DemoIpIdentityResolver,
    *,
    ip: str,
    cookie: str | None = None,
    peer: str = "127.0.0.1",
):
    return resolver.resolve(
        peer_host=peer,
        cf_connecting_ip=ip,
        device_cookie=cookie,
    )


def test_identity_is_stable_for_same_network_and_device() -> None:
    resolver = DemoIpIdentityResolver(secret=SECRET)
    first = _resolve(resolver, ip="203.0.113.9")
    second = _resolve(
        resolver,
        ip="203.0.113.9",
        cookie=first.device_cookie_value,
    )

    assert first.device_cookie_was_issued is True
    assert second.device_cookie_was_issued is False
    assert re.fullmatch(r"[A-Za-z0-9_-]{43}", first.device_cookie_value)
    assert first.owner_hash == second.owner_hash
    assert first.abuse_key == second.abuse_key


def test_identity_separates_devices_but_shares_network_abuse_key() -> None:
    resolver = DemoIpIdentityResolver(secret=SECRET)
    first = _resolve(resolver, ip="203.0.113.9")
    second = _resolve(resolver, ip="203.0.113.9")

    assert first.owner_hash != second.owner_hash
    assert first.abuse_key == second.abuse_key


def test_identity_changes_owner_and_abuse_key_on_network_change() -> None:
    resolver = DemoIpIdentityResolver(secret=SECRET)
    first = _resolve(resolver, ip="203.0.113.9")
    second = _resolve(
        resolver,
        ip="203.0.113.10",
        cookie=first.device_cookie_value,
    )

    assert first.owner_hash != second.owner_hash
    assert first.abuse_key != second.abuse_key


def test_ipv4_mapped_ipv6_matches_ipv4_and_ipv6_uses_64_prefix() -> None:
    resolver = DemoIpIdentityResolver(secret=SECRET)
    ipv4 = _resolve(resolver, ip="203.0.113.9")
    mapped = _resolve(
        resolver,
        ip="::ffff:203.0.113.9",
        cookie=ipv4.device_cookie_value,
    )
    ipv6_a = _resolve(resolver, ip="2001:db8:abcd:12::1")
    ipv6_b = _resolve(
        resolver,
        ip="2001:db8:abcd:12:ffff::99",
        cookie=ipv6_a.device_cookie_value,
    )

    assert mapped.owner_hash == ipv4.owner_hash
    assert mapped.abuse_key == ipv4.abuse_key
    assert ipv6_b.owner_hash == ipv6_a.owner_hash
    assert ipv6_b.abuse_key == ipv6_a.abuse_key


@pytest.mark.parametrize(
    "cookie",
    [
        "short",
        "x" * 42,
        "x" * 44,
        "!" * 43,
        "é" * 43,
    ],
)
def test_invalid_or_oversize_device_cookie_is_rotated(cookie: str) -> None:
    resolver = DemoIpIdentityResolver(secret=SECRET)

    identity = _resolve(resolver, ip="203.0.113.9", cookie=cookie)

    assert identity.device_cookie_was_issued is True
    assert identity.device_cookie_value != cookie
    assert re.fullmatch(r"[A-Za-z0-9_-]{43}", identity.device_cookie_value)


@pytest.mark.parametrize(
    ("peer", "header"),
    [
        ("198.51.100.4", "203.0.113.9"),
        ("127.0.0.1", "not-an-ip"),
        ("127.0.0.1", "203.0.113.9, 198.51.100.4"),
        (None, "203.0.113.9"),
    ],
)
def test_identity_rejects_untrusted_or_malformed_cloudflare_ip(
    peer: str | None,
    header: str,
) -> None:
    resolver = DemoIpIdentityResolver(secret=SECRET)

    with pytest.raises(DemoIdentityError, match="trusted Cloudflare"):
        resolver.resolve(
            peer_host=peer,
            cf_connecting_ip=header,
            device_cookie=None,
        )


def test_identity_does_not_expose_raw_ip_or_device_in_repr() -> None:
    resolver = DemoIpIdentityResolver(secret=SECRET)
    identity = _resolve(resolver, ip="203.0.113.9")

    rendered = repr(identity)
    assert "203.0.113.9" not in rendered
    assert identity.device_cookie_value not in rendered
    assert SECRET not in rendered


def test_identity_rejects_short_secret_and_non_64_prefix() -> None:
    with pytest.raises(DemoIdentityError, match="32 bytes"):
        DemoIpIdentityResolver(secret="short")
    with pytest.raises(DemoIdentityError, match="/64"):
        DemoIpIdentityResolver(secret=SECRET, ipv6_prefix_length=56)
