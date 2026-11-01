"""Exact split and protected-scope gates for question-controller rows."""
from __future__ import annotations

import copy
import hashlib
import json
import re
from typing import Any

SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
REQUIRED_PROTECTED_REGISTRIES = {"gold_family_registry", "source_block_registry"}


def _exact_witness(candidate: dict[str, Any], witness: dict[str, Any] | None,
                   relation_registry: dict[str, Any], *, question_id: str,
                   fact_revision_sha256: str) -> bool:
    if not isinstance(witness, dict):
        return False
    witness_payload = dict(witness)
    witness_hash = witness_payload.pop("witness_sha256", None)
    actual_witness_hash = hashlib.sha256(
        json.dumps(witness_payload, ensure_ascii=False, sort_keys=True,
                   separators=(",", ":")).encode("utf-8")).hexdigest()
    if witness_hash != actual_witness_hash:
        return False
    if (witness.get("chunk_id") != candidate.get("chunk_id")
            or witness.get("canonical_family") != candidate.get("canonical_family")
            or witness.get("source_group_id") != candidate.get("source_group_id")
            or witness.get("question_id") != question_id
            or witness.get("fact_revision_sha256") != fact_revision_sha256
            or witness.get("split") != "train"
            or witness.get("train_admitted") is not True
            or not SHA256_RE.fullmatch(str(witness.get("witness_sha256", "")))):
        return False
    component_id = witness.get("component_id")
    component = relation_registry.get(component_id) if isinstance(relation_registry, dict) else None
    return (isinstance(component, dict)
            and component.get("component_id") == component_id
            and component.get("source_group_id") == candidate.get("source_group_id")
            and component.get("split") == "train"
            and isinstance(component.get("revision"), str)
            and bool(component["revision"].strip()))


def _protected_is_clear(candidate: dict[str, Any], evidence: dict[str, Any] | None) -> bool:
    if not isinstance(evidence, dict):
        return False
    checks = evidence.get("registry_checks")
    hashes = evidence.get("registry_hashes")
    return (evidence.get("source_group_id") == candidate.get("source_group_id")
            and evidence.get("protected_scope_clear") is True
            and isinstance(checks, list)
            and REQUIRED_PROTECTED_REGISTRIES.issubset(set(checks))
            and isinstance(hashes, dict)
            and all(SHA256_RE.fullmatch(str(hashes.get(name, "")))
                    for name in REQUIRED_PROTECTED_REGISTRIES)
            and not evidence.get("overlap"))


def admit_question(row: dict[str, Any], split_index: dict[str, Any],
                   relation_registry: dict[str, Any],
                   protected_registry: dict[str, Any]) -> dict[str, Any]:
    """Return a fail-closed lifecycle derivative; never trusts admission flags.

    The split index is keyed by exact candidate chunk ID. Each candidate must
    have a matching row. ``relation_registry`` binds that row's component to
    its source group and split. ``protected_registry`` must independently
    document both Gold-family and source-block checks for the same group.
    """
    result = copy.deepcopy(row)
    candidates = result.get("candidates")
    if not isinstance(candidates, list) or not candidates:
        candidates = []
    split_ok = bool(candidates)
    protected_ok = bool(candidates)
    protected_overlap = False
    witness_refs: list[dict[str, Any]] = []
    protected_refs: list[dict[str, Any]] = []
    for candidate in candidates:
        if not isinstance(candidate, dict):
            split_ok = protected_ok = False
            continue
        chunk_id = candidate.get("chunk_id")
        witness = split_index.get(f"{result.get('id', '')}::{chunk_id}") if isinstance(split_index, dict) else None
        matched = _exact_witness(candidate, witness, relation_registry,
                                 question_id=str(result.get("id", "")),
                                 fact_revision_sha256=str(result.get("fact_revision_sha256", "")))
        split_ok = split_ok and matched
        if matched:
            witness_refs.append({"chunk_id": chunk_id, "witness_sha256": witness["witness_sha256"],
                                 "component_id": witness["component_id"]})
        evidence = (protected_registry.get(candidate.get("source_group_id"))
                    if isinstance(protected_registry, dict) else None)
        clear = _protected_is_clear(candidate, evidence)
        protected_ok = protected_ok and clear
        protected_overlap = protected_overlap or (isinstance(evidence, dict)
                                                  and (bool(evidence.get("overlap"))
                                                       or evidence.get("protected_scope_clear") is False))
        if clear:
            protected_refs.append({"source_group_id": candidate["source_group_id"],
                                   "registry_hashes": copy.deepcopy(evidence["registry_hashes"])})

    gate_results = result.setdefault("gate_results", {})
    gate_results["split_witness"] = bool(split_ok)
    gate_results["protected_scope"] = bool(protected_ok)
    gate_results["controller_admission"] = False
    result["split_witnesses"] = witness_refs
    result["protected_scope_evidence"] = protected_refs
    result["source_valid"] = gate_results.get("source") is True
    result["gate_valid"] = all(gate_results.get(name) is True for name in
                               ("source", "unit", "labels", "pair384", "split_witness", "protected_scope"))
    result["train_admitted"] = False
    result["disposition"] = "BLOCKED"
    blockers = []
    if not split_ok:
        blockers.append("exact_split_witness_missing_or_mismatch")
    if not protected_ok:
        blockers.append("protected_scope_overlap" if protected_overlap
                        else "protected_scope_unverified")
    blockers.append("awaiting_controller_publication")
    result["blockers"] = blockers
    return result
