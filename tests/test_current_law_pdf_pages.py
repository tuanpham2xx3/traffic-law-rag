import hashlib
import json

import fitz
import pytest

from tools.eval.prepare_current_law_pdf_pages import prepare


def snapshot(tmp_path):
    root = tmp_path / "snapshots"
    root.mkdir()
    document = fitz.open()
    page = document.new_page()
    page.insert_text((30, 30), "Original legal page")
    raw = document.tobytes()
    document.close()
    (root / "original.bin").write_bytes(raw)
    manifest = root / "manifest.json"
    manifest.write_text(json.dumps({"sources": [{"source_id": "one", "archive_path": "original.bin",
                                                "url": "https://datafiles.chinhphu.vn/one.pdf",
                                                "sha256": hashlib.sha256(raw).hexdigest(), "error": None}]}), encoding="utf-8")
    return root, manifest


def test_render_binds_pdf_hash_and_physical_page(tmp_path):
    root, manifest = snapshot(tmp_path)
    result = prepare(manifest, root, "one", [1], tmp_path / "output")
    assert result["physical_page_count"] == 1
    assert result["pages"][0]["physical_page"] == 1
    assert "Original legal page" in result["pages"][0]["navigation_text"]
    assert result["current_law_certified"] is False


@pytest.mark.parametrize("pages", [[0], [2], [1, 1], []])
def test_out_of_bounds_or_duplicate_never_writes_output(tmp_path, pages):
    root, manifest = snapshot(tmp_path)
    output = tmp_path / "output"
    with pytest.raises(ValueError, match="bounds"):
        prepare(manifest, root, "one", pages, output)
    assert not output.exists()


def test_modified_original_rejected_before_render(tmp_path):
    root, manifest = snapshot(tmp_path)
    with (root / "original.bin").open("ab") as stream:
        stream.write(b"changed")
    with pytest.raises(ValueError, match="hash"):
        prepare(manifest, root, "one", [1], tmp_path / "output")


def test_archive_path_cannot_escape_snapshot_root(tmp_path):
    root, manifest = snapshot(tmp_path)
    data = json.loads(manifest.read_text())
    data["sources"][0]["archive_path"] = "../outside.bin"
    manifest.write_text(json.dumps(data))
    with pytest.raises(ValueError, match="outside"):
        prepare(manifest, root, "one", [1], tmp_path / "output")
