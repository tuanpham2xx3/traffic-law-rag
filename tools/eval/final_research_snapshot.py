"""Create-only, byte-preserving research snapshot; never a deploy/release builder.

Plan is read-only. Copy requires an explicit saved plan and --execute, after the
coordinator freezes the campaign. No provider, browser, SSH or deployment imports.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path, PurePosixPath

DESTINATION = Path("C:/PROJECT/GP-thesis-release-clean-v1/research/final-acceptance-2026-10-04-v1")
CORPUS = "reports/v83-quality-improvement/production-corpus/corpus_v1_chunks.jsonl"
CORPUS_SHA = "f32e3c3adb2ae04fbc9654bfcc18ca7d952cde4a0054d99b00e4ab34aed63a9e"
EXTRAS = (
    CORPUS, "evals/gold/dev.yaml", "evals/gold/validation.yaml",
    "frontend/e2e/fixtures/live-gold-cases.expanded-v83.json",
    "docs/06-campaigns/end-to-end-final-acceptance-plan-2026-10-04.md",
    "docs/09-thesis-demo/final-acceptance-method-notes-2026-10-04.md",
    "docs/09-thesis-demo/quality-experiment-log-2026-10-04.md",
    "tools/eval/final_acceptance_prepare.py", "tools/eval/final_control_fixture.py",
    "tools/eval/final_grounded_shadow.py", "tools/eval/final_grounded_score.py",
    "tools/eval/final_shadow_usage.py", "tools/eval/completeness_shadow.py",
    "tools/eval/benchmark_reranker_ab.py", "tools/eval/final_research_snapshot.py",
    "traffic_rag/runtime/scoped_numeric_audit.py", "traffic_rag/runtime/semantic_coverage.py",
    "tests/test_final_acceptance_prepare.py", "tests/test_final_control_fixture.py",
    "tests/test_final_grounded_shadow.py", "tests/test_final_grounded_score.py",
    "tests/test_final_shadow_usage.py", "tests/test_completeness_shadow.py",
    "tests/test_reranker_ab_benchmark.py", "tests/test_scoped_numeric_audit.py",
    "tests/test_semantic_coverage.py", "tests/test_final_research_snapshot.py",
    "traffic_rag/runtime/answer_completeness.py", "traffic_rag/runtime/proposition_review.py",
    "tests/test_answer_completeness.py", "tests/test_proposition_review.py",
    "tools/eval/completeness_fixture.py", "tests/test_completeness_fixture.py",
    "tools/eval/deterministic_draft_partition.py", "tests/test_deterministic_draft_partition.py",
    "tools/eval/prepare_deterministic_support.py", "tests/test_prepare_deterministic_support.py",
    "tools/eval/proposition_scope_replay.py", "tests/test_proposition_scope_replay.py",
    "tools/eval/proposition_shadow.py", "tests/test_proposition_shadow.py",
    "tools/eval/proposition_numeric_report.py", "tests/test_proposition_numeric_report.py",
    "tools/eval/final_pdf_inventory.py", "tests/test_final_pdf_inventory.py",
    "tools/eval/verify_public_pdf_objects.py", "tests/test_verify_public_pdf_objects.py",
    "tools/deploy/pdf_mapping_patch.py", "tests/test_pdf_mapping_patch.py",
)
OPTIONAL_EXTRAS = (
    'traffic_rag/runtime/answer_completeness.py', 'traffic_rag/runtime/proposition_review.py',
    'tools/eval/completeness_fixture.py', 'tools/eval/deterministic_draft_partition.py',
    'tools/eval/prepare_deterministic_support.py', 'tools/eval/proposition_scope_replay.py',
    'tools/eval/proposition_shadow.py', 'tools/eval/proposition_numeric_report.py',
    'tools/eval/final_hotfix_verify.py', 'tools/deploy/pdf_mapping_patch.py',
    'tools/deploy/pdf_mapping_startup_diagnostic.py', 'traffic_rag/storage/sqlite.py',
    'tests/test_answer_completeness.py', 'tests/test_proposition_review.py',
    'tests/test_completeness_fixture.py', 'tests/test_deterministic_draft_partition.py',
    'tests/test_prepare_deterministic_support.py', 'tests/test_proposition_scope_replay.py',
    'tests/test_proposition_shadow.py', 'tests/test_proposition_numeric_report.py',
    'tests/test_pdf_mapping_patch.py', 'tests/test_final_hotfix_verify.py',
    'tests/production/test_retention_retained_foreign_keys.py',
)
DENIED_PARTS = {".env", "auth", "browser", "cache", "__pycache__", "traces", "trace", "cookies", "credentials"}
SECRET_PATTERNS = (
    rb"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----",
    rb"(?i)Bearer\s+[A-Za-z0-9._~-]{16,}",
    rb"(?i)(?:api[_-]?key|access[_-]?token|refresh[_-]?token|client[_-]?secret|password)\s*[\"']?\s*[:=]\s*[\"'][^\"'\r\n]{12,}[\"']",
)
README = """# Final acceptance research snapshot

