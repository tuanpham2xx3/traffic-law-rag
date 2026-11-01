"""Hash-pinned artifact registry for the question-controller migration."""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any


SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
ALLOWED_STATUS = {
    "CURRENT",
    "IMMUTABLE_PARENT",
    "HISTORICAL",
    "INVALIDATED_DO_NOT_USE",
    "DERIVATIVE",
}


class RegistryError(ValueError):
    """An artifact registry violates its fail-closed contract."""


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build_registry(entries: list[dict[str, Any]], *, root: Path) -> dict[str, Any]:
    """Pin artifacts and reject ambiguous active-controller state.

    ``root`` is used only to resolve paths. It is deliberately not serialized,
    so identical input bytes produce the same registry in another checkout.
    """
    normalized: list[dict[str, Any]] = []
    current_controllers = 0
    seen_paths: set[str] = set()
    for source in entries:
        row = dict(source)
        artifact_path = row.get("artifact_path")
        role = row.get("role")
        status = row.get("status")
        if not isinstance(artifact_path, str) or not artifact_path.strip():
            raise RegistryError("artifact_path_missing")
        if Path(artifact_path).is_absolute():
            raise RegistryError("artifact_path_must_be_relative")
        normalized_path = Path(artifact_path).as_posix()
        if normalized_path in seen_paths:
            raise RegistryError(f"duplicate_artifact_path:{normalized_path}")
        seen_paths.add(normalized_path)
        if not isinstance(role, str) or not role.strip():
            raise RegistryError("artifact_role_missing")
        if status not in ALLOWED_STATUS:
            raise RegistryError(f"artifact_status_invalid:{status}")
        if role == "controller" and status == "CURRENT":
            current_controllers += 1

        path = root / Path(normalized_path)
        if not path.is_file():
            raise RegistryError(f"artifact_missing:{normalized_path}")
        actual_hash = _sha256(path)
        expected_hash = row.get("artifact_sha256")
        if expected_hash is not None and expected_hash != actual_hash:
            raise RegistryError(f"artifact_hash_mismatch:{normalized_path}")
        if not SHA256_RE.fullmatch(actual_hash):  # defensive format check
            raise RegistryError(f"artifact_hash_invalid:{normalized_path}")
        row["artifact_path"] = normalized_path
        row["artifact_sha256"] = actual_hash
        normalized.append(row)

    if current_controllers > 1:
        raise RegistryError("multiple_current_controllers")
    return {
        "schema": "question-controller-artifact-registry-v1",
        "entries": normalized,
        "current_controller_count": current_controllers,
        "provider_calls": 0,
    }


def current_metric_rows(registry: dict[str, Any]) -> list[dict[str, Any]]:
    """Return rows only from the one explicitly current controller artifact."""
    entries = registry.get("entries")
    if not isinstance(entries, list):
        raise RegistryError("registry_entries_invalid")
    rows = [
        row for row in entries
        if isinstance(row, dict)
        and row.get("role") == "controller"
        and row.get("status") == "CURRENT"
    ]
    if len(rows) > 1:
        raise RegistryError("multiple_current_controllers")
    return rows


def verify_registry(path: Path, *, root: Path | None = None) -> dict[str, Any]:
    """Read-only verification; return all hash/status failures without repair."""
    registry = json.loads(path.read_text(encoding="utf-8"))
    base = root if root is not None else path.parent
    issues: list[str] = []
    entries = registry.get("entries")
    if not isinstance(entries, list):
        return {"verified": False, "issues": ["registry_entries_invalid"]}
    current_controllers = 0
    seen_paths: set[str] = set()
    for row in entries:
        if not isinstance(row, dict):
            issues.append("registry_entry_invalid")
            continue
        p = row.get("artifact_path")
        status = row.get("status")
        if row.get("role") == "controller" and status == "CURRENT":
            current_controllers += 1
        if status not in ALLOWED_STATUS:
            issues.append(f"artifact_status_invalid:{p}")
        if not isinstance(p, str) or Path(p).is_absolute():
            issues.append(f"artifact_path_invalid:{p}")
            continue
        normalized = Path(p).as_posix()
        if normalized in seen_paths:
            issues.append(f"duplicate_artifact_path:{normalized}")
        seen_paths.add(normalized)
        candidate = base / Path(normalized)
        if not candidate.is_file():
            issues.append(f"artifact_missing:{normalized}")
            continue
        if _sha256(candidate) != row.get("artifact_sha256"):
            issues.append(f"artifact_hash_mismatch:{normalized}")
    if current_controllers > 1:
        issues.append("multiple_current_controllers")
    return {
        "verified": not issues,
        "issues": sorted(set(issues)),
        "current_controller_count": current_controllers,
    }
