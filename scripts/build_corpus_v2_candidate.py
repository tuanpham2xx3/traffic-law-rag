"""Build an isolated corpus-v2 candidate from the curated clean workspace.

The command deliberately excludes raw forms and pending table facts.  It never
writes to ``data/laws/chunks`` (the production corpus location).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

# Prefer this worktree over any editable install that still points at the old
# repository. This also makes ``py scripts/...`` and ``py -m scripts...`` agree.
REPO_ROOT = Path(__file__).resolve().parents[1]
repo_root_text = str(REPO_ROOT)
sys.path = [entry for entry in sys.path if entry != repo_root_text]
sys.path.insert(0, repo_root_text)

from embedding.embed_index import main as build_embedding_index
from traffic_corpus.chunking.bm25 import build_bm25_index, write_bm25
from traffic_corpus.chunking.__main__ import main as build_base_chunks
from traffic_corpus.chunking.lookup import build_lookup
from traffic_corpus.chunking.table_fact_chunks import build_review_index
from traffic_corpus.validity import apply_validity_metadata, load_validity_metadata, validate_validity_references


DEFAULT_WORKSPACE = Path("data/laws/workspace_v2")
DEFAULT_RUNTIME_VALIDITY = Path("data/laws/metadata/validity_overrides.runtime_v2.candidate.yaml")


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while block := handle.read(1024 * 1024):
            digest.update(block)
    return "sha256:" + digest.hexdigest()


def _load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _count_jsonl(path: Path) -> int:
    with path.open("r", encoding="utf-8") as handle:
        return sum(1 for line in handle if line.strip())


def _validate_workspace(workspace: Path, documents_root: Path | None = None) -> dict[str, Any]:
    documents_root = documents_root or (workspace / "documents")
    normative = documents_root / "normative"
    forms = documents_root / "forms_raw"
    facts = workspace / "documents" / "tables_semantic" / "approved_table_facts.jsonl"
    pending = workspace / "review" / "pending" / "table_facts_pending.jsonl"

    required = (normative, forms, facts, pending)
    missing = [str(path) for path in required if not path.exists()]
    if missing:
        raise FileNotFoundError(f"workspace-v2 is incomplete: {missing}")

    normative_files = sorted(normative.rglob("*.md"))
    if not normative_files:
        raise ValueError("workspace-v2 has no normative Markdown documents")
    for path in normative_files:
        text = path.read_text(encoding="utf-8")
        if "allowed_for_normative_index: true" not in text:
            raise ValueError(f"normative input is not approved for indexing: {path}")

    return {
        "normative_files": normative_files,
        "form_files": sorted(forms.rglob("*.md")),
        "facts": facts,
        "pending": pending,
    }


def build_candidate(
    *,
    workspace: Path,
    repo_root: Path,
    documents_root: Path | None = None,
    output_root: Path | None = None,
    validity_metadata_path: Path = DEFAULT_RUNTIME_VALIDITY,
) -> dict[str, Any]:
    documents_root = documents_root or (workspace / "documents")
    inputs = _validate_workspace(workspace, documents_root)
    build_root = output_root or (workspace / "build")
    base_dir = build_root / "base"
    candidate_dir = build_root / "candidate"

    exit_code = build_base_chunks(
        [
            "--input",
            str(documents_root / "normative"),
            "--out-dir",
            str(base_dir),
            "--repo-root",
            str(repo_root),
            "--skip-citation-quality",
            "--skip-validity-metadata",
        ]
    )
    if exit_code:
        raise RuntimeError(f"base chunk build failed with exit code {exit_code}")

    base_chunks = base_dir / "corpus_v1_chunks.jsonl"
    table_report = build_review_index(
        base_chunks=base_chunks,
        facts_path=inputs["facts"],
        out_dir=candidate_dir,
    )
    candidate_chunks = candidate_dir / "corpus_v1_chunks.jsonl"
    candidate_rows = [
        json.loads(line)
        for line in candidate_chunks.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    validity_metadata = load_validity_metadata(validity_metadata_path)
    validate_validity_references(validity_metadata, candidate_rows)
    candidate_rows = apply_validity_metadata(candidate_rows, validity_metadata)
    with candidate_chunks.open("w", encoding="utf-8", newline="\n") as handle:
        for row in candidate_rows:
            handle.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
    write_bm25(candidate_dir / "corpus_v1_bm25.json", build_bm25_index(candidate_rows))
    candidate_lookup = candidate_dir / "corpus_v1_lookup.json"
    candidate_lookup.write_text(
        json.dumps(build_lookup(candidate_rows), ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    candidate_stats = candidate_dir / "corpus_v1_stats.json"
    candidate_stats.write_text(
        json.dumps(
            {
                "chunks": len(candidate_rows),
                "base_chunks": table_report["base_chunks"],
                "table_fact_chunks": table_report["table_fact_chunks"],
            },
            ensure_ascii=False,
            indent=2,
            sort_keys=True,
        )
        + "\n",
        encoding="utf-8",
    )

    manifest = {
        "schema_version": "clean-corpus-candidate-v2",
        "production_data_modified": False,
        "workspace": workspace.as_posix(),
        "documents_root": documents_root.as_posix(),
        "normative_documents_included": len(inputs["normative_files"]),
        "forms_excluded": len(inputs["form_files"]),
        "approved_table_facts_included": _count_jsonl(inputs["facts"]),
        "pending_table_facts_excluded": _count_jsonl(inputs["pending"]),
        "base_chunks": table_report["base_chunks"],
        "table_fact_chunks": table_report["table_fact_chunks"],
        "total_chunks": table_report["total_chunks"],
        "candidate_chunks": candidate_chunks.as_posix(),
        "candidate_lookup": candidate_lookup.as_posix(),
        "candidate_stats": candidate_stats.as_posix(),
        "output_root": build_root.as_posix(),
        "candidate_chunks_sha256": _sha256(candidate_chunks),
        "embedding_input_field": "enriched_text when present, otherwise text",
        "validity_metadata": validity_metadata_path.as_posix(),
        "validity_verified_chunks": sum(row.get("effective_date_verified") is True for row in candidate_rows),
    }
    manifest_path = build_root / "candidate_manifest.json"
    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build the clean corpus-v2 chunk candidate.")
    parser.add_argument("--workspace", type=Path, default=DEFAULT_WORKSPACE)
    parser.add_argument("--documents-root", type=Path, default=None, help="Use an alternate reviewed documents/ root.")
    parser.add_argument("--out-root", type=Path, default=None, help="Isolated output directory for this candidate.")
    parser.add_argument("--repo-root", type=Path, default=REPO_ROOT)
    parser.add_argument("--validity-metadata", type=Path, default=DEFAULT_RUNTIME_VALIDITY)
    parser.add_argument("--embed", action="store_true", help="Also build the local multilingual-E5 cache.")
    parser.add_argument("--device", choices=("cpu", "cuda"), default=None)
    parser.add_argument("--local-files-only", action="store_true")
    args = parser.parse_args(argv)

    manifest = build_candidate(
        workspace=args.workspace,
        repo_root=args.repo_root,
        documents_root=args.documents_root,
        output_root=args.out_root,
        validity_metadata_path=args.validity_metadata,
    )
    if args.embed:
        embed_args = [
            "--chunks",
            manifest["candidate_chunks"],
            "--cache-dir",
            str(Path(manifest["output_root"]) / "vectors"),
            "--no-progress",
        ]
        if args.device:
            embed_args.extend(["--device", args.device])
        if args.local_files_only:
            embed_args.append("--local-files-only")
        embedding_exit = build_embedding_index(embed_args)
        if embedding_exit:
            raise RuntimeError(f"embedding build failed with exit code {embedding_exit}")

    print(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
