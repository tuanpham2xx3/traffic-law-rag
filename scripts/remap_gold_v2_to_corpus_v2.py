"""Copy legacy Gold v2 and deterministically remap its citations to corpus v2.

Gold questions and answers remain byte-for-byte intact. Only citation metadata is
written to a new candidate release, with a ledger for every mapping decision.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
from collections import Counter
from pathlib import Path
from typing import Any

import yaml


LAW_SPLIT_ALIAS = {"LAW-TTATGTDB-2024": ("LAW-TTATGTDB-2024-P1", "LAW-TTATGTDB-2024-P2")}
LOCATION = re.compile(r"^(?P<doc>.+?)::dieu_(?P<article>\d+)(?:::khoan_(?P<clause>[^:]+))?(?:::diem_(?P<point>[^:]+))?(?:::.*)?$")


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def requested_location(chunk_id: str) -> tuple[list[str], str, str | None, str | None] | None:
    match = LOCATION.match(chunk_id)
    if not match:
        return None
    doc = match.group("doc")
    return list(LAW_SPLIT_ALIAS.get(doc, (doc,))), match.group("article"), match.group("clause"), match.group("point")


def matches(chunk: dict[str, Any], request: tuple[list[str], str, str | None, str | None]) -> bool:
    docs, article, clause, point = request
    if str(chunk.get("doc_id")) not in docs:
        return False
    path = chunk.get("article_path") or {}
    article_value = re.search(r"\d+", str(path.get("article") or ""))
    if not article_value or article_value.group(0) != article:
        return False
    if clause is not None and str(path.get("clause")) != clause:
        return False
    def point_key(value: object) -> str:
        return str(value).lower().replace("đ", "dd")

    if point is not None and point_key(path.get("point")) != point_key(point):
        return False
    return True


def remap_id(chunk_id: str, chunks: list[dict[str, Any]]) -> tuple[str | None, str, list[str]]:
    request = requested_location(chunk_id)
    if request is None:
        return None, "unparseable_legacy_id", []
    candidates = [str(chunk["chunk_id"]) for chunk in chunks if matches(chunk, request)]
    if len(candidates) == 1:
        return candidates[0], "exact_location", candidates
    if not candidates:
        return None, "missing_location", []
    # An old citation without point can validly map to several v2 point chunks.
    # Do not choose one; it needs source/Gemini review in the next stage.
    return None, "ambiguous_location", candidates


def remap_list(values: list[str], chunks: list[dict[str, Any]], ledger: list[dict[str, Any]], case_id: str, field: str) -> list[str]:
    output: list[str] = []
    for old_id in values:
        new_id, status, candidates = remap_id(str(old_id), chunks)
        ledger.append({"case_id": case_id, "field": field, "legacy_chunk_id": old_id, "candidate_chunk_id": new_id, "status": status, "candidates": candidates})
        output.append(new_id or str(old_id))
    return output


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Create a citation-remapped Gold v2 candidate for clean corpus v2")
    parser.add_argument("--gold-root", type=Path, default=Path("evals/gold"))
    parser.add_argument("--gold-file", type=Path, action="append", default=[], help="Import one or more explicit Gold YAML files instead of dev/validation/test.")
    parser.add_argument("--chunks", type=Path, default=Path("data/laws/workspace_v2/build/gold_audit_20260916/candidate/corpus_v1_chunks.jsonl"))
    parser.add_argument("--out", type=Path, default=Path("data/laws/workspace_v2/eval/gold_v2_legacy_import"))
    args = parser.parse_args(argv)

    chunks = load_jsonl(args.chunks)
    args.out.mkdir(parents=True, exist_ok=True)
    ledger: list[dict[str, Any]] = []
    case_count = 0
    input_files = args.gold_file or [args.gold_root / name for name in ("dev.yaml", "validation.yaml", "test.yaml")]
    for source_file in input_files:
        raw = yaml.safe_load(source_file.read_text(encoding="utf-8")) or {}
        cases = raw.get("cases") or []
        for case in cases:
            case_count += 1
            case_id = str(case["id"])
            citations = list(case.get("expected_citations") or case.get("relevant_chunk_ids") or [])
            remapped = remap_list(citations, chunks, ledger, case_id, "expected_citations")
            if citations:
                case["legacy_expected_citations"] = citations
                case["expected_citations"] = remapped
                case["relevant_chunk_ids"] = remapped
            for fact in case.get("required_facts") or []:
                supported_by = list(fact.get("supported_by") or [])
                if supported_by:
                    fact["legacy_supported_by"] = supported_by
                    fact["supported_by"] = remap_list(supported_by, chunks, ledger, case_id, "required_facts.supported_by")
            for unit in case.get("answer_units") or []:
                supported_by = list(unit.get("supported_by") or [])
                if supported_by:
                    unit["legacy_supported_by"] = supported_by
                    unit["supported_by"] = remap_list(supported_by, chunks, ledger, case_id, "answer_units.supported_by")
            issue_citations = case.get("issue_expected_citations") or {}
            if isinstance(issue_citations, dict):
                case["legacy_issue_expected_citations"] = issue_citations
                case["issue_expected_citations"] = {
                    str(issue_id): remap_list(list(values or []), chunks, ledger, case_id, f"issue_expected_citations.{issue_id}")
                    for issue_id, values in issue_citations.items()
                }
            case["corpus_v2_remap_status"] = "pending_review" if any(row["case_id"] == case_id and row["status"] != "exact_location" for row in ledger) else "exact"
        raw["corpus_v2_remap"] = {"source_gold_root": str(args.gold_root), "candidate_only": True}
        (args.out / source_file.name).write_text(yaml.safe_dump(raw, allow_unicode=True, sort_keys=False), encoding="utf-8")

    # Preserve the original release context, without mutating it.
    if not args.gold_file:
        for filename in ("schema-v2.yaml", "taxonomy.yaml", "review-log.yaml", "manifest.json", "gold-v2-release-approved.md"):
            source = args.gold_root / filename
            if source.exists():
                shutil.copy2(source, args.out / filename)
    counts = Counter(str(row["status"]) for row in ledger)
    report = {"schema_version": "gold-v2-corpus-v2-remap-v1", "candidate_only": True, "case_count": case_count, "chunk_count": len(chunks), "mapping_counts": dict(counts), "source_gold_modified": False}
    (args.out / "citation_mapping_ledger.jsonl").write_text("".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in ledger), encoding="utf-8")
    (args.out / "remap_summary.json").write_text(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
