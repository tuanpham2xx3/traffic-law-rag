from traffic_eval.retrieval.embedding_vector_ablation import (
    E5BuildConfig,
    e5_cache_key,
    e5_metadata_matches,
    expected_e5_metadata,
)


def _chunks():
    return [
        {"chunk_id": "A", "content_hash": "h1", "text": "one"},
        {"chunk_id": "B", "content_hash": "h2", "text": "two"},
    ]


def test_e5_manifest_rejects_reordered_chunk_ids(tmp_path):
    chunks = _chunks()
    config = E5BuildConfig(cache_dir=tmp_path)
    metadata = expected_e5_metadata(chunks, config, e5_cache_key(chunks, config))

    assert e5_metadata_matches(metadata, list(reversed(chunks)), config, e5_cache_key(list(reversed(chunks)), config)) is False


def test_e5_manifest_rejects_changed_content_hash(tmp_path):
    chunks = _chunks()
    config = E5BuildConfig(cache_dir=tmp_path)
    metadata = expected_e5_metadata(chunks, config, e5_cache_key(chunks, config))
    changed = [dict(chunks[0], content_hash="different"), chunks[1]]

    assert e5_metadata_matches(metadata, changed, config, e5_cache_key(changed, config)) is False
