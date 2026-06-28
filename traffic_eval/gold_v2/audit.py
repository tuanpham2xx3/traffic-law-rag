"""Audit legacy gold sets and migrate them to Gold Question v2 drafts."""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path
from typing import Any

import yaml

from traffic_eval.gold_v2.core import normalize_text, stable_checksum


LEGACY_PATHS = [
    Path("tests/fixtures/retrieval-gold-set.yaml"),
    Path("tests/fixtures/rag-answer-gold-set.yaml"),
    Path("tests/fixtures/validity-gold-set.yaml"),
    Path("tests/fixtures/multihop-gold-set.yaml"),
]
BASELINE_PATHS = [
    Path("data/laws/eval/research/phase4_reranker_demo/phase4_retrieval_report.json"),
    Path("data/laws/eval/research/phase4_reranker_demo/phase4_retrieval_summary.md"),
]


def load_legacy() -> list[tuple[Path, dict[str, Any]]]:
    rows: list[tuple[Path, dict[str, Any]]] = []
    for path in LEGACY_PATHS:
        raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        rows.extend((path, dict(case)) for case in raw.get("cases") or [])
    return rows


def reasoning_for(path: Path, case: dict[str, Any]) -> str:
    if path.stem == "multihop-gold-set":
        return "multi_hop"
    if path.stem == "validity-gold-set":
        return "temporal"
    if case.get("answerable") is False:
        return "refusal"
    return "single_hop"


def fact_objects(case: dict[str, Any], relevant: list[str]) -> list[dict[str, Any]]:
    raw_facts = case.get("required_facts") or []
    if not raw_facts and case.get("supporting_text"):
        raw_facts = [case["supporting_text"]]
    return [{"text": str(fact), "supported_by": list(relevant)} for fact in raw_facts]


def migrate_case(path: Path, case: dict[str, Any]) -> dict[str, Any]:
    question = str(case.get("question") or case.get("query") or "")
    relevant = list(map(str, case.get("relevant_chunk_ids") or []))
    answerable = bool(case.get("answerable", True))
    expected_answer = str(case.get("expected_answer") or case.get("supporting_text") or "")
    if answerable and not expected_answer:
        expected_answer = " ".join(str(fact) for fact in case.get("required_facts") or [])
    legacy_id = str(case["id"])
    migrated: dict[str, Any] = {
        "id": f"gqv2_{legacy_id}",
        "intent_id": f"legacy_{normalize_text(question).replace(' ', '_')[:72]}",
        "legacy_id": legacy_id,
        "legacy_dataset": path.stem,
        "split": "dev",
        "status": "drafted",
        "question": question,
        "answerable": answerable,
        "domain": str(case.get("category") or "traffic_rules"),
        "reasoning_type": reasoning_for(path, case),
        "difficulty": str(case.get("difficulty") or "medium"),
        "as_of_date": str(case.get("query_time") or "2026-06-24"),
        "expected_doc_ids": list(map(str, case.get("expected_doc_ids") or [])),
        "relevant_chunk_ids": relevant,
        "expected_answer": expected_answer,
        "required_facts": fact_objects(case, relevant),
        "forbidden_claims": list(map(str, case.get("forbidden_claims") or [])),
        "expected_citations": relevant,
        "source_provenance": {
            "origin": "legacy-migration",
            "author": "legacy-fixture",
            "verified_against": "corpus_v1",
            "verified_at": None,
        },
        "review": {
            "devil_advocate_status": "pending",
            "source_check_status": "pending",
            "human_approval": "pending",
            "reviewer": None,
        },
    }
    if not answerable:
        migrated["unanswerable_reason"] = "Corpus hiện tại không có đủ căn cứ để trả lời an toàn."
        migrated["nearest_misleading_chunks"] = relevant
        migrated["expected_refusal_behavior"] = "Nêu thiếu căn cứ và không tự bổ sung quy định, mức phạt hoặc thủ tục."
    for optional in (
        "expected_hops",
        "expected_status_at_query_time",
        "expected_effective_date",
        "expected_valid_until",
        "expected_relationships",
    ):
        if optional in case:
            migrated[optional] = case[optional]
    migrated["draft_checksum"] = stable_checksum(migrated)
    return migrated


