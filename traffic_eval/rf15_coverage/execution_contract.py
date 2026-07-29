"""Reviewed execution-contract validation for RF15 v2 fixtures.

The v2 query fixture is intentionally separate from its reviewed contract.
This prevents the runtime's current behaviour from silently becoming the
oracle, and lets direct/bypass routes be evaluated without fake RF15 leaves.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any


EXECUTION_MODES = frozenset({
    "rf15_single_leaf",
    "rf15_multi_leaf",
    "root_policy",
    "bypass_direct",
    "ordinary_direct",
})
CONTRACT_VERSION = "rf15-v2-contract-v1"
FIXTURE_REQUIRED_FIELDS = frozenset({
    "id", "category", "query", "expected_outcome", "expected_plan",
    "expected_leaf_rules", "expected_source_verdict", "expected_policy_reason",
    "source_basis", "notes",
})
CONTRACT_REQUIRED_FIELDS = frozenset({
    "id", "contract_version", "mode", "route_contract", "evidence_contract",
    "outcome_contract", "source_basis",
})


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def canonical_lf_bytes(path: Path) -> bytes:
    """Return text artifact bytes with platform line endings normalized.

    RF15 reviewed fixtures are text contracts.  Their release identity must
    not change merely because Git or a review tool materialized CRLF on
    Windows.  This deliberately does not trim whitespace or reserialize JSON:
    every semantic byte except the line-ending representation remains pinned.
    """
    return path.read_bytes().replace(b"\r\n", b"\n").replace(b"\r", b"\n")


def sha256_canonical_text_file(path: Path) -> str:
    return hashlib.sha256(canonical_lf_bytes(path)).hexdigest()


def build_canonical_text_tree(
    root: Path,
    relative_paths: list[str] | tuple[str, ...],
) -> dict[str, Any]:
    """Build a deterministic path-and-content identity for text artifacts.

    The legacy corpus manifest contains hashes produced from a mixture of
    CRLF and LF checkouts.  A release gate therefore cannot use those raw
    hashes as a portable content assertion.  This tree pins the actual files
    using normalized LF bytes and normalized relative paths, while rejecting
    duplicates and paths that escape the declared root.
    """
    resolved_root = root.resolve()
    normalized_paths: list[str] = []
    for value in relative_paths:
        if not isinstance(value, str) or not value.strip():
            raise ValueError("canonical text tree paths must be nonempty strings")
        normalized = Path(value.replace("\\", "/"))
        if normalized.is_absolute() or ".." in normalized.parts:
            raise ValueError(f"canonical text tree path escapes root: {value}")
        posix = normalized.as_posix()
        if posix in normalized_paths:
            raise ValueError(f"canonical text tree contains duplicate path: {posix}")
        normalized_paths.append(posix)

    files: list[dict[str, Any]] = []
    for relative in sorted(normalized_paths):
        path = (resolved_root / Path(relative)).resolve()
        try:
            path.relative_to(resolved_root)
        except ValueError as exc:
            raise ValueError(f"canonical text tree path escapes root: {relative}") from exc
        if not path.is_file():
            raise FileNotFoundError(path)
        content = canonical_lf_bytes(path)
        files.append(
            {
                "path": relative,
                "sha256": hashlib.sha256(content).hexdigest(),
                "size_bytes": len(content),
            }
        )

    preimage = json.dumps(
        {
            "hash_mode": "canonical_lf_path_sha256_v1",
            "files": files,
        },
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return {
        "hash_mode": "canonical_lf_path_sha256_v1",
        "sha256": hashlib.sha256(preimage).hexdigest(),
        "files": files,
    }


def write_text_lf(path: Path, value: str) -> None:
    """Write deterministic UTF-8/LF bytes on every supported platform."""
    path.write_bytes(value.replace("\r\n", "\n").replace("\r", "\n").encode("utf-8"))


def load_jsonl(path: Path) -> tuple[dict[str, Any], ...]:
    rows: list[dict[str, Any]] = []
    ids: set[str] = set()
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        row = json.loads(line)
        if not isinstance(row, dict) or not isinstance(row.get("id"), str) or not row["id"].strip():
            raise ValueError(f"{path}: invalid row/id at line {number}")
        if row["id"] in ids:
            raise ValueError(f"{path}: duplicate id {row['id']}")
        ids.add(row["id"])
        rows.append(row)
    return tuple(rows)


def _list_of_strings(value: Any) -> bool:
    return isinstance(value, list) and all(isinstance(item, str) and item for item in value)


def validate_fixture_rows(rows: tuple[dict[str, Any], ...]) -> list[str]:
    errors: list[str] = []
    for row in rows:
        missing = FIXTURE_REQUIRED_FIELDS - set(row)
        if missing:
            errors.append(f"{row['id']}:missing_fixture_fields:{','.join(sorted(missing))}")
            continue
        source = row.get("source_basis")
        if not isinstance(source, dict) or not _list_of_strings(source.get("document_ids")) or not _list_of_strings(source.get("chunk_ids")):
            errors.append(f"{row['id']}:invalid_source_basis")
        if not isinstance(row.get("expected_plan"), dict) or not isinstance(row.get("expected_leaf_rules"), list):
            errors.append(f"{row['id']}:invalid_legacy_expectation_shape")
    return errors


def validate_contract_rows(
    fixture_rows: tuple[dict[str, Any], ...], contract_rows: tuple[dict[str, Any], ...]
) -> list[str]:
    """Validate reviewed contracts without interpreting provider output.

    The linter deliberately checks IDs, route mode, source basis and the
    mode-specific minimum fields. Runtime/Lab assertions consume this schema
    later; a contract row cannot be inferred from an observed answer.
    """
    errors = validate_fixture_rows(fixture_rows)
    fixtures = {str(row["id"]): row for row in fixture_rows}
    contracts = {str(row["id"]): row for row in contract_rows}
    for case_id in sorted(set(fixtures) - set(contracts)):
        errors.append(f"{case_id}:missing_execution_contract")
    for case_id in sorted(set(contracts) - set(fixtures)):
        errors.append(f"{case_id}:contract_id_not_in_fixture")
    for case_id in sorted(set(fixtures) & set(contracts)):
        fixture, contract = fixtures[case_id], contracts[case_id]
        missing = CONTRACT_REQUIRED_FIELDS - set(contract)
        if missing:
            errors.append(f"{case_id}:missing_contract_fields:{','.join(sorted(missing))}")
            continue
        if contract.get("contract_version") != CONTRACT_VERSION:
            errors.append(f"{case_id}:unsupported_contract_version")
        mode = contract.get("mode")
        if mode not in EXECUTION_MODES:
            errors.append(f"{case_id}:invalid_execution_mode")
            continue
        route = contract.get("route_contract")
        evidence = contract.get("evidence_contract")
        outcome = contract.get("outcome_contract")
        basis = contract.get("source_basis")
        if not all(isinstance(value, dict) for value in (route, evidence, outcome, basis)):
            errors.append(f"{case_id}:invalid_contract_object")
            continue
        if outcome.get("expected_outcome") != fixture.get("expected_outcome"):
            errors.append(f"{case_id}:outcome_contract_disagrees_with_fixture")
        if not isinstance(basis.get("reviewer"), str) or not basis["reviewer"].strip() or not isinstance(basis.get("review_ref"), str) or not basis["review_ref"].strip():
            errors.append(f"{case_id}:missing_review_source")
        citations = evidence.get("citation_ids", [])
        if citations and not _list_of_strings(citations):
            errors.append(f"{case_id}:invalid_contract_citations")
        elif not set(citations).issubset(set(fixture["source_basis"]["chunk_ids"])):
            errors.append(f"{case_id}:contract_citation_outside_fixture_source_basis")
        if mode in {"rf15_single_leaf", "rf15_multi_leaf"}:
            occurrences = route.get("required_action_occurrences")
            profiles = evidence.get("profile_ids")
            if not isinstance(occurrences, list) or not occurrences or not _list_of_strings(profiles):
                errors.append(f"{case_id}:missing_leaf_contract_requirements")
        elif mode == "root_policy":
            if not isinstance(route.get("policy_reason"), str) or not route["policy_reason"].strip():
                errors.append(f"{case_id}:missing_root_policy_reason")
            if evidence.get("citation_ids"):
                errors.append(f"{case_id}:root_policy_has_citations")
        elif mode == "bypass_direct":
            if not isinstance(route.get("expected_route"), str) or "bypass" not in route["expected_route"]:
                errors.append(f"{case_id}:missing_bypass_route")
        elif mode == "ordinary_direct":
            if not isinstance(route.get("expected_route"), str) or not route["expected_route"].strip():
                errors.append(f"{case_id}:missing_direct_route")
    return sorted(set(errors))


def build_evaluation_envelope(
    *, fixture_path: Path, corpus_fingerprint: str, runtime_commit: str,
    profile_registry_path: Path, policy_registry_path: Path, model_config: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build a redacted, deterministic manifest; callers must never pass keys."""
    unsafe = {"api_key", "gemini_api_key", "google_api_key", "authorization", "prompt", "raw_prompt"}
    safe_model = {
        str(key): value for key, value in dict(model_config or {}).items()
        if str(key).casefold() not in unsafe
    }
    return {
        "fixture_sha256": sha256_file(fixture_path),
        "fixture_case_count": len(load_jsonl(fixture_path)),
        "corpus_fingerprint": corpus_fingerprint,
        "runtime_commit": runtime_commit,
        "profile_registry_sha256": sha256_file(profile_registry_path),
        "policy_registry_sha256": sha256_file(policy_registry_path),
        "model_config": safe_model,
    }
