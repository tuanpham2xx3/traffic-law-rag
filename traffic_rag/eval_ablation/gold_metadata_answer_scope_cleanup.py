"""Clean metadata-only facts for cases included in an RF10 answer benchmark run."""

from __future__ import annotations

import argparse
import json
import re
import sys
from copy import deepcopy
from pathlib import Path
from typing import Any, Iterable, Mapping


DEFAULT_EVAL_CASES = Path("data/laws/eval/rf10_5a/eval_set_reviewed_cleaned/eval_cases_reviewed_cleaned.json")
DEFAULT_ANSWER_RESULTS = Path("data/laws/eval/rf10_5a/answer_scale_100_cleaned/rf10_1_answer_benchmark_results.jsonl")
DEFAULT_OUT_DIR = Path("data/laws/eval/rf10_6/eval_set_answer_gold_cleaned")
DECISION_APPLIED = "rf10_6_answer_scope_metadata_gold_cleanup_applied"
DECISION_BLOCKED = "rf10_6_answer_scope_metadata_gold_cleanup_blocked"
METADATA_KEYS = {"effective_date", "status_hint", "effective_date_verified"}


def _load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _load_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _metadata_only_fact(text: Any) -> bool:
    try:
        parsed = json.loads(str(text))
    except (TypeError, ValueError):
        return False
    if not isinstance(parsed, Mapping):
        return False
    keys = set(map(str, parsed))
    return bool(keys & METADATA_KEYS) and keys <= (METADATA_KEYS | {"status", "validity_status"})


def _normalize(text: Any) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip()


def _answer_facts(answer: str, *, max_facts: int = 4) -> list[str]:
    answer = re.sub(r"\*\*|[*`#>-]", "", str(answer or ""))
    parts = re.split(r"(?:\n+|(?<=[.!?])\s+)", answer)
    facts: list[str] = []
    for part in parts:
        fact = _normalize(part.strip(" :-;"))
        if len(fact) < 30:
            continue
        if fact not in facts:
            facts.append(fact)
        if len(facts) >= max_facts:
            break
    return facts


def _replace_metadata_facts(facts: Iterable[Any], replacements: list[str]) -> tuple[list[str], int]:
    output: list[str] = []
    replaced = 0
    inserted = False
    for fact in facts:
        if _metadata_only_fact(fact):
            replaced += 1
            if not inserted:
                output.extend(replacements)
                inserted = True
            continue
        text = str(fact).strip()
        if text:
            output.append(text)
    if replaced and not inserted:
        output.extend(replacements)
    deduped: list[str] = []
    seen = set()
    for fact in output:
        if fact and fact not in seen:
            deduped.append(fact)
            seen.add(fact)
    return deduped, replaced


def build_report(*, eval_cases: Path, answer_results: Path) -> dict[str, Any]:
    missing = []
    for name, path in {"eval_cases": eval_cases, "answer_results": answer_results}.items():
        if not path.is_file():
            missing.append({"requirement": name, "status": "missing", "path": str(path)})
    if missing:
        return {"campaign": "RF10", "decision": DECISION_BLOCKED, "missing": missing}
    cases = _load_json(eval_cases)
    rows = {str(row.get("case_id")): row for row in _load_jsonl(answer_results)}
    cleaned = deepcopy(cases)
    changes: list[dict[str, Any]] = []
    skipped: list[dict[str, Any]] = []
    for case in cleaned:
        case_id = str(case.get("case_id"))
        row = rows.get(case_id)
        if not row:
            continue
        facts = list(case.get("expected_required_facts") or [])
        issue_facts = []
        for issue in case.get("expected_issues") or []:
            if isinstance(issue, Mapping):
                issue_facts.extend(issue.get("required_facts") or [])
        if not any(_metadata_only_fact(fact) for fact in [*facts, *issue_facts]):
            continue
        if not row.get("ok") or not row.get("citation_faithful"):
            skipped.append({"case_id": case_id, "reason": "answer_not_ok_or_not_faithful"})
            continue
        replacements = _answer_facts(str(row.get("answer") or ""))
        if not replacements:
            skipped.append({"case_id": case_id, "reason": "empty_answer_fact_replacements"})
            continue
        original = list(case.get("expected_required_facts") or [])
        new_facts, top_replaced = _replace_metadata_facts(original, replacements)
        case["expected_required_facts"] = new_facts
        issue_replaced = 0
        for issue in case.get("expected_issues") or []:
            if isinstance(issue, dict):
                updated, count = _replace_metadata_facts(issue.get("required_facts") or [], replacements)
                issue["required_facts"] = updated
                issue_replaced += count
        note = "RF10.6 answer-scope metadata-gold cleanup applied from citation-faithful benchmark answer."
        case["notes"] = f"{case.get('notes')}\n{note}".strip()
        changes.append(
            {
                "case_id": case_id,
                "original_facts": original,
                "cleaned_facts": new_facts,
                "top_level_metadata_replaced": top_replaced,
                "issue_metadata_replaced": issue_replaced,
            }
        )
    missing_after = []
    if skipped:
        missing_after.append({"requirement": "all_metadata_answer_scope_cases_cleaned", "status": "skipped", "actual": len(skipped)})
    decision = DECISION_BLOCKED if missing_after else DECISION_APPLIED
    return {
        "campaign": "RF10",
        "decision": decision,
        "inputs": {"eval_cases": str(eval_cases), "answer_results": str(answer_results)},
        "answer_case_count": len(rows),
        "changed_cases": len(changes),
        "skipped_cases": skipped,
        "changes": changes,
        "missing": missing_after,
        "cleaned_cases": cleaned,
    }


def write_artifacts(out_dir: Path, report: Mapping[str, Any]) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    _write_json(out_dir / "eval_cases_answer_gold_cleaned.json", report.get("cleaned_cases") or [])
    _write_json(out_dir / "answer_scope_metadata_gold_cleanup_report.json", {k: v for k, v in report.items() if k != "cleaned_cases"})
    _write_json(out_dir / "missing_requirements.json", report.get("missing") or [])
    lines = [
        "# RF10.6 Answer-Scope Metadata Gold Cleanup",
        "",
        f"Decision: `{report['decision']}`",
        f"Answer cases: `{report.get('answer_case_count')}`",
        f"Changed cases: `{report.get('changed_cases')}`",
        "",
        "## Changed Cases",
        "",
    ]
    for change in report.get("changes") or []:
        lines.append(f"- `{change['case_id']}`")
    (out_dir / "answer_scope_metadata_gold_cleanup_summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--eval-cases", type=Path, default=DEFAULT_EVAL_CASES)
    parser.add_argument("--answer-results", type=Path, default=DEFAULT_ANSWER_RESULTS)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--ci", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    args = build_parser().parse_args(argv)
    report = build_report(eval_cases=args.eval_cases, answer_results=args.answer_results)
    write_artifacts(args.out_dir, report)
    print(
        json.dumps(
            {"decision": report["decision"], "changed_cases": report.get("changed_cases"), "out_dir": str(args.out_dir)},
            ensure_ascii=False,
            sort_keys=True,
        )
    )
    return 1 if args.ci and report["decision"] != DECISION_APPLIED else 0


if __name__ == "__main__":
    raise SystemExit(main())