def audit(rows: list[tuple[Path, dict[str, Any]]]) -> dict[str, Any]:
    normalized = Counter(normalize_text(str(case.get("question") or case.get("query") or "")) for _, case in rows)
    source_groups: dict[tuple[str, tuple[str, ...]], list[str]] = {}
    for _, case in rows:
        key = (str(case.get("category")), tuple(sorted(map(str, case.get("relevant_chunk_ids") or []))))
        if key[1]:
            source_groups.setdefault(key, []).append(str(case.get("id")))
    return {
        "legacy_entries": len(rows),
        "retrieval_eligible": sum(bool(case.get("relevant_chunk_ids")) for _, case in rows),
        "answerable": sum(case.get("answerable", True) is True for _, case in rows),
        "unanswerable": sum(case.get("answerable") is False for _, case in rows),
        "exact_duplicate_questions": {key: count for key, count in normalized.items() if key and count > 1},
        "potential_same_source_intents": [ids for ids in source_groups.values() if len(ids) > 1],
        "by_dataset": dict(Counter(path.stem for path, _ in rows)),
        "by_category": dict(Counter(str(case.get("category")) for _, case in rows)),
        "by_difficulty": dict(Counter(str(case.get("difficulty")) for _, case in rows)),
    }


def write_outputs(rows: list[tuple[Path, dict[str, Any]]], out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    cases = [migrate_case(path, case) for path, case in rows]
    dev_path = out_dir / "dev.yaml"
    dev_path.write_text(
        yaml.safe_dump({"schema_version": "2.0", "dataset_version": "2.0-draft", "cases": cases}, allow_unicode=True, sort_keys=False),
        encoding="utf-8",
    )
    pilot_ids = [case["id"] for case in cases[:20]]
    (out_dir / "pilot-manifest.yaml").write_text(
        yaml.safe_dump({"version": "1.0", "purpose": "technical workflow pilot", "case_ids": pilot_ids}, allow_unicode=True, sort_keys=False),
        encoding="utf-8",
    )
    report = audit(rows)
    (out_dir / "legacy-audit.json").write_text(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")
    report_lines = [
        "# Gold v2 legacy audit",
        "",
        f"- Legacy entries: `{report['legacy_entries']}`",
        f"- Retrieval eligible: `{report['retrieval_eligible']}`",
        f"- Answerable: `{report['answerable']}`",
        f"- Unanswerable: `{report['unanswerable']}`",
        f"- Potential same-source intent groups: `{len(report['potential_same_source_intents'])}`",
        "",
        "## Category distribution",
        "",
    ]
    report_lines.extend(f"- `{key}`: {value}" for key, value in sorted(report["by_category"].items()))
    (out_dir / "legacy-audit.md").write_text("\n".join(report_lines) + "\n", encoding="utf-8")

    def file_hash(path: Path) -> str:
        return hashlib.sha256(path.read_bytes()).hexdigest()

    manifest = {
        "schema_version": "2.0",
        "dataset_version": "2.0-draft",
        "corpus": "corpus_v1",
        "status": "draft",
        "splits": {
            "dev": {"path": str(dev_path), "entries": len(cases), "sha256": file_hash(dev_path)},
            "validation": {
                "path": str(out_dir / "validation.yaml"),
                "entries": 0,
                "sha256": file_hash(out_dir / "validation.yaml") if (out_dir / "validation.yaml").exists() else None,
            },
            "test": {
                "path": str(out_dir / "test.yaml"),
                "entries": 0,
                "sha256": file_hash(out_dir / "test.yaml") if (out_dir / "test.yaml").exists() else None,
                "sealed": True,
            },
        },
        "legacy_sources": {str(path): file_hash(path) for path in LEGACY_PATHS},
        "baseline_sources": {str(path): file_hash(path) for path in BASELINE_PATHS if path.exists()},
        "pilot_manifest": {"path": str(out_dir / "pilot-manifest.yaml"), "entries": len(pilot_ids)},
        "sealed_test_released": False,
    }
    (out_dir / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out-dir", type=Path, default=Path("evals/gold"))
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    rows = load_legacy()
    report = audit(rows)
    print(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True))
    if args.write:
        write_outputs(rows, args.out_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
