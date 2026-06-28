from traffic_eval.campaigns.c1_c2_finalize import sha256_file


def test_sha256_file_is_stable(tmp_path):
    path = tmp_path / "artifact.json"
    path.write_text('{"ok": true}\n', encoding="utf-8")
    assert sha256_file(path) == sha256_file(path)
    assert len(sha256_file(path)) == 64
