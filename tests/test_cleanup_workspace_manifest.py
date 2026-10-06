import hashlib
import json
from pathlib import Path
import subprocess

import pytest

from tools.eval.cleanup_workspace_manifest import build_manifest, write_manifest


@pytest.fixture
def inventory(tmp_path):
    root = tmp_path / "GP-calibrated-evidence-v1"
    root.mkdir()
    def git(*args):
        return subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True).stdout
    git("init")
    (root / "tracked.txt").write_text("original", encoding="utf-8")
    git("add", "tracked.txt")
    git("-c", "user.name=Offline Test", "-c", "user.email=offline@example.test", "commit", "-m", "fixture")
    (root / "tracked.txt").write_text("user change", encoding="utf-8")
    (root / "dirty with spaces.txt").write_text("preserve", encoding="utf-8")
    (root / "campaign-v5").mkdir()
    (root / "archives").mkdir()
    (root / "corpus.json").write_bytes(b'{"corpus":1}')
    (root / "protocol.json").write_bytes(b'{"protocol":1}')
    kwargs = dict(active_campaign="campaign-v5", archived_roots=["archives"],
                  input_files={"protocol": "protocol.json", "corpus": "corpus.json"},
                  original_project=tmp_path / "GP")
    return root, kwargs, git


def test_deterministic_boundary_hashes_and_dirty_inventory(inventory):
    root, kwargs, git = inventory
    manifest = build_manifest(root, **kwargs)
    assert manifest == build_manifest(root, **kwargs)
    assert Path(manifest["workspace"]) == root
    assert Path(manifest["original_project_out_of_scope"]) == root.parent / "GP"
    assert manifest["commit"] == git("rev-parse", "HEAD").decode().strip()
    assert manifest["active_campaign"] == "campaign-v5"
    assert manifest["campaign_mode"] == "diagnostic_only"
    assert manifest["dispatch_allowed"] is False
    assert manifest["archived_roots"] == ["archives"]
    assert {entry["path"] for entry in manifest["dirty_paths"]} >= {"tracked.txt", "dirty with spaces.txt"}
    assert (root / "tracked.txt").read_text() == "user change"
    assert manifest["input_files"]["corpus"]["sha256"] == hashlib.sha256(b'{"corpus":1}').hexdigest()
    assert set(manifest["input_files"]) == {"corpus", "protocol"}


def test_write_once_preserves_existing_manifest(inventory):
    root, kwargs, _ = inventory
    expected = write_manifest(root, "reports/new.json", **kwargs)
    target = root / "reports/new.json"
    before = target.read_bytes()
    assert json.loads(before) == expected
    with pytest.raises(FileExistsError):
        write_manifest(root, "reports/new.json", **kwargs)
    assert target.read_bytes() == before


@pytest.mark.parametrize("field", ["active_campaign", "archived_roots", "input_files", "output"])
@pytest.mark.parametrize("outside", ["../GP/evidence.json", "absolute"])
def test_rejects_traversal_and_outside_paths(inventory, field, outside):
    root, kwargs, _ = inventory
    value = str(root.parent / "GP" / "evidence.json") if outside == "absolute" else outside
    if field == "output":
        with pytest.raises((ValueError, FileNotFoundError)):
            write_manifest(root, value, **kwargs)
    else:
        kwargs[field] = [value] if field == "archived_roots" else {"corpus": value} if field == "input_files" else value
        with pytest.raises((ValueError, FileNotFoundError)):
            build_manifest(root, **kwargs)


def test_original_project_cannot_overlap_workspace(inventory):
    root, kwargs, _ = inventory
    kwargs["original_project"] = root
    with pytest.raises(ValueError):
        build_manifest(root, **kwargs)


def test_active_campaign_cannot_be_archived(inventory):
    root, kwargs, _ = inventory
    kwargs["archived_roots"] = ["campaign-v5"]
    with pytest.raises(ValueError):
        build_manifest(root, **kwargs)
