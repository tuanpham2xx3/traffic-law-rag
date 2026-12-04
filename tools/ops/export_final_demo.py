"""Export a source-only demo package; never overwrite an existing destination."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import tarfile

EXCLUDED_DIRS = {"node_modules", "dist", "test-results", "playwright-report", ".git", ".agents", ".local-logs", ".playwright-mcp", ".vercel", "__pycache__", ".cache", ".vite", "tmp", "temp", "coverage"}
SECRET_PATTERN = re.compile(r"AIza[0-9A-Za-z_-]{30,}|-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----|\b(?:sk_live_|ghp_)[A-Za-z0-9]{20,}")
REPORT_WHITELIST = (
    "gold15/gold-scored.jsonl", "gold15/gold-summary.json", "gold15/failures.jsonl",
    "live/citation-viewer-report.md", "live/citation-viewer-results.json",
    "live/functional-results.json", "live/security-results.json", "load/load-results.json",
)
CORPUS_ARCHIVE = "demo-live-corpus-full.tar.gz"


def pins(data: bytes) -> dict:
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def supplemental_files(repo: Path) -> dict[str, bytes]:
    closeout = repo / "reports/project-closeout-2026-10-06"
    files = {}
    for name in REPORT_WHITELIST:
        source = closeout / name
        if source.is_file():
            if source.is_symlink():
                raise ValueError(f"Report link refused: {name}")
            data = checked_bytes(source.read_bytes(), name)
            if name == "gold15/gold-scored.jsonl":
                # Preserve scoring evidence without raw chat text or runtime traces.
                allowed = {"case_id", "caseId", "split", "reasoningType", "answerable", "status", "required_fact_recall", "forbidden_claim_rate", "citation_recall", "citation_precision", "refusal_correct", "facts", "forbidden_claims", "hardFailures", "terminalMs"}
                rows = [json.loads(line) for line in data.decode("utf-8").splitlines() if line.strip()]
                data = ("\n".join(json.dumps({k: v for k, v in row.items() if k in allowed}, ensure_ascii=False) for row in rows) + "\n").encode("utf-8")
            files["reports/" + name] = data
    corpus = closeout / CORPUS_ARCHIVE
    if corpus.exists():
        if corpus.is_symlink():
            raise ValueError("Corpus archive link refused")
        # Validate entries; preserve the compressed artifact without extracting.
        with tarfile.open(corpus, "r:gz") as bundle:
            chunks_found = False
            for member in bundle.getmembers():
                path = safe_member(member.name)
                if member.issym() or member.islnk() or not (member.isfile() or member.isdir()):
                    raise ValueError(f"Unsafe corpus archive entry: {member.name}")
                if path.parts[:2] != ("corpus", "current"):
                    raise ValueError(f"Unexpected corpus archive entry: {member.name}")
                if str(path) == "corpus/current/corpus_v1_chunks.jsonl":
                    stream = bundle.extractfile(member)
                    if stream is None:
                        raise ValueError("Corpus chunks unreadable")
                    chunks_found = True
            if not chunks_found:
                raise ValueError("Matching corpus chunks missing from archive")
        files["artifacts/" + CORPUS_ARCHIVE] = corpus.read_bytes()
    return files


def excluded(parts: tuple[str, ...]) -> bool:
    return any(p in EXCLUDED_DIRS or p.startswith(".env") for p in parts) or any(
        p.endswith((".pyc", ".pyo", ".pem", ".key", ".log", ".prehotfix"))
        or ".bak" in p or ".tmp" in p or p.startswith("tmp-") or p.startswith(".tmp")
        or "credential" in p.lower() or "secret" in p.lower() for p in parts
    )


def checked_bytes(data: bytes, name: str) -> bytes:
    if SECRET_PATTERN.search(data.decode("utf-8", errors="ignore")):
        raise ValueError(f"Potential secret detected in {name}; export refused")
    return data


def safe_member(name: str) -> PurePosixPath:
    if "\\" in name or ":" in name:
        raise ValueError(f"Unsafe archive path: {name}")
    path = PurePosixPath(name)
    if path.is_absolute() or ".." in path.parts or not path.parts:
        raise ValueError(f"Unsafe archive path: {name}")
    return path


def source_files(source: Path):
    for item in sorted(source.rglob("*")):
        relative = item.relative_to(source)
        if excluded(relative.parts):
            continue
        if item.is_symlink() or item.is_junction():
            raise ValueError(f"Links are not exported: {relative}")
        if item.is_file():
            yield relative, checked_bytes(item.read_bytes(), str(relative))


def export(repo: Path, thesis: Path, destination: Path) -> dict:
    repo, thesis, destination = repo.resolve(), thesis.resolve(), destination.resolve()
    if destination.exists():
        raise FileExistsError(f"Destination already exists: {destination}")
    if destination == repo or destination.is_relative_to(repo) or repo.is_relative_to(destination):
        raise ValueError("Destination must be outside the source repository")
    archive = repo / "reports/project-closeout-2026-10-06/demo-live-v83-source.tar.gz"
    files: dict[str, bytes] = {}
    with tarfile.open(archive, "r:gz") as bundle:
        for member in bundle.getmembers():
            path = safe_member(member.name)
            if member.issym() or member.islnk() or not (member.isfile() or member.isdir()):
                raise ValueError(f"Unsafe archive entry: {member.name}")
            if excluded(path.parts) or member.isdir():
                continue
            if path.parts[0] != "traffic_rag" and str(path) not in {"pyproject.toml", "README.md", "release-overlay-manifest.json"}:
                raise ValueError(f"Unexpected archive file: {member.name}")
            stream = bundle.extractfile(member)
            assert stream is not None
            target = "backend/" + str(path)
            if target in files:
                raise ValueError(f"Duplicate archive path: {target}")
            files[target] = checked_bytes(stream.read(), member.name)
    for source, prefix in [(repo / "frontend", "frontend"), (thesis / "docs/09-thesis-demo", "docs/09-thesis-demo")]:
        for relative, data in source_files(source):
            files[f"{prefix}/{relative.as_posix()}"] = data
    handoff = repo / "reports/project-closeout-2026-10-06/FINAL_HANDOFF.md"
    files["reports/FINAL_HANDOFF.md"] = checked_bytes(handoff.read_bytes(), handoff.name)
    # Historical templates retained as references, not a turnkey replay claim.
    for relative, data in source_files(repo / "deploy/daytona"):
        files[f"deployment-reference/daytona/{relative.as_posix()}"] = data
    files["tools/export_final_demo.py"] = Path(__file__).read_bytes()
    files["README.md"] = Path(__file__).with_name("final_demo_README.md").read_bytes()
    files["tools/final_demo_README.md"] = files["README.md"]
    files[".gitignore"] = b".env*\n*.pem\n*.key\nnode_modules/\ndist/\n__pycache__/\n.venv/\ntest-results/\nplaywright-report/\n*.sqlite*\n"
    files.update(supplemental_files(repo))
    manifest = {
        "scope": "limited demo; not full legal acceptance",
        "backend_source": str(archive),
        "backend_archive_sha256": hashlib.sha256(archive.read_bytes()).hexdigest(),
        "frontend_source": str(repo / "frontend"),
        "external_dependencies": ["matching live corpus", "configured model/provider", "PDF assets/service", "owner-entered runtime secrets and infrastructure"],
        "backend_tests_included": False,
        "files": {name: pins(data) for name, data in sorted(files.items())},
    }
    if "artifacts/" + CORPUS_ARCHIVE in files:
        manifest["corpus_archive"] = {"path": "artifacts/" + CORPUS_ARCHIVE, **pins(files["artifacts/" + CORPUS_ARCHIVE])}
        manifest["external_dependencies"].remove("matching live corpus")
    # Validate all input before creating the new destination.
    destination.mkdir(parents=False, exist_ok=False)
    for name, data in sorted(files.items()):
        target = destination / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    (destination / "PACKAGE_MANIFEST.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return {"destination": str(destination), "files": len(files) + 1, "bytes": sum(len(data) for data in files.values()), "archive_sha256": manifest["backend_archive_sha256"]}


def finalize_package(repo: Path, destination: Path) -> dict:
    """Refresh generated summary artifacts only after verifying all prior pins."""
    repo, destination = repo.resolve(), destination.resolve()
    manifest_path = destination / "PACKAGE_MANIFEST.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    for name, expected in manifest["files"].items():
        relative = safe_member(name)
        target = destination.joinpath(*relative.parts)
        if target.is_symlink() or target.is_junction() or not target.resolve().is_relative_to(destination):
            raise ValueError(f"Package link refused: {name}")
        if pins(target.read_bytes()) != expected:
            raise ValueError(f"Existing package file changed; refresh refused: {name}")
    files = supplemental_files(repo)
    files["reports/FINAL_HANDOFF.md"] = checked_bytes((repo / "reports/project-closeout-2026-10-06/FINAL_HANDOFF.md").read_bytes(), "FINAL_HANDOFF.md")
    files["README.md"] = Path(__file__).with_name("final_demo_README.md").read_bytes()
    files[".gitignore"] = b".env*\n*.pem\n*.key\nnode_modules/\ndist/\n__pycache__/\n.venv/\ntest-results/\nplaywright-report/\n*.sqlite*\n"
    for name, data in files.items():
        target = destination / name
        if not target.resolve().is_relative_to(destination) or target.is_symlink() or target.is_junction():
            raise ValueError(f"Unsafe refresh target: {name}")
        if target.exists() and name not in manifest["files"]:
            raise ValueError(f"Untracked package file would be overwritten: {name}")
        # Immutable evidence may be added once, never replaced with new results.
        if target.exists() and name not in {"reports/FINAL_HANDOFF.md", "README.md"} and target.read_bytes() != data:
            raise ValueError(f"Recorded evidence changed; refresh refused: {name}")
    for name, data in files.items():
        target = destination / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        manifest["files"][name] = pins(data)
    if "artifacts/" + CORPUS_ARCHIVE in files:
        manifest["corpus_archive"] = {"path": "artifacts/" + CORPUS_ARCHIVE, **pins(files["artifacts/" + CORPUS_ARCHIVE])}
        manifest["external_dependencies"] = [x for x in manifest["external_dependencies"] if x != "matching live corpus"]
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return {"destination": str(destination), "files": len(manifest["files"]) + 1, "corpus_archive": manifest.get("corpus_archive")}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--thesis", type=Path, default=Path("C:/PROJECT/GP-thesis-release-clean-v1"))
    parser.add_argument("--destination", type=Path, default=Path("C:/PROJECT/GP-final-demo"))
    parser.add_argument("--finalize", action="store_true", help="Refresh pinned generated summary files and add whitelisted evidence")
    args = parser.parse_args()
    result = finalize_package(args.repo, args.destination) if args.finalize else export(args.repo, args.thesis, args.destination)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
