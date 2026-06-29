import json

from traffic_rag.runtime.cache import CacheIdentity, FileJsonRAGCache, InMemoryRAGCache, build_cache_key, safe_metadata


def _identity(**overrides):
    data = {
        "query": "May I use the horn at night?",
        "retriever_variant": "bm25_safe_router",
        "top_k": 10,
        "candidate_k": 50,
        "rank_depth": 50,
        "max_context_chunks": 16,
        "context_policy": "phase6_7_article_sibling_rank_backfill_v1",
        "answer_generator_variant": "deterministic_context_expanded_v1",
        "gemini_model_id": "gemini-test",
        "prompt_version": "prompt-v1",
        "source_verifier_version": "verifier-v1",
        "source_fingerprints": {
            "bm25_sha256": "b" * 64,
            "chunks_sha256": "c" * 64,
            "corpus_manifest_sha256": "m" * 64,
            "lookup_sha256": "l" * 64,
            "validity_overrides_sha256": "v" * 64,
        },
    }
    data.update(overrides)
    return CacheIdentity(**data)


def test_cache_key_is_deterministic_and_uses_canonical_fingerprints():
    first = _identity(source_fingerprints={"b": "2", "a": "1"})
    second = _identity(source_fingerprints={"a": "1", "b": "2"})

    assert build_cache_key(first, namespace="answer") == build_cache_key(second, namespace="answer")
    assert build_cache_key(first, namespace="answer") != build_cache_key(first, namespace="verification")


def test_cache_key_changes_on_config_model_prompt_and_verifier():
    base = _identity()
    base_key = build_cache_key(base, namespace="answer")

    assert build_cache_key(_identity(top_k=5), namespace="answer") != base_key
    assert build_cache_key(_identity(gemini_model_id="gemini-other"), namespace="answer") != base_key
    assert build_cache_key(_identity(prompt_version="prompt-v2"), namespace="answer") != base_key
    assert build_cache_key(_identity(source_verifier_version="verifier-v2"), namespace="answer") != base_key
    assert build_cache_key(_identity(corpus_fingerprint="corpus-v2"), namespace="answer") != base_key
    assert build_cache_key(_identity(router_variant="router-v2"), namespace="answer") != base_key
    assert build_cache_key(_identity(runtime_schema_version="schema-v2"), namespace="answer") != base_key


def test_in_memory_cache_misses_on_stale_fingerprint():
    cache = InMemoryRAGCache()
    identity = _identity()
    stale = _identity(source_fingerprints={**identity.source_fingerprints, "chunks_sha256": "changed"})

    cache.set(identity, namespace="answer", value={"answer": "ok"})

    assert cache.get(identity, namespace="answer") == {"answer": "ok"}
    assert cache.get(stale, namespace="answer") is None


def test_file_json_cache_round_trips_and_hides_raw_query(tmp_path):
    path = tmp_path / "cache.json"
    cache = FileJsonRAGCache(path)
    identity = _identity()

    key = cache.set(identity, namespace="answer", value={"answer": "ok", "citations": ["c1"]})

    assert cache.get(identity, namespace="answer") == {"answer": "ok", "citations": ["c1"]}
    payload = json.loads(path.read_text(encoding="utf-8"))
    assert key in payload["entries"]
    assert identity.query not in path.read_text(encoding="utf-8")
    assert payload["entries"][key]["meta"] == safe_metadata(identity, namespace="answer", cache_key=key)


def test_file_json_cache_fails_closed_on_corrupt_file(tmp_path):
    path = tmp_path / "cache.json"
    path.write_text("{not-json", encoding="utf-8")

    assert FileJsonRAGCache(path).get(_identity(), namespace="answer") is None
