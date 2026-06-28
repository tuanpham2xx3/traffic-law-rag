"""Generate coverage and pilot-review workbooks for Gold Question v2."""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path
from typing import Any

from traffic_eval.gold_v2.core import load_cases, load_yaml, normalize_text, token_recall


def chunk_map(path: Path) -> dict[str, dict[str, Any]]:
    rows: dict[str, dict[str, Any]] = {}
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                row = json.loads(line)
                rows[str(row["chunk_id"])] = row
    return rows


def coverage_report(cases: list[dict[str, Any]], taxonomy: dict[str, Any]) -> dict[str, Any]:
    target = taxonomy["target_v2"]
    reasoning = Counter(str(case.get("reasoning_type")) for case in cases)
    splits = Counter(str(case.get("split")) for case in cases)
    domains = Counter(str(case.get("domain")) for case in cases)
    return {
        "current_intents": len({case.get("intent_id") for case in cases}),
        "target_intents": target["intents"],
        "remaining_intents": max(0, target["intents"] - len({case.get("intent_id") for case in cases})),
        "splits": {
            key: {"current": splits[key], "target": value, "remaining": max(0, value - splits[key])}
            for key, value in target["splits"].items()
        },
        "reasoning": {
            key: {"current": reasoning[key], "target": value, "remaining": max(0, value - reasoning[key])}
            for key, value in target["reasoning"].items()
        },
        "domains": dict(sorted(domains.items())),
    }


def write_coverage(report: dict[str, Any], out_dir: Path) -> None:
    (out_dir / "coverage-report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")
    lines = [
        "# Gold v2 coverage report",
        "",
        f"- Current intents: `{report['current_intents']}`",
        f"- Target intents: `{report['target_intents']}`",
        f"- Remaining intents: `{report['remaining_intents']}`",
        "",
        "## Split gaps",
        "",
        "| Split | Current | Target | Remaining |",
        "|---|---:|---:|---:|",
    ]
    lines.extend(f"| {key} | {row['current']} | {row['target']} | {row['remaining']} |" for key, row in report["splits"].items())
    lines.extend(["", "## Reasoning gaps", "", "| Type | Current | Target | Remaining |", "|---|---:|---:|---:|"])
    lines.extend(f"| {key} | {row['current']} | {row['target']} | {row['remaining']} |" for key, row in report["reasoning"].items())
    lines.extend(["", "## Current domain distribution", ""])
    lines.extend(f"- `{key}`: {value}" for key, value in report["domains"].items())
    (out_dir / "coverage-report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_pilot_workbook(
    cases: list[dict[str, Any]],
    pilot_ids: list[str],
    chunks: dict[str, dict[str, Any]],
    path: Path,
    review_log: dict[str, Any] | None = None,
) -> None:
    selected = {str(case["id"]): case for case in cases}
    latest: dict[tuple[str, str], dict[str, Any]] = {}
    for row in (review_log or {}).get("reviews") or []:
        latest[(str(row.get("case_id")), str(row.get("role")))] = row
    lines = [
        "# Gold v2 pilot review workbook",
        "",
        "> Technical precheck only. Completing checkboxes does not replace Human Approval.",
        "",
    ]
    for position, case_id in enumerate(pilot_ids, start=1):
        case = selected[case_id]
        a3 = latest.get((case_id, "devils_advocate"), {})
        a4 = latest.get((case_id, "source_verifier"), {})
        lines.extend(
            [
                f"## {position}. `{case_id}`",
                "",
                f"- Question: {case['question']}",
                f"- Domain/reasoning/difficulty: `{case['domain']}` / `{case['reasoning_type']}` / `{case['difficulty']}`",
                f"- Answerable: `{case['answerable']}`; as-of: `{case['as_of_date']}`",
                f"- Expected answer: {case['expected_answer'] or '(refusal case)' }",
                "",
                "### Evidence precheck",
                "",
            ]
        )
        for fact in case.get("required_facts") or []:
            support_ids = list(map(str, fact.get("supported_by") or []))
            support_text = " ".join(str(chunks.get(chunk_id, {}).get("text") or "") for chunk_id in support_ids)
            overlap = token_recall(str(fact.get("text") or ""), support_text)
            lines.append(f"- Fact overlap `{overlap:.3f}` — {fact.get('text')} — support: `{', '.join(support_ids)}`")
        lines.extend(["", "### A3 Devil's Advocate", ""])
        lines.extend(
            [
                "- [ ] Không có cách hiểu thứ hai nguy hiểm.",
                "- [ ] Không thiếu chủ thể, điều kiện, ngoại lệ hoặc mốc thời gian.",
                "- [ ] Không lộ đáp án/căn cứ bất thường.",
                "- [ ] Forbidden claims bao phủ lỗi chính.",
                f"- Verdict: `{a3.get('verdict', 'pending')}`",
                f"- Issues: `{', '.join(map(str, a3.get('issues') or [])) or 'none'}`",
                "",
                "### A4 Source Doublecheck",
                "",
                "- [ ] Từng claim có exact source.",
                "- [ ] Đã đọc chunk lân cận và ngoại lệ.",
                "- [ ] Hiệu lực đúng tại as_of_date.",
                "- [ ] Multi-hop có đủ supporting documents.",
                f"- Verdict: `{a4.get('verdict', 'pending')}`",
                f"- Issues: `{', '.join(map(str, a4.get('issues') or [])) or 'none'}`",
                "",
                "### Human Approval",
                "",
                "- Reviewer: `pending`",
                "- Verdict: `pending`",
                "- Notes:",
                "",
            ]
        )
    path.write_text("\n".join(lines), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--gold", type=Path, nargs="+", default=[Path("evals/gold/dev.yaml")])
    parser.add_argument("--pilot", type=Path, default=Path("evals/gold/pilot-manifest.yaml"))
    parser.add_argument("--chunks", type=Path, default=Path("data/laws/chunks/corpus_v1_chunks.jsonl"))
    parser.add_argument("--out-dir", type=Path, default=Path("evals/gold"))
    args = parser.parse_args()
    cases = load_cases(args.gold)
    taxonomy = load_yaml(Path("evals/gold/taxonomy.yaml"))
    args.out_dir.mkdir(parents=True, exist_ok=True)
    write_coverage(coverage_report(cases, taxonomy), args.out_dir)
    pilot = load_yaml(args.pilot)
    write_pilot_workbook(
        cases,
        list(map(str, pilot.get("case_ids") or [])),
        chunk_map(args.chunks),
        args.out_dir / "pilot-review-workbook.md",
        load_yaml(args.out_dir / "review-log.yaml"),
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
