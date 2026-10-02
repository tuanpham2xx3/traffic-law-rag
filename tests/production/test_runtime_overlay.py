from __future__ import annotations

import json
import zipfile

from tools.deploy.build_runtime_overlay import build


def test_runtime_overlay_is_deterministic_and_excludes_bytecode(tmp_path) -> None:
    root = tmp_path / "repo"
    package = root / "traffic_rag"
    package.mkdir(parents=True)
    (package / "app.py").write_text("answer = 42\n", encoding="utf-8")
    cache = package / "__pycache__"
    cache.mkdir()
    (cache / "app.pyc").write_bytes(b"ignored")
    (root / "unrelated.txt").write_text("ignored", encoding="utf-8")
    first = tmp_path / "first.zip"
    second = tmp_path / "second.zip"

    first_manifest = build(root, first, "candidate")
    second_manifest = build(root, second, "candidate")

    assert first.read_bytes() == second.read_bytes()
    assert first_manifest["archive_sha256"] == second_manifest["archive_sha256"]
    with zipfile.ZipFile(first) as archive:
        assert archive.namelist() == ["traffic_rag/app.py", "release-overlay-manifest.json"]
        embedded = json.loads(archive.read("release-overlay-manifest.json"))
    assert embedded["file_count"] == 1
    assert embedded["files"][0]["path"] == "traffic_rag/app.py"
