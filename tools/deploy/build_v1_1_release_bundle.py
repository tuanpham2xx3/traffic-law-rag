"""Build a self-contained, secret-free Traffic-RAG v1.1 deployment bundle."""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import tarfile
import time
from pathlib import Path
from typing import Any

from traffic_rag.corpus_release import sha256_file, validate_release


FORBIDDEN_PATH_SEGMENTS = frozenset(
    {
        ".git",
        ".wrangler",
        "node_modules",
        "__pycache__",
        ".venv",
        "venv",
        ".pytest_cache",
        "secrets",
        "state",
    }
)
FORBIDDEN_SUFFIXES = (".pem", ".key", ".sqlite", ".sqlite3", ".db")
FORBIDDEN_ENV_MARKERS = ("keys.env", "secrets.env", "test.env", "production.env")
ALLOWED_TEMPLATE_SUFFIXES = (".example", ".template")


def is_forbidden_path(rel_posix: str) -> str | None:
    """Return a rejection reason if a relative POSIX path could leak secrets or bloat."""
    normalized = rel_posix.replace("\\", "/").lstrip("/")
    while normalized.startswith("./"):
        normalized = normalized[2:]
    normalized = normalized.lstrip("/")
    if not normalized:
        return "empty path"
    parts = [part for part in normalized.split("/") if part]
    for part in parts[:-1] + [parts[-1]]:
        if part in FORBIDDEN_PATH_SEGMENTS:
            return f"forbidden segment '{part}'"

    name_lower = parts[-1].lower()
    if "locked-test" in name_lower or "locked_test" in name_lower:
        return "locked-test artifacts must never be packaged"
    if name_lower.endswith(FORBIDDEN_SUFFIXES):
        return f"forbidden key/database suffix in '{parts[-1]}'"
    if name_lower == ".env":
        return "live .env file must never be packaged"
    if name_lower.endswith(".env") and not name_lower.endswith((".env.example", ".env.template")):
        return f"non-template env file '{parts[-1]}' is forbidden"
    if any(marker in name_lower for marker in FORBIDDEN_ENV_MARKERS) and not name_lower.endswith(ALLOWED_TEMPLATE_SUFFIXES):
        return f"secret/test/production env file '{parts[-1]}' is forbidden"
    return None


