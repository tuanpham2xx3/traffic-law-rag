"""Apply owner review decisions to RF10.4a derived gold."""

from __future__ import annotations

import argparse
import csv
import json
import re
from pathlib import Path
from typing import Any, Mapping

from traffic_rag.eval_ablation.answer_benchmark import _load_chunks, _retrieval_map, select_cases
from traffic_rag.eval_ablation.gold_expansion import _clean_fact, _sentences, eligibility_breakdown
from traffic_rag.eval_ablation.schemas import DEFAULT_CORPUS_CHUNKS


DEFAULT_REVIEW_CSV = Path("data/laws/eval/rf10_4a/gold_review/rf10_4a_derived_gold_review.csv")
DEFAULT_EXPANDED_CASES = Path("data/laws/eval/rf10_4a/eval_set/eval_cases_expanded.json")
DEFAULT_RETRIEVAL_RESULTS = Path("data/laws/eval/rf10/retrieval_benchmark_official/rf10_retrieval_benchmark_results.jsonl")
DEFAULT_OUT_DIR = Path("data/laws/eval/rf10_4a/eval_set_reviewed")


def _load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _load_review_rows(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def _manual_status(row: Mapping[str, str]) -> str:
    return str(row.get("manual_status") or row.get("recommendation") or "").strip().casefold()


def _replacement_from_note(note: str) -> str | None:
    text = str(note or "").strip()
    if not text:
        return None
    lowered = text.casefold()
    if lowered in {"không đầy đủ", "khong day du", "sai", "reject", "rejected"}:
        return None
    if "câu hỏi" in lowered and "trả lời" in lowered:
        return None
    text = re.sub(r"^sai\s+vì\s+", "", text, flags=re.IGNORECASE).strip()
    text = re.sub(r"^vì\s+", "", text, flags=re.IGNORECASE).strip()
    if len(text) < 40:
        return None
    return text


def _chunk_fact(citation: str, chunks: Mapping[str, Mapping[str, Any]]) -> str | None:
    chunk = chunks.get(citation)
    if not chunk:
        return None
    text = str(chunk.get("text") or chunk.get("enriched_text") or "")
    text = text.split("Validity metadata:", 1)[0]
    fact = re.sub(r"^[A-Z0-9_.-]+\s*\|\s*", "", text).strip()
    fact = re.sub(r"^#+\s*", "", fact)
    fact = re.sub(r"^\d+\.\s*", "", fact)
    fact = re.sub(r"\s+", " ", fact).strip(" ;:")
    return fact or None


def _apply_issue_facts(case: dict[str, Any], facts: list[str]) -> None:
    case["expected_required_facts"] = facts
    issues = case.get("expected_issues")
    if isinstance(issues, list) and len(issues) == 1:
        issues[0]["required_facts"] = facts
    if facts:
        case["missing_gold_fields"] = [
            field for field in case.get("missing_gold_fields") or [] if field not in {"expected_required_facts", "issue_level_required_facts"}
        ]
    elif "expected_required_facts" not in (case.get("missing_gold_fields") or []):
        case.setdefault("missing_gold_fields", []).append("expected_required_facts")


def apply_review(
    *,
    expanded_cases_path: Path,
    review_csv: Path,
    chunks_path: Path,
) -> dict[str, Any]:
    cases = _load_json(expanded_cases_path)
    chunks = _load_chunks(chunks_path)
    review_rows = _load_review_rows(review_csv)
    by_case: dict[str, list[dict[str, str]]] = {}
    for row in review_rows:
        by_case.setdefault(str(row["case_id"]), []).append(row)
    cases_by_id = {str(case["case_id"]): case for case in cases}
    changes: list[dict[str, Any]] = []
    for case_id, rows in by_case.items():
        case = cases_by_id.get(case_id)
        if not case:
            continue
        original = list(case.get("expected_required_facts") or [])
        reviewed_facts: list[str] = []
        rejected: list[dict[str, Any]] = []
        for row in sorted(rows, key=lambda item: int(item.get("fact_index") or 0)):
            status = _manual_status(row)
            fact = str(row.get("derived_fact") or "").strip()
            citation = str(row.get("expected_citation") or "").strip()
            if status in {"rejected", "reject"}:
                replacement = _replacement_from_note(row.get("manual_note") or "") or _chunk_fact(citation, chunks)
                rejected.append(
                    {
                        "fact_index": row.get("fact_index"),
                        "rejected_fact": fact,
                        "replacement_fact": replacement,
                        "manual_note": row.get("manual_note") or "",
                    }
                )
                if replacement and replacement not in reviewed_facts:
                    reviewed_facts.append(replacement)
                continue
            if fact and fact not in reviewed_facts:
                reviewed_facts.append(fact)
        if reviewed_facts != original:
            _apply_issue_facts(case, reviewed_facts)
            note = "RF10.4a owner review applied from derived gold CSV."
            case["notes"] = f"{case.get('notes')}\n{note}".strip()
            changes.append({"case_id": case_id, "original_facts": original, "reviewed_facts": reviewed_facts, "rejected": rejected})
    return {"cases": cases, "changes": changes, "review_rows": len(review_rows)}


def build_report(
    *,
    expanded_cases_path: Path,
    review_csv: Path,
    chunks_path: Path,
    retrieval_results_path: Path,
    target_eligible: int,
) -> dict[str, Any]:
    applied = apply_review(expanded_cases_path=expanded_cases_path, review_csv=review_csv, chunks_path=chunks_path)
    retrieval = _retrieval_map(retrieval_results_path)
    after = eligibility_breakdown(applied["cases"], retrieval)
    missing = []
    if after["eligible"] < target_eligible:
        missing.append({"requirement": "eligible_answer_cases", "required": target_eligible, "actual": after["eligible"], "status": "insufficient"})
    return {
        "campaign": "RF10.4a",
        "decision": "rf10_4a_owner_review_applied" if not missing else "rf10_4a_owner_review_blocked",
        "inputs": {
            "expanded_cases_path": str(expanded_cases_path),
            "review_csv": str(review_csv),
            "chunks_path": str(chunks_path),
            "retrieval_results_path": str(retrieval_results_path),
            "target_eligible": target_eligible,
        },
        "review_rows": applied["review_rows"],
        "changed_cases": len(applied["changes"]),
        "changes": applied["changes"],
        "eligibility_after_review": after,
        "missing": missing,
        "reviewed_cases": applied["cases"],
    }


def write_artifacts(out_dir: Path, report: Mapping[str, Any]) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    _write_json(out_dir / "eval_cases_reviewed.json", report["reviewed_cases"])
    _write_json(out_dir / "owner_review_apply_report.json", {k: v for k, v in report.items() if k != "reviewed_cases"})
    _write_json(out_dir / "missing_requirements.json", report.get("missing") or [])
    lines = [
        "# RF10.4a Owner Review Apply",
        "",
        f"Decision: `{report['decision']}`",
        f"Review rows: `{report['review_rows']}`",
        f"Changed cases: `{report['changed_cases']}`",
        f"Eligible after review: `{report['eligibility_after_review']['eligible']}`",
    ]
    (out_dir / "owner_review_apply_summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--expanded-cases", type=Path, default=DEFAULT_EXPANDED_CASES)
    parser.add_argument("--review-csv", type=Path, default=DEFAULT_REVIEW_CSV)
    parser.add_argument("--chunks", type=Path, default=DEFAULT_CORPUS_CHUNKS)
    parser.add_argument("--retrieval-results", type=Path, default=DEFAULT_RETRIEVAL_RESULTS)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--target-eligible", type=int, default=100)
    parser.add_argument("--ci", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    report = build_report(
        expanded_cases_path=args.expanded_cases,
        review_csv=args.review_csv,
        chunks_path=args.chunks,
        retrieval_results_path=args.retrieval_results,
        target_eligible=args.target_eligible,
    )
    write_artifacts(args.out_dir, report)
    print(
        json.dumps(
            {
                "decision": report["decision"],
                "changed_cases": report["changed_cases"],
                "eligible_after_review": report["eligibility_after_review"]["eligible"],
                "out_dir": str(args.out_dir),
            },
            ensure_ascii=False,
            sort_keys=True,
        )
    )
    return 1 if args.ci and report["missing"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
