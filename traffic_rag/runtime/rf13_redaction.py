"""RF13 artifact redaction and privacy checks."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Iterable, Mapping


HEX_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
SECRET_PATTERNS = (
    re.compile(r"AIza[0-9A-Za-z_-]{8,}"),
    re.compile(r"\bsk-[0-9A-Za-z_-]{16,}"),
    re.compile(r"-----BEGIN [A-Z ]+PRIVATE KEY-----"),
    re.compile(r"\bBearer\s+[0-9A-Za-z._-]{12,}", re.IGNORECASE),
)
FORBIDDEN_KEYS = {
    "access_token",
    "answer",
    "answer_text",
    "authorization",
    "content",
    "cookie",
    "decrypted_message",
    "full_answer",
    "ip",
    "ip_address",
    "memory_text",
    "message",
    "messages",
    "provider_payload",
    "query",
    "raw_answer",
    "raw_decrypted_message",
    "raw_memory_text",
    "raw_provider_payload",
    "raw_query",
    "refresh_token",
    "user_id",
}


def is_sha256(value: Any) -> bool:
    return isinstance(value, str) and HEX_SHA256_RE.fullmatch(value.strip().casefold()) is not None


def secret_hits(text: str) -> list[str]:
    hits = []
    for pattern in SECRET_PATTERNS:
        if pattern.search(text):
            hits.append("secret_pattern")
    return sorted(set(hits))


def scan_payload(payload: Any, *, path: str = "$") -> list[dict[str, str]]:
    failures: list[dict[str, str]] = []
    if isinstance(payload, Mapping):
        for key, value in payload.items():
            key_text = str(key)
            child = f"{path}.{key_text}"
            if key_text.casefold() in FORBIDDEN_KEYS:
                failures.append({"path": child, "reason": "forbidden_key", "key": key_text})
            failures.extend(scan_payload(value, path=child))
    elif isinstance(payload, list):
        for index, value in enumerate(payload):
            failures.extend(scan_payload(value, path=f"{path}[{index}]"))
    elif isinstance(payload, str):
        for reason in secret_hits(payload):
            failures.append({"path": path, "reason": reason, "key": ""})
    return failures


def scan_artifacts(paths: Iterable[Path]) -> dict[str, Any]:
    failures: list[dict[str, str]] = []
    scanned_files = 0
    for root in paths:
        if not root.exists():
            continue
        files = [root] if root.is_file() else [path for path in root.rglob("*") if path.is_file()]
        for path in files:
            scanned_files += 1
            text = path.read_text(encoding="utf-8")
            for reason in secret_hits(text):
                failures.append({"file": str(path), "path": "", "reason": reason, "key": ""})
            if path.suffix.casefold() == ".json":
                try:
                    failures.extend({"file": str(path), **item} for item in scan_payload(json.loads(text)))
                except json.JSONDecodeError:
                    continue
            elif path.suffix.casefold() == ".jsonl":
                for line_no, line in enumerate(text.splitlines(), start=1):
                    if not line.strip():
                        continue
                    try:
                        failures.extend(
                            {"file": str(path), **item}
                            for item in scan_payload(json.loads(line), path=f"$[{line_no}]")
                        )
                    except json.JSONDecodeError:
                        continue
    return {"passed": not failures, "scanned_files": scanned_files, "failures": failures}
