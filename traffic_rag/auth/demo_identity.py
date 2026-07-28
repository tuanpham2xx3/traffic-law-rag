"""Privacy-preserving anonymous identity for the public demo."""

from __future__ import annotations

import base64
import hashlib
import hmac
import ipaddress
import re
import secrets
from dataclasses import dataclass, field

from traffic_rag.auth.security import trusted_cloudflare_client_ip
from traffic_rag.config import DemoIdentityMode


DEVICE_TOKEN_RE = re.compile(r"^[A-Za-z0-9_-]{43}$")


class DemoIdentityError(PermissionError):
    """Raised when a trusted public-demo identity cannot be derived."""


@dataclass(frozen=True)
class DemoIdentity:
    owner_hash: str = field(repr=False)
    abuse_key: str = field(repr=False)
    device_cookie_value: str = field(repr=False)
    device_cookie_was_issued: bool


def _token_bytes(value: str) -> bytes:
    if not DEVICE_TOKEN_RE.fullmatch(value):
        raise ValueError
    decoded = base64.urlsafe_b64decode(value + "=")
    if len(decoded) != 32:
        raise ValueError
    return decoded


def _new_device_token() -> str:
    return base64.urlsafe_b64encode(secrets.token_bytes(32)).decode("ascii").rstrip("=")


def _normalized_network(value: str, *, ipv6_prefix_length: int) -> str:
    address = ipaddress.ip_address(value)
    if isinstance(address, ipaddress.IPv6Address) and address.ipv4_mapped is not None:
        address = address.ipv4_mapped
    if isinstance(address, ipaddress.IPv4Address):
        return str(ipaddress.ip_network(f"{address}/32", strict=False))
    return str(ipaddress.ip_network(f"{address}/{ipv6_prefix_length}", strict=False))


class DemoIpIdentityResolver:
    def __init__(
        self,
        *,
        secret: str,
        mode: DemoIdentityMode = DemoIdentityMode.IP_PLUS_COOKIE,
        ipv6_prefix_length: int = 64,
    ) -> None:
        if len(secret.encode("utf-8")) < 32:
            raise DemoIdentityError("demo identity secret must be at least 32 bytes")
        if ipv6_prefix_length != 64:
            raise DemoIdentityError("demo IPv6 identity prefix must be /64")
        self.secret = secret.encode("utf-8")
        self.mode = DemoIdentityMode(mode)
        self.ipv6_prefix_length = ipv6_prefix_length

    def resolve(
        self,
        *,
        peer_host: str | None,
        cf_connecting_ip: str | None,
        device_cookie: str | None,
    ) -> DemoIdentity:
        client_ip = trusted_cloudflare_client_ip(
            peer_host=peer_host,
            header_value=cf_connecting_ip,
        )
        if client_ip is None:
            raise DemoIdentityError("trusted Cloudflare client identity required")
        network = _normalized_network(
            client_ip,
            ipv6_prefix_length=self.ipv6_prefix_length,
        )

        issued = False
        device_token = device_cookie or ""
        if self.mode == DemoIdentityMode.IP_PLUS_COOKIE:
            try:
                _token_bytes(device_token)
            except (TypeError, ValueError):
                device_token = _new_device_token()
                issued = True
            owner_material = f"traffic-rag-demo-owner:v1|{network}|{device_token}"
        else:
            device_token = ""
            owner_material = f"traffic-rag-demo-owner:v1|{network}"

        abuse_material = f"traffic-rag-demo-abuse:v1|{network}"
        return DemoIdentity(
            owner_hash=hmac.new(
                self.secret,
                owner_material.encode("utf-8"),
                hashlib.sha256,
            ).hexdigest(),
            abuse_key=hmac.new(
                self.secret,
                abuse_material.encode("utf-8"),
                hashlib.sha256,
            ).hexdigest(),
            device_cookie_value=device_token,
            device_cookie_was_issued=issued,
        )