This is an immutable research evidence snapshot, NOT a standalone deployable or
accepted release. Original provenance paths and hashes inside artifacts are
preserved verbatim; absolute remote paths are historical attestations, not local
files. Runtime dependencies, FE, model weights, PDF binaries and credentials are
not included. Historical, shadow and fresh results must not be conflated.

manifest.json maps each original path to an identical copied file and SHA-256.
Use final_research_snapshot.py verify --destination <this folder> to check copies.
This verifies byte integrity, not legal validity or completion of acceptance gates.
No original files, serving configuration or existing clean application were moved.
"""


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def allowed(relative: str) -> bool:
    path = PurePosixPath(relative)
    if path.is_absolute() or ".." in path.parts or "\\" in relative or ":" in relative:
        return False
    if any(p.lower() in DENIED_PARTS or p.lower().startswith(".env") for p in path.parts):
        return False
    if path.suffix.lower() in {".pem", ".key", ".har", ".log"}:
        return False
    if relative in EXTRAS or relative in OPTIONAL_EXTRAS:
        return True
    return (len(path.parts) >= 3 and path.parts[:2] == ("reports", "final-acceptance")
            and path.parts[2] in {"STATUS.md", "ITERATION_CLOSEOUT.md", "E0", "E1", "E2", "E4", "E5"}
            and path.suffix in {".json", ".jsonl", ".md"})


def public_bytes(path: Path) -> bytes:
    data = path.read_bytes()
    for pattern in SECRET_PATTERNS:
        if re.search(pattern, data):
            raise ValueError("Possible credential content; exclude/redact source before packaging")
    return data


def safe_source(root: Path, relative: str) -> Path:
    if not allowed(relative):
        raise ValueError(f"Not allowlisted: {relative}")
    path = root / relative
    # Reject symlinks/junction escapes, even when their target remains in root.
    if any(p.is_symlink() for p in [path, *path.parents] if p != root.parent):
        raise ValueError("Symlink sources are forbidden")
    if not path.resolve().is_relative_to(root.resolve()) or not path.is_file():
        raise ValueError(f"Missing or escaped source: {relative}")
    return path


def make_plan(root: Path, paths: list[str] | None = None) -> dict:
    root = root.resolve()
    excluded_campaign_artifacts = 0
    if paths is None:
        paths = list(EXTRAS)
        paths += [p for p in OPTIONAL_EXTRAS if (root/p).is_file()]
        campaign = root / "reports/final-acceptance"
        for p in campaign.rglob('*'):
            if not p.is_file():
                continue
            relative=p.relative_to(root).as_posix()
            if allowed(relative):
                paths.append(relative)
            else:
                # Binaries, logs and denied credential/browser paths are not
                # research evidence. Explicitly requested unsafe paths still fail.
                excluded_campaign_artifacts += 1
    entries = []
    for relative in sorted(set(paths)):
        data = public_bytes(safe_source(root, relative))
        if relative == CORPUS:
            if sha(data) != CORPUS_SHA or len(data.splitlines()) != 5612:
                raise ValueError("Corpus differs from pinned public 5612-chunk source")
        entries.append({"original_path": relative, "original_absolute_path": str(root / relative),
                        "copied_path": "evidence/" + relative, "sha256": sha(data), "bytes": len(data)})
    return {"version": "final-research-snapshot-plan-v1", "research_only": True,
            "accepted_release": False, "source_root": str(root), "files": entries,
            "selection_counts": {"selected_files":len(entries), "selected_bytes":sum(e['bytes'] for e in entries),
                                 "excluded_campaign_artifacts":excluded_campaign_artifacts},
            "provenance_policy": "Copy bytes verbatim; retain original paths and hashes inside artifacts."}


def copy_plan(plan: dict, destination: Path) -> dict:
    if plan.get("version") != "final-research-snapshot-plan-v1" or not plan.get("research_only"):
        raise ValueError("Invalid research plan")
    root = Path(plan["source_root"]).resolve()
    seen = set()
    # Validate every byte before creating destination, including tampered plan paths.
    for row in plan["files"]:
        relative = row["original_path"]
        if relative in seen or row["copied_path"] != "evidence/" + relative:
            raise ValueError("Duplicate or unsafe copy path")
        seen.add(relative)
        data = public_bytes(safe_source(root, relative))
        if sha(data) != row["sha256"] or len(data) != row["bytes"]:
            raise ValueError(f"Source changed after freeze: {relative}")
        if relative == CORPUS and (sha(data) != CORPUS_SHA or len(data.splitlines()) != 5612):
            raise ValueError("Wrong corpus")
    destination.mkdir(parents=True, exist_ok=False)
    for row in plan["files"]:
        target = destination / row["copied_path"]
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as stream:
            stream.write(public_bytes(safe_source(root, row["original_path"])))
    manifest = {**plan, "version": "final-research-snapshot-v1", "destination": str(destination.resolve()),
                "plan_sha256": sha(json.dumps(plan, ensure_ascii=False, sort_keys=True).encode()),
                "readme_sha256": sha(README.encode())}
    (destination / "README.md").write_text(README, encoding="utf-8", newline="\n")
    with (destination / "manifest.json").open("x", encoding="utf-8") as stream:
        json.dump(manifest, stream, ensure_ascii=False, indent=2)
    verify(destination)
    return manifest


def verify(destination: Path) -> dict:
    manifest = json.loads((destination / "manifest.json").read_text(encoding="utf-8"))
    if manifest.get("version") != "final-research-snapshot-v1" or manifest.get("accepted_release") is not False:
        raise ValueError("Wrong snapshot manifest")
    seen = set()
    expected = {"README.md", "manifest.json"}
    for row in manifest["files"]:
        relative = row["original_path"]
        if not allowed(relative) or relative in seen or row["copied_path"] != "evidence/" + relative:
            raise ValueError("Unsafe manifest path")
        seen.add(relative)
        target = destination / row["copied_path"]
        if target.is_symlink() or not target.resolve().is_relative_to(destination.resolve()):
            raise ValueError("Escaped snapshot copy")
        data = public_bytes(target)
        if sha(data) != row["sha256"] or len(data) != row["bytes"]:
            raise ValueError(f"Copy checksum mismatch: {relative}")
        expected.add(row["copied_path"])
    if sha((destination / "README.md").read_bytes()) != manifest["readme_sha256"]:
        raise ValueError("README checksum mismatch")
    actual = {p.relative_to(destination).as_posix() for p in destination.rglob("*") if p.is_file()}
    if actual != expected:
        raise ValueError("Unexpected or missing snapshot files")
    return {"verified": True, "file_count": len(seen), "accepted_release": False}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("plan", "copy", "verify"))
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--plan", type=Path)
    parser.add_argument("--destination", type=Path, default=DESTINATION)
    parser.add_argument("--execute", action="store_true")
    args = parser.parse_args()
    if args.action == "plan":
        result = make_plan(args.root)
    elif args.action == "verify":
        result = verify(args.destination)
    else:
        if not args.execute or not args.plan:
            parser.error("copy requires --plan <frozen explicit plan.json> and --execute")
        result = copy_plan(json.loads(args.plan.read_text(encoding="utf-8")), args.destination)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
