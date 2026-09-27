"""Audit Gold legal locations against corpus hierarchy without guessing text."""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path
from typing import Iterable

try:
    from scripts.analyze_gold_retrieval_funnel import canonical_location
except ModuleNotFoundError:  # Direct script execution from the repository root.
    from analyze_gold_retrieval_funnel import canonical_location


def ancestors(location: str) -> list[str]:
    parts = location.split("::")
    return ["::".join(parts[:end]) for end in range(len(parts) - 1, 0, -1)]


def classify_location(expected: str, corpus_locations: set[str]) -> tuple[str, list[str]]:
    target = canonical_location(expected)
    if target in corpus_locations:
        return "exact", [target]
    doc_id = target.split("::", 1)[0]
    doc_locations = sorted(value for value in corpus_locations if value == doc_id or value.startswith(doc_id + "::"))
    if not doc_locations:
        return "document_missing", []
    descendants = [value for value in doc_locations if value.startswith(target + "::")]
    if descendants:
        return "gold_parent_corpus_descendants", descendants[:20]
    for parent in ancestors(target):
        if parent in corpus_locations:
            return "gold_child_corpus_parent", [parent]
    article = "::".join(target.split("::")[:2])
    article_matches = [value for value in doc_locations if value == article or value.startswith(article + "::")]
    if article_matches:
        return "same_article_structure_mismatch", article_matches[:20]
    return "location_missing_in_document", doc_locations[:20]


def load_chunk_ids(path: Path) -> list[str]:
    ids: list[str] = []
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                ids.append(str(json.loads(line)["chunk_id"]))
    return ids


def run(funnel_path: Path, chunks_path: Path) -> dict:
    funnel = json.loads(funnel_path.read_text(encoding="utf-8"))
    corpus_ids = load_chunk_ids(chunks_path)
    corpus_locations = {canonical_location(value) for value in corpus_ids}
    rows = []
    counts: Counter[str] = Counter()
    for case in funnel.get("rows") or []:
        if case.get("failure_stage") != "corpus_missing":
            continue
        assessments = []
        for expected in case.get("expected_locations") or []:
            verdict, matches = classify_location(str(expected), corpus_locations)
            counts[verdict] += 1
            assessments.append({"expected_location": expected, "verdict": verdict, "matches": matches})
        rows.append({"case_id": case.get("case_id"), "query_group": case.get("query_group"), "assessments": assessments})
    return {"case_count": len(rows), "location_counts": dict(sorted(counts.items())), "rows": rows}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--funnel", type=Path, required=True)
    parser.add_argument("--chunks", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    report = run(args.funnel, args.chunks)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: report[key] for key in ("case_count", "location_counts")}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
