"""Shared, sanitised helpers for RF14.6 evidence gates."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Mapping

from traffic_rag.runtime.rf13_observation import read_json, write_json


BASE_DIR = Path("data/laws/eval/rf14/rf14.6")
SENSITIVE_TOKENS = ("raw_secret", "secret_value", "password_value", "token_value", "api_key_value", "authorization", "plaintext", "decrypted")
FINGERPRINT_FIELDS = {
    "old_credential_fingerprint_hash",
    "new_credential_fingerprint_hash",
    "sandbox_env_fingerprint",
    # A numeric outcome metric; it never contains secret material.
    "raw_secret_leak_count",
}


def sensitive_fields(value: Any, path: str = "$") -> list[str]:
    findings: list[str] = []
    if isinstance(value, Mapping):
        for key, nested in value.items():
            lowered = str(key).casefold()
            if key not in FINGERPRINT_FIELDS and any(token in lowered for token in SENSITIVE_TOKENS):
                findings.append(f"{path}.{key}")
            findings.extend(sensitive_fields(nested, f"{path}.{key}"))
    elif isinstance(value, list):
        for index, nested in enumerate(value):
            findings.extend(sensitive_fields(nested, f"{path}[{index}]"))
    return findings


def load(path: Path) -> dict[str, Any]:
    payload = read_json(path)
    return dict(payload) if isinstance(payload, Mapping) else {}


def save(path: Path, payload: Mapping[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    write_json(path, dict(payload))


def write_decision(path: Path, title: str, report: Mapping[str, Any]) -> None:
    save(path.with_suffix(".json"), report)
    path.with_suffix(".md").write_text(
        f"# {title}\n\nDecision: `{report['decision']}`\n\n" + "\n".join(f"- {item}" for item in report.get("reasons", [])) + "\n",
        encoding="utf-8",
    )


def is_pass(report: Mapping[str, Any], decision: str) -> bool:
    return report.get("decision") == decision and not report.get("hard_failures")
