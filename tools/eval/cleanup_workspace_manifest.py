"""Create a deterministic, offline inventory of the cleanup workspace."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess


def _inside(root: Path, value: str | Path, *, exists: bool = True) -> Path:
    value = Path(value)
    if ".." in value.parts:
        raise ValueError("path traversal is forbidden")
    path = (root / value).resolve()
    if not path.is_relative_to(root) or path == root:
        raise ValueError("path must be inside the active workspace")
    return path.resolve(strict=exists)


def _git(root: Path, *args: str) -> bytes:
    return subprocess.run(
        ["git", "-C", str(root), *args], check=True, capture_output=True
    ).stdout


def build_manifest(
    workspace: Path,
    *,
    active_campaign: str | Path,
    archived_roots: list[str | Path],
    input_files: dict[str, str | Path],
    original_project: Path = Path("C:/PROJECT/GP"),
) -> dict:
    """Inventory only explicitly supplied inputs; never alter source evidence."""
    root = workspace.resolve(strict=True)
    original = original_project.resolve()
    if root.name != "GP-calibrated-evidence-v1" or root == original:
        raise ValueError("active workspace must be GP-calibrated-evidence-v1")
    if original.is_relative_to(root) or root.is_relative_to(original):
        raise ValueError("original GP project must be outside scope")
    git_root = Path(_git(root, "rev-parse", "--show-toplevel").decode("utf-8").strip()).resolve()
    if git_root != root:
        raise ValueError("active workspace must be the Git repository root")
    campaign = _inside(root, active_campaign)
    if not campaign.is_dir():
        raise ValueError("active campaign must be a directory")
    archives = sorted({_inside(root, path).relative_to(root).as_posix() for path in archived_roots})
    for path in archives:
        archive = root / path
        if not archive.is_dir() or campaign.is_relative_to(archive) or archive.is_relative_to(campaign):
            raise ValueError("archive must be a directory separate from active campaign")
    hashes = {}
    for label, value in sorted(input_files.items()):
        path = _inside(root, value)
        if not path.is_file():
            raise ValueError("input must be a regular file")
        hashes[label] = {
            "path": path.relative_to(root).as_posix(),
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        }
    records = _git(root, "status", "--porcelain=v1", "-z", "--untracked-files=all").split(b"\0")
    dirty = []
    index = 0
    while index < len(records):
        record = records[index]
        index += 1
        if not record:
            continue
        status = record[:2].decode("ascii")
        entry = {"status": status, "path": record[3:].decode("utf-8", "surrogateescape")}
        if "R" in status or "C" in status:
            entry["original_path"] = records[index].decode("utf-8", "surrogateescape")
            index += 1
        dirty.append(entry)
    return {
        "schema_version": 1,
        "workspace": root.as_posix(),
        "original_project_out_of_scope": original.as_posix(),
        "commit": _git(root, "rev-parse", "HEAD").decode("ascii").strip(),
        "dirty_paths": sorted(dirty, key=lambda entry: (entry["path"], entry["status"])),
        "active_campaign": campaign.relative_to(root).as_posix(),
        "campaign_mode": "diagnostic_only",
        "dispatch_allowed": False,
        "archived_roots": archives,
        "input_files": hashes,
    }


def write_manifest(workspace: Path, output: str | Path, **kwargs) -> dict:
    """Write once, refusing existing files even if their content is identical."""
    root = workspace.resolve(strict=True)
    target = _inside(root, output, exists=False)
    if target.exists():
        raise FileExistsError(target)
    manifest = build_manifest(root, **kwargs)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(json.dumps(manifest, indent=2, sort_keys=True, ensure_ascii=True) + "\n")
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path, required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--active-campaign", required=True)
    parser.add_argument("--archive", action="append", default=[])
    parser.add_argument("--input", action="append", default=[], metavar="LABEL=PATH")
    args = parser.parse_args()
    inputs = {}
    for value in args.input:
        label, separator, path = value.partition("=")
        if not separator or not label or not path or label in inputs:
            parser.error("each --input requires a unique LABEL=PATH")
        inputs[label] = path
    write_manifest(args.workspace, args.output, active_campaign=args.active_campaign,
                   archived_roots=args.archive, input_files=inputs)


if __name__ == "__main__":
    main()
