"""Build the deterministic, secret-free RF15 preflight release manifest."""
from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path
from typing import Any

from traffic_eval.rf15_coverage.execution_contract import (
    build_canonical_text_tree,
    load_jsonl,
    sha256_canonical_text_file,
    write_text_lf,
)
from traffic_eval.rf15_coverage.release_identity import rf15_release_tuple_sha256
from traffic_rag.query_understanding.legal_evidence_profiles import APPLICABILITY_RULES, PROFILES
from traffic_rag.runtime import PROMPT_VERSION, RUNTIME_VERSION
from traffic_rag.runtime.gemini import DEFAULT_MODEL_ID


ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "data/laws/eval/rf15/fixtures/rf15_v2_corpus_300.candidates.jsonl"
CONTRACT = ROOT / "data/laws/eval/rf15/fixtures/rf15_v2_corpus_300.contract.jsonl"
PROMOTION = ROOT / "data/laws/eval/rf15/fixtures/rf15_v2_corpus_300.contract.promotion-manifest.json"
PROFILE_REGISTRY = ROOT / "traffic_rag/query_understanding/legal_evidence_profiles.py"
CORPUS_MANIFEST = ROOT / "data/laws/runtime/corpus/current/corpus-manifest.json"
OUT = ROOT / "data/laws/eval/rf15/fixtures/rf15_release_manifest.json"


def _relative(path: Path, root: Path) -> str:
    return path.resolve().relative_to(root.resolve()).as_posix()


def _git_head(root: Path) -> str:
    return subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=root,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


def build_manifest(
    *,
    root: Path = ROOT,
    fixture: Path = FIXTURE,
    contract: Path = CONTRACT,
    promotion: Path = PROMOTION,
    profile_registry: Path = PROFILE_REGISTRY,
    corpus_manifest: Path = CORPUS_MANIFEST,
    git_commit: str | None = None,
) -> dict[str, Any]:
    fixture_rows = load_jsonl(fixture)
    contract_rows = load_jsonl(contract)
    promotion_payload = json.loads(promotion.read_text(encoding="utf-8"))
    corpus_payload = json.loads(corpus_manifest.read_text(encoding="utf-8"))
    corpus_files = corpus_payload.get("files")
    if (
        not isinstance(corpus_files, list)
        or not corpus_files
        or any(
            not isinstance(item, dict)
            or not isinstance(item.get("path"), str)
            or not item["path"].strip()
            for item in corpus_files
        )
    ):
        raise ValueError("runtime corpus manifest has an invalid file inventory")
    corpus_paths = [
        item["path"]
        for item in corpus_files
    ]
    corpus_tree = build_canonical_text_tree(corpus_manifest.parent, corpus_paths)
    fixture_sha = sha256_canonical_text_file(fixture)
    contract_sha = sha256_canonical_text_file(contract)
    if promotion_payload.get("fixture_sha256") != fixture_sha:
        raise ValueError("promotion manifest is not pinned to the canonical fixture")
    if promotion_payload.get("approved_count") != len(contract_rows):
        raise ValueError("promotion manifest approved count does not match contract")
    manifest = {
        "schema_version": "rf15-release-manifest-v3",
        "release_state": "preflight_only",
        "git_commit": git_commit or _git_head(root),
        "hash_mode": "canonical_lf_sha256",
        "fixture": {
            "path": _relative(fixture, root),
            "sha256": fixture_sha,
            "case_count": len(fixture_rows),
        },
        "contract": {
            "path": _relative(contract, root),
            "sha256": contract_sha,
            "case_count": len(contract_rows),
        },
        "promotion_manifest": {
            "path": _relative(promotion, root),
            "sha256": sha256_canonical_text_file(promotion),
            "approved_count": int(promotion_payload.get("approved_count") or 0),
        },
        "profile_registry": {
            "path": _relative(profile_registry, root),
            "sha256": sha256_canonical_text_file(profile_registry),
            "profile_count": len(PROFILES),
            "applicability_rule_count": len(APPLICABILITY_RULES),
        },
        "runtime_corpus": {
            "manifest_path": _relative(corpus_manifest, root),
            "manifest_sha256": sha256_canonical_text_file(corpus_manifest),
            "release_id": corpus_payload.get("corpus_version"),
            "fingerprint": corpus_payload.get("fingerprint"),
            "content_tree": corpus_tree,
            "chunks_sha256": next(
                (
                    item.get("sha256")
                    for item in corpus_payload.get("files", [])
                    if item.get("path") == "corpus_v1_chunks.jsonl"
                ),
                None,
            ),
        },
        "runtime": {
            "runtime_version": RUNTIME_VERSION,
            "prompt_version": PROMPT_VERSION,
            "default_model_id": DEFAULT_MODEL_ID,
        },
        "required_controls": {
            "rf11_legal_location_only": True,
            "rollback_retriever": "bm25_safe_router",
            "canary_state": "disabled_pending_holdout_and_live_drill",
        },
        "legal_approval": {
            "status": "required_before_canary",
            "review_refs_required": True,
        },
    }
    manifest["release_tuple_sha256"] = rf15_release_tuple_sha256(manifest)
    return manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=OUT)
    parser.add_argument("--git-commit")
    args = parser.parse_args(argv)
    payload = build_manifest(git_commit=args.git_commit)
    write_text_lf(args.out, json.dumps(payload, ensure_ascii=False, indent=2) + "\n")
    print(
        json.dumps(
            {
                "decision": "rf15_release_manifest_built",
                "fixture_case_count": payload["fixture"]["case_count"],
                "contract_case_count": payload["contract"]["case_count"],
                "git_commit": payload["git_commit"],
            },
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
