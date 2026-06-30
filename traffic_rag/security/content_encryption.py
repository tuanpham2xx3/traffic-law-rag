"""Versioned AES-256-GCM envelope encryption for persisted chat content."""

from __future__ import annotations

import base64
import os

from cryptography.hazmat.primitives.ciphers.aead import AESGCM


class ContentCipher:
    def __init__(self, *, key: bytes, key_version: int) -> None:
        if len(key) != 32:
            raise ValueError("chat encryption key must contain exactly 32 bytes")
        if key_version < 1:
            raise ValueError("chat encryption key version must be positive")
        self._cipher = AESGCM(key)
        self.key_version = key_version

    @classmethod
    def from_base64(cls, value: str, *, key_version: int) -> "ContentCipher":
        try:
            key = base64.b64decode(value, validate=True)
        except (ValueError, TypeError) as exc:
            raise ValueError("chat encryption key must be valid base64") from exc
        return cls(key=key, key_version=key_version)

    def encrypt(self, plaintext: str, *, aad: str) -> str:
        if not plaintext or not aad:
            raise ValueError("content and authenticated context are required")
        nonce = os.urandom(12)
        ciphertext = self._cipher.encrypt(nonce, plaintext.encode("utf-8"), aad.encode("utf-8"))
        return f"v{self.key_version}.{_encode(nonce)}.{_encode(ciphertext)}"

    def decrypt(self, envelope: str, *, aad: str) -> str:
        try:
            version, nonce, ciphertext = envelope.split(".", 2)
            if version != f"v{self.key_version}":
                raise ValueError
            plaintext = self._cipher.decrypt(
                _decode(nonce),
                _decode(ciphertext),
                aad.encode("utf-8"),
            )
            return plaintext.decode("utf-8")
        except Exception as exc:
            raise ValueError("chat content could not be decrypted") from exc


def _encode(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).decode("ascii").rstrip("=")


def _decode(value: str) -> bytes:
    return base64.urlsafe_b64decode(value + ("=" * (-len(value) % 4)))
