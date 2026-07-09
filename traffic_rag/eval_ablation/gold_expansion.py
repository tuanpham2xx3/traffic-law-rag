"""RF10.4a deterministic gold expansion for answer-generation benchmarks."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any, Iterable, Mapping

from traffic_rag.eval_ablation.answer_benchmark import (
    CONTROL_VARIANT,
    _fact_tokens,
    _load_chunks,
    _retrieval_map,
    select_cases,
)
from traffic_rag.eval_ablation.schemas import DEFAULT_CORPUS_CHUNKS


DEFAULT_EVAL_CASES = Path("data/laws/eval/rf10/eval_set/eval_cases_normalized.json")
DEFAULT_RETRIEVAL_RESULTS = Path("data/laws/eval/rf10/retrieval_benchmark_official/rf10_retrieval_benchmark_results.jsonl")
DEFAULT_OUT_DIR = Path("data/laws/eval/rf10_4a/eval_set")
DECISION_READY = "rf10_4a_gold_expansion_ready"
DECISION_BLOCKED = "rf10_4a_gold_expansion_blocked"


def _load_cases(path: Path) -> list[dict[str, Any]]:
    return json.loads(path.read_text(encoding="utf-8"))


def _write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _sentences(text: str) -> list[str]:
    text = str(text).split("Validity metadata:", 1)[0]
    parts: list[str] = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        parts.extend(re.split(r"(?<=[.!?;:])\s+|\s+-\s+", line))
    return [part.strip() for part in parts if 30 <= len(part.strip()) <= 360]


def _clean_fact(text: str) -> str:
    text = re.sub(r"^[A-Z0-9_.-]+\s*\|\s*", "", str(text)).strip()
    text = re.sub(r"^#+\s*", "", text)
    text = re.sub(r"^\d+\.\s*", "", text)
    text = re.sub(r"^[a-zđ]\)\s*", "", text, flags=re.IGNORECASE)
    text = re.sub(r"\s+", " ", text)
    return text[:320].strip(" ;:")


def _is_noise_fact(text: str) -> bool:
    lowered = text.lower()
    if "validity metadata" in lowered:
        return True
    if "công báo" in lowered or "cong bao" in lowered:
        return True
    if "|" in text:
        return True
    if re.fullmatch(r"(điều|khoản|điểm)\s+\d+[a-z]?[.:\s\w-]*", lowered):
        return True
    return False


def _fact_score(query_tokens: set[str], sentence: str) -> tuple[int, int, int]:
    sentence_tokens = _fact_tokens(sentence)
    overlap = len(query_tokens & sentence_tokens)
    legal_markers = sum(
        1
        for marker in (
            "phạt",
            "mức phạt",
            "hiệu lực",
            "được",
            "không được",
            "phải",
            "trường hợp",
            "thủ tục",
            "đăng ký",
            "giấy phép",
            "biển số",
            "đèn tín hiệu",
            "định danh",
        )
        if marker in sentence.lower()
    )
    number_markers = len(re.findall(r"\d", sentence))
    return overlap, legal_markers, number_markers


def derive_required_facts(
    case: Mapping[str, Any],
    chunks: Mapping[str, Mapping[str, Any]],
    *,
    max_facts: int = 2,
) -> list[str]:
    query_tokens = _fact_tokens(case.get("query") or "")
    candidates: list[tuple[tuple[int, int, int], str]] = []
    for citation in case.get("expected_citations") or []:
        chunk = chunks.get(str(citation))
        if not chunk:
            continue
        text = str(chunk.get("text") or chunk.get("enriched_text") or "")
        for sentence in _sentences(text):
            fact = _clean_fact(sentence)
            if fact and not _is_noise_fact(fact):
                candidates.append((_fact_score(query_tokens, fact), fact))
    candidates.sort(key=lambda item: item[0], reverse=True)
    facts: list[str] = []
    seen = set()
    for _, fact in candidates:
        key = fact.casefold()
        if key in seen:
            continue
        seen.add(key)
        facts.append(fact)
        if len(facts) >= max_facts:
            break
    return facts


def _remove_missing_fields(case: dict[str, Any], removed: Iterable[str]) -> None:
    removed_set = set(removed)
    case["missing_gold_fields"] = [field for field in case.get("missing_gold_fields") or [] if field not in removed_set]


def _update_issue_facts(case: dict[str, Any], facts: list[str]) -> None:
    issues = case.get("expected_issues")
    if not isinstance(issues, list) or not issues:
        return
    if len(issues) == 1:
        issues[0]["required_facts"] = facts


def expand_cases(
    cases: list[dict[str, Any]],
    retrieval: Mapping[str, dict[str, Any]],
    chunks: Mapping[str, Mapping[str, Any]],
    *,
    target_eligible: int,
    max_facts_per_case: int,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    expanded = [dict(case) for case in cases]
    expanded_by_id = {str(case["case_id"]): case for case in expanded}
    additions: list[dict[str, Any]] = []
    current_eligible = len(select_cases(expanded_by_id, retrieval, max_cases=0))
    if current_eligible >= target_eligible:
        return expanded, additions
    for case in expanded:
        case_id = str(case.get("case_id"))
        row = retrieval.get(case_id)
        if not row or case.get("expected_refusal"):
            continue
        if case.get("expected_required_facts"):
            continue
        if not case.get("expected_citations"):
            continue
        if not row.get("hit_at_k") or not row.get("retrieved_citations"):
            continue
        facts = derive_required_facts(case, chunks, max_facts=max_facts_per_case)
        if not facts:
            continue
        case["expected_required_facts"] = facts
        _update_issue_facts(case, facts)
        _remove_missing_fields(case, {"expected_required_facts", "issue_level_required_facts"})
        note = "RF10.4a derived required facts from expected citation chunks."
        case["notes"] = f"{case.get('notes')}\n{note}".strip()
        additions.append(
            {
                "case_id": case_id,
                "query_group": case.get("query_group"),
                "expected_citations": case.get("expected_citations") or [],
                "derived_required_facts": facts,
            }
        )
        current_eligible += 1
        if current_eligible >= target_eligible:
            break
    return expanded, additions


def eligibility_breakdown(cases: list[dict[str, Any]], retrieval: Mapping[str, dict[str, Any]]) -> dict[str, int]:
    counts = {
        "eligible": 0,
        "no_retrieval_row": 0,
        "expected_refusal": 0,
        "no_required_facts": 0,
        "no_expected_citations": 0,
        "retrieval_miss": 0,
        "no_retrieved_citations": 0,
    }
    for case in cases:
        row = retrieval.get(str(case.get("case_id")))
        if not row:
            counts["no_retrieval_row"] += 1
            continue
        if case.get("expected_refusal"):
            counts["expected_refusal"] += 1
            continue
        if not case.get("expected_required_facts"):
            counts["no_required_facts"] += 1
            continue
        if not case.get("expected_citations"):
            counts["no_expected_citations"] += 1
            continue
        if not row.get("hit_at_k"):
            counts["retrieval_miss"] += 1
            continue
        if not row.get("retrieved_citations"):
            counts["no_retrieved_citations"] += 1
            continue
        counts["eligible"] += 1
    return counts


def build_report(
    *,
    eval_cases: Path,
    retrieval_results: Path,
    chunks_path: Path,
    target_eligible: int,
    max_facts_per_case: int,
) -> dict[str, Any]:
    cases = _load_cases(eval_cases)
    retrieval = _retrieval_map(retrieval_results, variant=CONTROL_VARIANT)
    chunks = _load_chunks(chunks_path)
    before = eligibility_breakdown(cases, retrieval)
    expanded, additions = expand_cases(
        cases,
        retrieval,
        chunks,
        target_eligible=target_eligible,
        max_facts_per_case=max_facts_per_case,
    )
    after = eligibility_breakdown(expanded, retrieval)
    decision = DECISION_READY if after["eligible"] >= target_eligible else DECISION_BLOCKED
    missing = []
    if after["eligible"] < target_eligible:
        missing.append(
            {
                "requirement": "eligible_answer_cases",
                "status": "insufficient",
                "required": target_eligible,
                "actual": after["eligible"],
            }
        )
    return {
        "campaign": "RF10.4a",
        "decision": decision,
        "inputs": {
            "eval_cases": str(eval_cases),
            "retrieval_results": str(retrieval_results),
            "chunks_path": str(chunks_path),
            "target_eligible": target_eligible,
            "max_facts_per_case": max_facts_per_case,
        },
        "before": before,
        "after": after,
        "added_required_fact_cases": len(additions),
        "additions": additions,
        "expanded_cases": expanded,
        "missing": missing,
    }


def write_artifacts(out_dir: Path, report: Mapping[str, Any]) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    _write_json(out_dir / "eval_cases_expanded.json", report["expanded_cases"])
    _write_json(out_dir / "gold_expansion_additions.json", report["additions"])
    _write_json(out_dir / "rf10_4a_gold_expansion_report.json", {k: v for k, v in report.items() if k not in {"expanded_cases", "additions"}})
    if report.get("missing"):
        _write_json(out_dir / "missing_requirements.json", report["missing"])
    else:
        _write_json(out_dir / "missing_requirements.json", [])
    lines = [
        "# RF10.4a Gold Expansion",
        "",
        f"Decision: `{report['decision']}`",
        f"Eligible before: `{report['before']['eligible']}`",
        f"Eligible after: `{report['after']['eligible']}`",
        f"Added required-fact cases: `{report['added_required_fact_cases']}`",
    ]
    (out_dir / "rf10_4a_gold_expansion_summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--eval-cases", type=Path, default=DEFAULT_EVAL_CASES)
    parser.add_argument("--retrieval-results", type=Path, default=DEFAULT_RETRIEVAL_RESULTS)
    parser.add_argument("--chunks", type=Path, default=DEFAULT_CORPUS_CHUNKS)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--target-eligible", type=int, default=100)
    parser.add_argument("--max-facts-per-case", type=int, default=2)
    parser.add_argument("--ci", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    report = build_report(
        eval_cases=args.eval_cases,
        retrieval_results=args.retrieval_results,
        chunks_path=args.chunks,
        target_eligible=args.target_eligible,
        max_facts_per_case=args.max_facts_per_case,
    )
    write_artifacts(args.out_dir, report)
    print(
        json.dumps(
            {
                "decision": report["decision"],
                "eligible_before": report["before"]["eligible"],
                "eligible_after": report["after"]["eligible"],
                "out_dir": str(args.out_dir),
            },
            ensure_ascii=False,
            sort_keys=True,
        )
    )
    return 1 if args.ci and report["decision"] != DECISION_READY else 0


if __name__ == "__main__":
    raise SystemExit(main())
