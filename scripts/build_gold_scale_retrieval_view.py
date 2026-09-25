"""Derive a fail-closed retrieval-only view from reviewed corpus-v2 Gold."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import yaml


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build_view(gold: dict, chunk_ids: set[str], *, answerable: bool = True) -> tuple[dict, dict]:
    cases = gold.get("cases") or []
    if len({case.get("id") for case in cases}) != len(cases):
        raise ValueError("Duplicate Gold case IDs")
    if not cases or any(case.get("status") != "human_reviewed_pilot" for case in cases):
        raise ValueError("Input must be a non-empty fully human-reviewed Gold set")
    answerable_cases = [case for case in cases if case.get("answerable") is True]
    unanswerable_cases = [case for case in cases if case.get("answerable") is False]
    if len(answerable_cases) + len(unanswerable_cases) != len(cases):
        raise ValueError("Every case must have a boolean answerable value")
    mismatched = [
        str(case.get("id")) for case in cases
        if (case.get("question_type") == "insufficient_context") != (case.get("answerable") is False)
    ]
    if mismatched:
        raise ValueError(f"Gold answerability/question_type mismatch: {mismatched}")
    selected = answerable_cases if answerable else unanswerable_cases
    excluded = unanswerable_cases if answerable else answerable_cases
    rows = []
    for case in selected:
        relevant = list(dict.fromkeys(str(cid) for cid in case.get("expected_citations") or []))
        if not relevant:
            raise ValueError(f"No expected citations: {case['id']}")
        missing = set(relevant) - chunk_ids
        if missing:
            raise ValueError(f"Missing citation chunks for {case['id']}: {sorted(missing)}")
        fact_citations = {str(cid) for fact in case.get("required_facts") or []
                          for cid in fact.get("supported_by") or []}
        if fact_citations - set(relevant):
            raise ValueError(f"Fact citation missing from expected_citations: {case['id']}")
        rows.append({
            "id": case["id"], "question": case["question"],
            "category": case.get("question_type") or "uncategorized",
            "expected_doc_ids": case.get("expected_doc_ids") or [],
            "relevant_chunk_ids": relevant,
        })
    view = {"schema_version": "gold-scale-retrieval-view-v1", "cases": rows}
    manifest = {"source_cases": len(cases), "retrieval_cases": len(rows),
                "selected_answerable": answerable,
                "selected_cases": len(selected),
                "excluded_cases": len(excluded),
                "excluded_answerable": len(answerable_cases) if not answerable else 0,
                "excluded_unanswerable": len(unanswerable_cases) if answerable else 0,
                "excluded_ids": [case["id"] for case in excluded],
                "relevance_rule": "exact expected_citations chunk ID; fact citations must be included"}
    return view, manifest


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gold", type=Path, required=True)
    parser.add_argument("--chunks", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--only-unanswerable", action="store_true")
    args = parser.parse_args()
    gold = yaml.safe_load(args.gold.read_text(encoding="utf-8")) or {}
    with args.chunks.open(encoding="utf-8") as handle:
        chunk_ids = {str(json.loads(line)["chunk_id"]) for line in handle if line.strip()}
    view, manifest = build_view(gold, chunk_ids, answerable=not args.only_unanswerable)
    manifest.update({"gold_sha256": sha256(args.gold), "chunks_sha256": sha256(args.chunks)})
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(yaml.safe_dump(view, allow_unicode=True, sort_keys=False), encoding="utf-8")
    args.out.with_suffix(".manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(manifest, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
