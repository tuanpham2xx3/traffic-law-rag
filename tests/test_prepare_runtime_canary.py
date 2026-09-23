from pathlib import Path

from deploy.tencent.prepare_runtime_canary import update_runtime_env


def test_enable_canary_preserves_secrets_and_replaces_old_values(tmp_path: Path):
    env = tmp_path / "runtime.env"
    env.write_text(
        "GEMINI_API_KEYS=secret\n"
        "TRAFFIC_RAG_DEFAULT_RETRIEVER=bm25_safe_router\n"
        "TRAFFIC_RAG_LIVE_CANARY_ENABLED=false\n",
        encoding="utf-8",
    )

    update_runtime_env(env, enabled=True, window_id="structural-v1")

    text = env.read_text(encoding="utf-8")
    assert "GEMINI_API_KEYS=secret" in text
    assert text.count("TRAFFIC_RAG_LIVE_CANARY_ENABLED=") == 1
    assert "TRAFFIC_RAG_LIVE_CANARY_ENABLED=true" in text
    assert "TRAFFIC_RAG_LIVE_CANARY_CANDIDATE_RETRIEVER=bm25_location_locked_structural_completion" in text
    assert "TRAFFIC_RAG_DEFAULT_RETRIEVER=bm25_safe_router" in text
