"""Deterministic Phase 7 cache helpers.

The cache is intentionally conservative: entries are only returned when the
caller supplies the same source fingerprints and runtime identity that created
the key. Any mismatch is treated as a miss so stale answers are not served.
"""

from __future__ import annotations

import copy
import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


CACHE_KEY_VERSION = "phase7-rag-cache-key-v11-selector-citation-completeness"


def sha256_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def canonical_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":"))


def _normalized_mapping(value: dict[str, Any] | None) -> dict[str, Any]:
    return dict(sorted((value or {}).items()))


@dataclass(frozen=True)
class CacheIdentity:
    query: str
    retriever_variant: str
    top_k: int
    candidate_k: int | None
    rank_depth: int | None
    max_context_chunks: int | None
    context_policy: str
    answer_generator_variant: str
    gemini_model_id: str
    prompt_version: str
    source_verifier_version: str
    source_fingerprints: dict[str, str]
    corpus_fingerprint: str = ""
    router_variant: str = ""
    runtime_schema_version: str = ""
    extra_config: dict[str, Any] = field(default_factory=dict)

    def key_material(self) -> dict[str, Any]:
        return {
            "version": CACHE_KEY_VERSION,
            "query_sha256": sha256_text(self.query),
            "config": {
                "retriever_variant": self.retriever_variant,
                "top_k": self.top_k,
                "candidate_k": self.candidate_k,
                "rank_depth": self.rank_depth,
                "max_context_chunks": self.max_context_chunks,
                "context_policy": self.context_policy,
                "answer_generator_variant": self.answer_generator_variant,
                "extra_config": _normalized_mapping(self.extra_config),
            },
            "gemini_model_id": self.gemini_model_id,
            "prompt_version": self.prompt_version,
            "source_verifier_version": self.source_verifier_version,
            "corpus_fingerprint": self.corpus_fingerprint,
            "source_fingerprints": _normalized_mapping(self.source_fingerprints),
            "router_variant": self.router_variant,
            "runtime_schema_version": self.runtime_schema_version,
        }

    def key(self, *, namespace: str) -> str:
        material = {"namespace": namespace, "identity": self.key_material()}
        return sha256_text(canonical_json(material))


def build_cache_key(identity: CacheIdentity, *, namespace: str) -> str:
    return identity.key(namespace=namespace)


def safe_metadata(identity: CacheIdentity, *, namespace: str, cache_key: str | None = None) -> dict[str, Any]:
    key = cache_key or build_cache_key(identity, namespace=namespace)
    return {
        "cache_key_sha256": key,
        "cache_key_version": CACHE_KEY_VERSION,
        "namespace": namespace,
        "query_sha256": sha256_text(identity.query),
        "retriever_variant": identity.retriever_variant,
        "answer_generator_variant": identity.answer_generator_variant,
        "model_id": identity.gemini_model_id,
        "prompt_version": identity.prompt_version,
        "source_verifier_version": identity.source_verifier_version,
        "corpus_fingerprint": identity.corpus_fingerprint,
        "source_fingerprints": _normalized_mapping(identity.source_fingerprints),
        "router_variant": identity.router_variant,
        "runtime_schema_version": identity.runtime_schema_version,
        "extra_config": _normalized_mapping(identity.extra_config),
    }


def _entry_matches_identity(entry: dict[str, Any], identity: CacheIdentity, namespace: str) -> bool:
    expected_key = build_cache_key(identity, namespace=namespace)
    expected_meta = safe_metadata(identity, namespace=namespace, cache_key=expected_key)
    meta = entry.get("meta")
    if not isinstance(meta, dict):
        return False
    if meta.get("cache_key_sha256") != expected_key:
        return False
    for field_name in (
        "cache_key_version",
        "namespace",
        "query_sha256",
        "retriever_variant",
        "answer_generator_variant",
        "model_id",
        "prompt_version",
        "source_verifier_version",
        "corpus_fingerprint",
        "router_variant",
        "runtime_schema_version",
    ):
        if meta.get(field_name) != expected_meta[field_name]:
            return False
    return meta.get("source_fingerprints") == expected_meta["source_fingerprints"]


class InMemoryRAGCache:
    def __init__(self) -> None:
        self._entries: dict[str, dict[str, Any]] = {}

    def get(self, identity: CacheIdentity, *, namespace: str) -> dict[str, Any] | None:
        key = build_cache_key(identity, namespace=namespace)
        entry = self._entries.get(key)
        if entry is None or not _entry_matches_identity(entry, identity, namespace):
            return None
        return copy.deepcopy(entry["value"])

    def set(self, identity: CacheIdentity, *, namespace: str, value: dict[str, Any]) -> str:
        key = build_cache_key(identity, namespace=namespace)
        self._entries[key] = {
            "meta": safe_metadata(identity, namespace=namespace, cache_key=key),
            "value": copy.deepcopy(value),
        }
        return key


class FileJsonRAGCache:
    def __init__(self, path: Path | str) -> None:
        self.path = Path(path)

    def _load(self) -> dict[str, Any]:
        if not self.path.exists():
            return {"version": CACHE_KEY_VERSION, "entries": {}}
        try:
            loaded = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return {"version": CACHE_KEY_VERSION, "entries": {}}
        if not isinstance(loaded, dict) or not isinstance(loaded.get("entries"), dict):
            return {"version": CACHE_KEY_VERSION, "entries": {}}
        return loaded

    def _save(self, payload: dict[str, Any]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(canonical_json(payload) + "\n", encoding="utf-8")

    def get(self, identity: CacheIdentity, *, namespace: str) -> dict[str, Any] | None:
        key = build_cache_key(identity, namespace=namespace)
        entry = self._load()["entries"].get(key)
        if entry is None or not isinstance(entry, dict):
            return None
        if not _entry_matches_identity(entry, identity, namespace):
            return None
        value = entry.get("value")
        return copy.deepcopy(value) if isinstance(value, dict) else None

    def set(self, identity: CacheIdentity, *, namespace: str, value: dict[str, Any]) -> str:
        payload = self._load()
        key = build_cache_key(identity, namespace=namespace)
        payload["version"] = CACHE_KEY_VERSION
        payload["entries"][key] = {
            "meta": safe_metadata(identity, namespace=namespace, cache_key=key),
            "value": copy.deepcopy(value),
        }
        self._save(payload)
        return key
