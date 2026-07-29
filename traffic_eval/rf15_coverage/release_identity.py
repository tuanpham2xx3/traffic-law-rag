"""Deterministic identity for the immutable RF15 release tuple."""
from __future__ import annotations

import hashlib
import json
import re
from typing import Any, Mapping


RELEASE_TUPLE_SCHEMA_VERSION = "rf15-release-tuple-v1"
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
_GIT_COMMIT_RE = re.compile(r"^[0-9a-f]{7,40}$")


def _mapping(value: object, name: str) -> Mapping[str, Any]:
    if not isinstance(value, Mapping):
        raise ValueError(f"{name} is missing from the RF15 release manifest")
    return value


def _nonempty(value: object, name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} is missing from the RF15 release manifest")
    return value.strip()


def _sha256(value: object, name: str) -> str:
    rendered = _nonempty(value, name).casefold()
    if _SHA256_RE.fullmatch(rendered) is None:
        raise ValueError(f"{name} must be a lowercase SHA-256 value")
    return rendered


def rf15_release_tuple_payload(manifest: Mapping[str, Any]) -> dict[str, str]:
    """Extract the fields that must not drift between evidence and rollout."""
    fixture = _mapping(manifest.get("fixture"), "fixture")
    contract = _mapping(manifest.get("contract"), "contract")
    promotion = _mapping(manifest.get("promotion_manifest"), "promotion_manifest")
    profile = _mapping(manifest.get("profile_registry"), "profile_registry")
    corpus = _mapping(manifest.get("runtime_corpus"), "runtime_corpus")
    tree = _mapping(corpus.get("content_tree"), "runtime_corpus.content_tree")
    runtime = _mapping(manifest.get("runtime"), "runtime")
    controls = _mapping(manifest.get("required_controls"), "required_controls")
    git_commit = _nonempty(manifest.get("git_commit"), "git_commit").casefold()
    if _GIT_COMMIT_RE.fullmatch(git_commit) is None:
        raise ValueError("git_commit must be a hexadecimal Git object prefix")
    return {
        "schema_version": RELEASE_TUPLE_SCHEMA_VERSION,
        "git_commit": git_commit,
        "fixture_sha256": _sha256(fixture.get("sha256"), "fixture.sha256"),
        "contract_sha256": _sha256(contract.get("sha256"), "contract.sha256"),
        "promotion_manifest_sha256": _sha256(
            promotion.get("sha256"),
            "promotion_manifest.sha256",
        ),
        "profile_registry_sha256": _sha256(
            profile.get("sha256"),
            "profile_registry.sha256",
        ),
        "corpus_manifest_sha256": _sha256(
            corpus.get("manifest_sha256"),
            "runtime_corpus.manifest_sha256",
        ),
        "corpus_content_tree_sha256": _sha256(
            tree.get("sha256"),
            "runtime_corpus.content_tree.sha256",
        ),
        "corpus_release_id": _nonempty(
            corpus.get("release_id"),
            "runtime_corpus.release_id",
        ),
        "corpus_fingerprint": _sha256(
            corpus.get("fingerprint"),
            "runtime_corpus.fingerprint",
        ),
        "runtime_version": _nonempty(
            runtime.get("runtime_version"),
            "runtime.runtime_version",
        ),
        "prompt_version": _nonempty(
            runtime.get("prompt_version"),
            "runtime.prompt_version",
        ),
        "default_model_id": _nonempty(
            runtime.get("default_model_id"),
            "runtime.default_model_id",
        ),
        "rollback_retriever": _nonempty(
            controls.get("rollback_retriever"),
            "required_controls.rollback_retriever",
        ),
    }


def rf15_release_tuple_sha256(manifest: Mapping[str, Any]) -> str:
    payload = rf15_release_tuple_payload(manifest)
    canonical = json.dumps(
        payload,
        ensure_ascii=True,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()
