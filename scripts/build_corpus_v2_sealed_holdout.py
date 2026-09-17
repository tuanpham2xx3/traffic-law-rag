"""Build and verify the corpus-v2 sealed holdout without profile leakage."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys
from typing import Any

import yaml

# Direct script execution otherwise prefers an editable install from the old
# GP worktree.  Pin imports to this script's repository before project imports.
REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from traffic_corpus.chunking.bm25 import build_bm25_index
from traffic_rag.query_understanding.legal_evidence_profiles import PROFILES
from traffic_rag.runtime.retriever import _resolve_target_chunk_ids, load_jsonl

if REPO_ROOT not in Path(sys.modules["traffic_rag.runtime.retriever"].__file__).resolve().parents:
    raise RuntimeError("workspace isolation failure: traffic_rag was imported from another worktree")


DEFAULT_SOURCE = Path("data/laws/workspace_v2/eval/gold_v2_legacy_import/test.yaml")
DEFAULT_DECISIONS = Path(
    "data/laws/workspace_v2/eval/gold_v2_gemini_audit_remapped_20260916/decisions.jsonl"
)
DEFAULT_CORPUS = Path(
    "data/laws/workspace_v2/build/gold_audit_20260916/candidate/corpus_v1_chunks.jsonl"
)
DEFAULT_OUT_DIR = Path("data/laws/workspace_v2/eval/sealed_holdout_v1")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def case_citations(case: dict[str, Any]) -> set[str]:
    citations = set(map(str, case.get("expected_citations") or []))
    citations.update(map(str, case.get("relevant_chunk_ids") or []))
    for fact in case.get("required_facts") or []:
        if isinstance(fact, dict):
            citations.update(map(str, fact.get("supported_by") or []))
    for unit in case.get("answer_units") or []:
        if isinstance(unit, dict):
            citations.update(map(str, unit.get("supported_by") or []))
    return {citation for citation in citations if citation}


def load_decisions(path: Path) -> dict[str, dict[str, Any]]:
    decisions: dict[str, dict[str, Any]] = {}
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                row = json.loads(line)
                decisions[str(row["id"])] = row
    return decisions


def resolved_profile_targets(index: dict[str, Any]) -> set[str]:
    targets: set[str] = set()
    for profile in PROFILES:
        targets.update(_resolve_target_chunk_ids(index, list(profile.target_chunk_ids)))
    return targets


def select_cases(
    cases: list[dict[str, Any]],
    *,
    decisions: dict[str, dict[str, Any]],
    corpus_ids: set[str],
    profile_targets: set[str],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    selected: list[dict[str, Any]] = []
    excluded: list[dict[str, Any]] = []
    for case in cases:
        case_id = str(case.get("id") or "")
        citations = case_citations(case)
        reasons: list[str] = []
        if str((decisions.get(case_id) or {}).get("verdict") or "") != "pass":
            reasons.append("gemini_review_not_pass")
        if bool(case.get("answerable", True)) and not citations:
            reasons.append("answerable_case_without_citation")
        if citations - corpus_ids:
            reasons.append("citation_missing_from_corpus_v2")
        if citations & profile_targets:
            reasons.append("evidence_profile_target_overlap")
        if reasons:
            excluded.append({"id": case_id, "reasons": reasons})
        else:
            selected.append(case)
    return selected, excluded


def build(args: argparse.Namespace) -> dict[str, Any]:
    source_payload = yaml.safe_load(args.source.read_text(encoding="utf-8"))
    cases = list(source_payload.get("cases") or [])
    decisions = load_decisions(args.decisions)
    chunks = load_jsonl(args.corpus)
    index = build_bm25_index(chunks)
    corpus_ids = {str(row.get("chunk_id") or "") for row in chunks}
    profile_targets = resolved_profile_targets(index)
    selected, excluded = select_cases(
        cases,
        decisions=decisions,
        corpus_ids=corpus_ids,
        profile_targets=profile_targets,
    )
    if not selected:
        raise SystemExit("no eligible holdout cases")

    args.out_dir.mkdir(parents=True, exist_ok=True)
    holdout_path = args.out_dir / "holdout.yaml"
    payload = {
        "schema_version": "2.0",
        "dataset_version": "corpus-v2-sealed-holdout-v1",
        "sealed": True,
        "cases": selected,
    }
    holdout_path.write_text(
        yaml.safe_dump(payload, allow_unicode=True, sort_keys=False, width=120),
        encoding="utf-8",
        newline="\n",
    )
    manifest = {
        "schema_version": "corpus-v2-holdout-manifest-v1",
        "sealed": True,
        "policy": "Never tune retrieval, parser, profiles, or prompts against this holdout.",
        "source_split": str(args.source),
        "source_sha256": sha256_file(args.source),
        "decisions_sha256": sha256_file(args.decisions),
        "corpus_path": str(args.corpus),
        "corpus_sha256": sha256_file(args.corpus),
        "holdout_sha256": sha256_file(holdout_path),
        "source_case_count": len(cases),
        "holdout_case_count": len(selected),
        "answerable_count": sum(bool(case.get("answerable", True)) for case in selected),
        "refusal_count": sum(not bool(case.get("answerable", True)) for case in selected),
        "profile_target_overlap_count": 0,
        "excluded": excluded,
    }
    (args.out_dir / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    return manifest


def check(args: argparse.Namespace) -> dict[str, Any]:
    holdout_path = args.out_dir / "holdout.yaml"
    manifest_path = args.out_dir / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    payload = yaml.safe_load(holdout_path.read_text(encoding="utf-8"))
    cases = list(payload.get("cases") or [])
    chunks = load_jsonl(args.corpus)
    index = build_bm25_index(chunks)
    overlap = sorted(
        {citation for case in cases for citation in case_citations(case)}
        & resolved_profile_targets(index)
    )
    checks = {
        "sealed": payload.get("sealed") is True,
        "holdout_hash_matches": sha256_file(holdout_path) == manifest.get("holdout_sha256"),
        "corpus_hash_matches": sha256_file(args.corpus) == manifest.get("corpus_sha256"),
        "case_count_matches": len(cases) == manifest.get("holdout_case_count"),
        "profile_target_overlap_zero": not overlap,
    }
    report = {"passed": all(checks.values()), "checks": checks, "overlap": overlap}
    if not report["passed"]:
        raise SystemExit(json.dumps(report, ensure_ascii=False))
    return report


def parser() -> argparse.ArgumentParser:
    result = argparse.ArgumentParser(description=__doc__)
    result.add_argument("mode", choices=("build", "check"))
    result.add_argument("--source", type=Path, default=DEFAULT_SOURCE)
    result.add_argument("--decisions", type=Path, default=DEFAULT_DECISIONS)
    result.add_argument("--corpus", type=Path, default=DEFAULT_CORPUS)
    result.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    return result


def main() -> int:
    args = parser().parse_args()
    report = build(args) if args.mode == "build" else check(args)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