def verify_onnx_manifest(model_dir: Path, *, require_weights: bool = True) -> dict[str, Any]:
    """Validate files listed in models/legal-reranker-int8/MANIFEST.json.

    When ``require_weights=False``, tracked metadata files and ``MANIFEST.json``
    checksums are strictly verified, while gitignored large weight/tokenizer
    artifacts (``*.onnx``, ``tokenizer.json``) are verified if present on disk.
    """
    manifest_path = model_dir / "MANIFEST.json"
    if not manifest_path.is_file():
        raise FileNotFoundError(f"Missing ONNX manifest: {manifest_path}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    files = manifest.get("files") or []
    if not isinstance(files, list) or not files:
        raise ValueError(f"MANIFEST.json contains no files: {manifest_path}")

    verified_files: list[dict[str, Any]] = []
    model_file = str(manifest.get("model_file") or "model-int8.onnx")
    model_sha256 = ""
    model_size_bytes = 0
    weights_present = True
    optional_weight_names = {model_file, "tokenizer.json"}

    for entry in files:
        rel = str(entry["path"])
        target = model_dir / rel
        expected_size = int(entry["size_bytes"])
        expected_sha = str(entry["sha256"])
        if rel == model_file:
            model_sha256 = expected_sha
            model_size_bytes = expected_size

        is_optional_weight = (not require_weights) and (
            rel in optional_weight_names or rel.lower().endswith(".onnx")
        )
        if not target.is_file():
            if is_optional_weight:
                weights_present = False
                continue
            raise FileNotFoundError(f"Missing ONNX package file: {target}")

        actual_size = target.stat().st_size
        if actual_size != expected_size:
            raise ValueError(f"Size mismatch for {rel}: {actual_size} != {expected_size}")
        actual_sha = sha256_file(target)
        if actual_sha.lower() != expected_sha.lower():
            raise ValueError(f"SHA-256 mismatch for {rel}: {actual_sha} != {expected_sha}")
        verified_files.append({"path": rel, "size_bytes": actual_size, "sha256": actual_sha})

    if not model_sha256:
        raise ValueError(f"Model file '{model_file}' missing from {manifest_path}")

    return {
        "schema_version": str(manifest.get("schema_version") or ""),
        "model_id": str(manifest.get("model_id") or "legal-reranker-int8"),
        "model_file": model_file,
        "model_sha256": model_sha256,
        "model_size_bytes": model_size_bytes,
        "file_count": len(files),
        "verified_count": len(verified_files),
        "weights_present": weights_present,
        "files": verified_files,
    }


def _collect_allowlisted_files(repo_root: Path, *, onnx_info: dict[str, Any], corpus_manifest: dict[str, Any]) -> list[tuple[Path, str]]:
    """Collect the exact minimal production file set for Traffic-RAG v1.1."""
    selected: dict[str, Path] = {}

    def add_file(rel_posix: str, *, required: bool = True) -> None:
        src = repo_root / rel_posix
        if not src.is_file():
            if required:
                raise FileNotFoundError(f"Required deploy file missing: {src}")
            return
        selected[rel_posix] = src

    def add_tree(rel_dir: str, *, suffixes: tuple[str, ...] | None = None, required: bool = True) -> None:
        base = repo_root / rel_dir
        if not base.is_dir():
            if required:
                raise FileNotFoundError(f"Required deploy directory missing: {base}")
            return
        for path in sorted(base.rglob("*")):
            if not path.is_file():
                continue
            rel_posix = path.relative_to(repo_root).as_posix()
            if "__pycache__" in path.parts:
                continue
            if suffixes is not None and path.suffix.lower() not in suffixes:
                continue
            reason = is_forbidden_path(rel_posix)
            if reason is not None:
                continue
            selected[rel_posix] = path

    # 1. Root metadata & env example
    for rel in ("pyproject.toml", "README.md", ".env.example"):
        add_file(rel, required=True)

    # 2. Core backend runtime and chunking packages
    add_tree("traffic_rag", suffixes=(".py", ".json", ".yaml", ".yml"))
    add_tree("traffic_corpus", suffixes=(".py",))

    # 3. Minimal runtime helper tools required by preflight/transition/ops scripts
    for rel in (
        "tools/__init__.py",
        "tools/eval/tt30_transition_predicate.py",
        "tools/ops/__init__.py",
        "tools/ops/backup_health_check.py",
        "tools/ops/be11_history_smoke.py",
        "tools/ops/be12a_product_smoke.py",
        "tools/ops/be_live_migration_verify.sql",
        "tools/ops/corpus_release.py",
        "tools/ops/supabase_backup.py",
        "tools/ops/supabase_fetch_backup.py",
        "tools/ops/supabase_restore_drill.py",
    ):
        add_file(rel, required=True)
    add_file("tools/eval/__init__.py", required=False)

    # 4. Strict non-secret config allowlist
    for rel in (
        "config/clarification_intents.yaml",
        "config/gemini.usage-profiles.json",
        "config/commercial/catalog.json",
        "config/gemini.keys.env.example",
    ):
        add_file(rel, required=True)

    # 5. Deployment scripts, systemd/supervisor templates, and runbook
    add_file("deploy/DEPLOY_V1_1.md", required=False)
    add_tree("deploy/daytona")
    add_tree("deploy/backup")
    add_tree("deploy/promotion")
    add_file("deploy/cloudflare/deadman-worker.js", required=True)
    add_file("deploy/cloudflare/README.md", required=True)

    # 6. Supabase migrations
    add_tree("supabase/migrations", suffixes=(".sql",))

    # 7. Validated runtime corpus files
    corpus_rel_dir = "data/laws/runtime/corpus/current"
    add_file(f"{corpus_rel_dir}/corpus-manifest.json", required=True)
    for entry in corpus_manifest.get("files") or []:
        add_file(f"{corpus_rel_dir}/{entry['path']}", required=True)

    # 8. Verified canonical ONNX INT8 reranker files
    model_rel_dir = "models/legal-reranker-int8"
    add_file(f"{model_rel_dir}/MANIFEST.json", required=True)
    for entry in onnx_info.get("files") or []:
        add_file(f"{model_rel_dir}/{entry['path']}", required=True)

    # 9. Built frontend bundle & Vercel SPA config
    add_tree("frontend/dist")
    for rel in ("frontend/vercel.json", "frontend/.env.example", "frontend/package.json"):
        add_file(rel, required=True)

    items = sorted(((src, rel) for rel, src in selected.items()), key=lambda pair: pair[1])
    for _, rel in items:
        reason = is_forbidden_path(rel)
        if reason is not None:
            raise ValueError(f"Secret/bloat guard blocked '{rel}': {reason}")
    return items


def _git_head_short(repo_root: Path) -> str:
    try:
        res = subprocess.run(
            ["git", "rev-parse", "--short=8", "HEAD"],
            cwd=repo_root,
            capture_output=True,
            text=True,
            check=False,
        )
        return res.stdout.strip() if res.returncode == 0 else ""
    except OSError:
        return ""


def build_release_bundle(
    repo_root: Path,
    output_dir: Path,
    *,
    release_version: str = "v1.1.1",
    create_tarball: bool = True,
) -> dict[str, Any]:
    """Validate corpus, ONNX manifest, and frontend dist, then stage and tar the deploy bundle."""
    repo_root = Path(repo_root).resolve()
    output_dir = Path(output_dir).resolve()

    corpus_dir = repo_root / "data" / "laws" / "runtime" / "corpus" / "current"
    corpus_manifest = validate_release(corpus_dir)

    onnx_dir = repo_root / "models" / "legal-reranker-int8"
    onnx_info = verify_onnx_manifest(onnx_dir)

    frontend_index = repo_root / "frontend" / "dist" / "index.html"
    if not frontend_index.is_file():
        raise FileNotFoundError(
            f"Missing built frontend bundle at {frontend_index}. Run 'npm run build' in frontend/ first."
        )

    files = _collect_allowlisted_files(repo_root, onnx_info=onnx_info, corpus_manifest=corpus_manifest)

    staging_dir = output_dir / "staging"
    if staging_dir.exists():
        shutil.rmtree(staging_dir)
    staging_dir.mkdir(parents=True, exist_ok=True)

    total_staged_bytes = 0
    for src, rel_posix in files:
        reason = is_forbidden_path(rel_posix)
        if reason is not None:
            raise ValueError(f"Secret/bloat guard blocked staging '{rel_posix}': {reason}")
        dest = staging_dir / rel_posix
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dest)
        total_staged_bytes += dest.stat().st_size

    manifest: dict[str, Any] = {
        "schema_version": "traffic-rag-release-bundle-v1",
        "release_version": release_version,
        "git_commit": _git_head_short(repo_root),
        "created_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "corpus": {
            "schema_version": corpus_manifest.get("schema_version"),
            "corpus_version": corpus_manifest.get("corpus_version"),
            "fingerprint": corpus_manifest.get("fingerprint"),
        },
        "onnx_model": {
            "model_id": onnx_info["model_id"],
            "model_file": onnx_info["model_file"],
            "model_sha256": onnx_info["model_sha256"],
            "model_size_bytes": onnx_info["model_size_bytes"],
            "file_count": onnx_info["file_count"],
        },
        "staged_file_count": len(files),
        "total_staged_bytes": total_staged_bytes,
        "tarball_file": None,
        "tarball_bytes": None,
        "tarball_sha256": None,
    }

    staging_manifest_path = staging_dir / "RELEASE_MANIFEST.json"
    staging_manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    tarball_name = "traffic-rag-v1.1-deploy.tar.gz"
    if create_tarball:
        tarball_path = output_dir / tarball_name
        with tarfile.open(tarball_path, "w:gz") as archive:
            for _, rel_posix in files:
                archive.add(staging_dir / rel_posix, arcname=rel_posix, recursive=False)
            archive.add(staging_manifest_path, arcname="RELEASE_MANIFEST.json", recursive=False)
        manifest["tarball_file"] = tarball_name
        manifest["tarball_bytes"] = tarball_path.stat().st_size
        manifest["tarball_sha256"] = sha256_file(tarball_path)

    out_manifest_path = output_dir / "RELEASE_MANIFEST.json"
    out_manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build clean Traffic-RAG v1.1 production deployment tarball.")
    parser.add_argument("--repo-root", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--output-dir", type=Path, default=Path("output/deploy-v1.1"))
    parser.add_argument("--release-version", default="v1.1.1")
    parser.add_argument("--no-tarball", action="store_true")
    args = parser.parse_args(argv)

    manifest = build_release_bundle(
        args.repo_root,
        args.output_dir,
        release_version=args.release_version,
        create_tarball=not args.no_tarball,
    )
    print(json.dumps(manifest, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
