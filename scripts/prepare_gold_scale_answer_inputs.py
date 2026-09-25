"""Prepare reviewed Gold and retrieval output for the answer benchmark."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any

import yaml


DEFAULT_VARIANT = "hybrid_bm25_full_e5_base_structural_anchor_structural_children_rrf"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build_inputs(gold: dict[str, Any], report: dict[str, Any], *, variant: str) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    cases = []
    for source in gold.get("cases") or []:
        case_id = str(source["id"])
        answerable = source.get("answerable")
        if not isinstance(answerable, bool):
            raise ValueError(f"Gold case must have boolean answerable: {case_id}")
        is_insufficient = source.get("question_type") == "insufficient_context"
        if is_insufficient != (answerable is False):
            raise ValueError(
                f"Gold answerability/question_type mismatch: {case_id} "
                f"(question_type={source.get('question_type')!r}, answerable={answerable!r})"
            )
        facts = [str(item.get("text") or "").strip() for item in source.get("required_facts") or []]
        facts = [fact for fact in facts if fact]
        cases.append(
            {
                "case_id": case_id,
                "query": str(source.get("question") or ""),
                "query_group": str(source.get("question_type") or source.get("domain") or "reviewed_gold"),
                "expected_answer": str(source.get("expected_answer") or ""),
                "expected_citations": [str(item) for item in source.get("expected_citations") or []],
                "expected_required_facts": facts,
                "expected_refusal": not answerable,
            }
        )

    retrieval = []
    for row in report.get("results") or []:
        if row.get("variant") != variant:
            continue
        retrieval.append(
            {
                "case_id": str(row["id"]),
                "variant": "B_parser_only_router_guard",
                "source_variant": variant,
                "hit_at_k": bool(row.get("any_relevant_at_10")),
                "retrieved_citations": [str(item) for item in row.get("matched_chunk_ids") or []],
            }
        )
    return cases, retrieval


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gold", type=Path, required=True)
    parser.add_argument("--retrieval-report", type=Path, required=True)
    parser.add_argument("--variant", default=DEFAULT_VARIANT)
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args(argv)

    gold = yaml.safe_load(args.gold.read_text(encoding="utf-8")) or {}
    report = json.loads(args.retrieval_report.read_text(encoding="utf-8"))
    cases, retrieval = build_inputs(gold, report, variant=args.variant)
    args.out_dir.mkdir(parents=True, exist_ok=True)
    (args.out_dir / "eval_cases_normalized.json").write_text(
        json.dumps(cases, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (args.out_dir / "retrieval_results.jsonl").write_text(
        "\n".join(json.dumps(row, ensure_ascii=False, sort_keys=True) for row in retrieval) + ("\n" if retrieval else ""),
        encoding="utf-8",
    )
    (args.out_dir / "input_manifest.json").write_text(
        json.dumps(
            {
                "schema_version": "gold-scale-answer-inputs-v1",
                "source_gold_path": str(args.gold.resolve()),
                "source_gold_sha256": sha256(args.gold),
                "retrieval_report_path": str(args.retrieval_report.resolve()),
                "retrieval_report_sha256": sha256(args.retrieval_report),
                "variant": args.variant,
                "cases": len(cases),
                "retrieval_rows": len(retrieval),
            },
            ensure_ascii=False,
            indent=2,
        ) + "\n",
        encoding="utf-8",
    )
    print(json.dumps({"cases": len(cases), "retrieval_rows": len(retrieval), "variant": args.variant}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
