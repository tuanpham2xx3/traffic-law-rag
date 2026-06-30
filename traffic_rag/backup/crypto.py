from __future__ import annotations

import base64
import gzip
import os
from pathlib import Path

from cryptography.hazmat.primitives.ciphers.aead import AESGCM


KEY_VERSION = "aes256gcm-v1"
NONCE_SIZE = 12


def decode_backup_key(value: str) -> bytes:
    raw = value.strip()
    if not raw:
        raise ValueError("backup encryption key is required")
    try:
        key = base64.b64decode(raw, validate=True)
    except Exception as exc:
        raise ValueError("backup encryption key must be base64") from exc
    if len(key) != 32:
        raise ValueError("backup encryption key must decode to 32 bytes")
    return key


def compress_and_encrypt_file(source: Path, target: Path, *, key: bytes, aad: bytes) -> None:
    plaintext = source.read_bytes()
    compressed = gzip.compress(plaintext, compresslevel=9, mtime=0)
    nonce = os.urandom(NONCE_SIZE)
    encrypted = AESGCM(key).encrypt(nonce, compressed, aad)
    target.write_bytes(KEY_VERSION.encode("ascii") + b"\n" + nonce + encrypted)


def decrypt_and_decompress_file(source: Path, target: Path, *, key: bytes, aad: bytes) -> None:
    payload = source.read_bytes()
    prefix, rest = payload.split(b"\n", 1)
    if prefix.decode("ascii") != KEY_VERSION:
        raise ValueError("unsupported backup encryption version")
    nonce, encrypted = rest[:NONCE_SIZE], rest[NONCE_SIZE:]
    compressed = AESGCM(key).decrypt(nonce, encrypted, aad)
    target.write_bytes(gzip.decompress(compressed))
