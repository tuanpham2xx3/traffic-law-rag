import json

from traffic_rag.corpus_release import build_manifest, write_manifest
from tools.ops.corpus_r2_sync import corpus_r2_config, main, object_keys


def test_corpus_r2_config_prefers_cit01_specific_names():
    config = corpus_r2_config(
        {
            "TRAFFIC_RAG_CORPUS_R2_BUCKET": "corpus-bucket",
            "TRAFFIC_RAG_CORPUS_R2_ENDPOINT_URL": "https://example.r2.cloudflarestorage.com",
            "TRAFFIC_RAG_CORPUS_R2_ACCESS_KEY_ID": "id",
            "TRAFFIC_RAG_CORPUS_R2_SECRET_ACCESS_KEY": "secret",
            "TRAFFIC_RAG_CORPUS_R2_PREFIX": "laws/corpus/",
            "R2_BUCKET": "backup-bucket",
        }
    )

    assert config["bucket"] == "corpus-bucket"
    assert config["endpoint_url"].startswith("https://")
    assert config["prefix"] == "laws/corpus"


def test_object_keys_include_release_and_current_layout():
    keys = object_keys(
        prefix="laws/corpus",
        corpus_version="corpus-v1-test",
        filenames=["corpus-manifest.json", "corpus_v1_chunks.jsonl"],
        update_current=True,
    )

    assert keys == [
        "laws/corpus/releases/corpus-v1-test/corpus-manifest.json",
        "laws/corpus/releases/corpus-v1-test/corpus_v1_chunks.jsonl",
        "laws/corpus/current/corpus-manifest.json",
        "laws/corpus/current/corpus_v1_chunks.jsonl",
    ]


def test_upload_release_dry_run_outputs_safe_layout(tmp_path, capsys):
    release = tmp_path / "release"
    release.mkdir()
    (release / "corpus_v1_chunks.jsonl").write_text('{"chunk_id":"chunk-1"}\n', encoding="utf-8")
    (release / "corpus_v1_bm25.json").write_text("{}", encoding="utf-8")
    (release / "corpus_v1_lookup.json").write_text("{}", encoding="utf-8")
    write_manifest(release, build_manifest(release, corpus_version="corpus-v1-test"))
    env_file = tmp_path / "r2.env"
    env_file.write_text(
        "\n".join(
            [
                "TRAFFIC_RAG_CORPUS_R2_BUCKET=traffic-rag-private",
                "TRAFFIC_RAG_CORPUS_R2_ENDPOINT_URL=https://example.r2.cloudflarestorage.com",
                "TRAFFIC_RAG_CORPUS_R2_ACCESS_KEY_ID=test-id",
                "TRAFFIC_RAG_CORPUS_R2_SECRET_ACCESS_KEY=test-secret",
                "TRAFFIC_RAG_CORPUS_R2_PREFIX=laws/corpus",
            ]
        ),
        encoding="utf-8",
    )

    assert main(
        [
            "--env-file",
            str(env_file),
            "--dry-run",
            "upload-release",
            "--release-dir",
            str(release),
            "--update-current",
        ]
    ) == 0

    payload = json.loads(capsys.readouterr().out)
    assert payload["dry_run"] is True
    assert payload["bucket"] == "traffic-rag-private"
    assert "laws/corpus/current/corpus_v1_chunks.jsonl" in payload["object_keys"]
    assert "test-secret" not in json.dumps(payload)
