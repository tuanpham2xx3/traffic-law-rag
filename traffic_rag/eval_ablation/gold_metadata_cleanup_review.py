"""Export RF10.5a metadata-gold cleanup review CSV and HTML."""

from __future__ import annotations

import argparse
import csv
import html
import json
import re
import sys
from pathlib import Path
from typing import Any, Iterable, Mapping

from traffic_rag.eval_ablation.answer_benchmark import _load_chunks
from traffic_rag.eval_ablation.schemas import DEFAULT_CORPUS_CHUNKS


DEFAULT_TRIAGE = Path("data/laws/eval/rf10_5/reviewed_answer_triage/low_coverage_triage.jsonl")
DEFAULT_REVIEWED_CASES = Path("data/laws/eval/rf10_4a/eval_set_reviewed/eval_cases_reviewed.json")
DEFAULT_OUT_DIR = Path("data/laws/eval/rf10_5a/metadata_gold_cleanup_review")
DECISION_READY = "rf10_5a_metadata_gold_cleanup_review_ready"
DECISION_BLOCKED = "rf10_5a_metadata_gold_cleanup_review_blocked"


def _load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _load_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _normalize(text: Any) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip()


def _metadata_facts(facts: Iterable[Any]) -> bool:
    facts = list(facts)
    if not facts:
        return False
    for fact in facts:
        try:
            parsed = json.loads(str(fact))
        except ValueError:
            return False
        if not isinstance(parsed, Mapping):
            return False
        if not ({"effective_date", "status_hint", "effective_date_verified"} & set(parsed)):
            return False
    return True


def _chunk_text(citation: str, chunks: Mapping[str, Mapping[str, Any]]) -> str:
    chunk = chunks.get(citation)
    if not chunk:
        return ""
    text = str(chunk.get("text") or chunk.get("enriched_text") or "")
    return _normalize(text.split("Validity metadata:", 1)[0])


def _split_answer_facts(answer: str, *, max_facts: int = 3) -> list[str]:
    answer = re.sub(r"\*\*|[*`#>-]", "", str(answer or ""))
    parts = re.split(r"(?:\n+|(?<=[.!?])\s+)", answer)
    facts: list[str] = []
    for part in parts:
        fact = _normalize(part.strip(" :-;"))
        if len(fact) < 35:
            continue
        if fact not in facts:
            facts.append(fact)
        if len(facts) >= max_facts:
            break
    return facts


def _flags(row: Mapping[str, Any]) -> list[str]:
    flags = ["proposal_requires_owner_review"]
    expected = set(map(str, row.get("expected_citations") or []))
    cited = set(map(str, row.get("citations") or []))
    if expected and not (expected & cited):
        flags.append("expected_citation_not_cited")
    if not row.get("expected_citation_hit"):
        flags.append("expected_citation_not_hit")
    if not row.get("citation_faithful"):
        flags.append("citation_faithfulness_issue")
    return flags


def build_rows(
    *,
    triage_path: Path,
    reviewed_cases_path: Path,
    chunks_path: Path,
) -> list[dict[str, Any]]:
    triage_rows = [
        row
        for row in _load_jsonl(triage_path)
        if row.get("triage_cause") == "gold_metadata_fact_not_answer_requirement"
        and _metadata_facts(row.get("expected_required_facts") or [])
    ]
    cases = {str(case["case_id"]): case for case in _load_json(reviewed_cases_path)}
    chunks = _load_chunks(chunks_path)
    rows: list[dict[str, Any]] = []
    for row in triage_rows:
        case_id = str(row["case_id"])
        case = cases.get(case_id) or {}
        expected_citations = [str(item) for item in row.get("expected_citations") or []]
        answer_citations = [str(item) for item in row.get("citations") or []]
        citations = list(dict.fromkeys([*expected_citations, *answer_citations]))
        source_texts = [f"{citation}: {_chunk_text(citation, chunks)}" for citation in citations if _chunk_text(citation, chunks)]
        rows.append(
            {
                "review_status": "",
                "owner_note": "",
                "case_id": case_id,
                "query_group": row.get("query_group") or case.get("query_group") or "",
                "query": row.get("query") or case.get("query") or "",
                "current_expected_citations": " | ".join(expected_citations),
                "answer_citations": " | ".join(answer_citations),
                "current_expected_required_facts": " | ".join(map(str, row.get("expected_required_facts") or [])),
                "proposed_required_facts": " | ".join(_split_answer_facts(str(row.get("answer_excerpt") or ""))),
                "answer_excerpt": row.get("answer_excerpt") or "",
                "source_chunk_text": "\n\n".join(source_texts),
                "flags": ";".join(_flags(row)),
            }
        )
    return rows


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fields = [
        "review_status",
        "owner_note",
        "case_id",
        "query_group",
        "query",
        "current_expected_citations",
        "answer_citations",
        "current_expected_required_facts",
        "proposed_required_facts",
        "answer_excerpt",
        "source_chunk_text",
        "flags",
    ]
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def write_html(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    body = []
    for row in rows:
        body.append(
            "<tr>"
            "<td></td><td></td><td class='case'>{case_id}</td><td>{group}</td>"
            "<td class='query'>{query}</td><td class='citation'>{expected}</td><td class='citation'>{cited}</td>"
            "<td class='fact old'>{old_fact}</td><td class='fact proposed'>{proposed}</td>"
            "<td class='answer'>{answer}</td><td class='source'>{source}</td><td class='flags'>{flags}</td>"
            "</tr>".format(
                case_id=html.escape(str(row["case_id"])),
                group=html.escape(str(row["query_group"])),
                query=html.escape(str(row["query"])),
                expected=html.escape(str(row["current_expected_citations"])),
                cited=html.escape(str(row["answer_citations"])),
                old_fact=html.escape(str(row["current_expected_required_facts"])),
                proposed=html.escape(str(row["proposed_required_facts"])),
                answer=html.escape(str(row["answer_excerpt"])),
                source=html.escape(str(row["source_chunk_text"])),
                flags=html.escape(str(row["flags"])),
            )
        )
    document = f"""<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>RF10.5a Metadata Gold Cleanup Review</title>
  <style>
    body {{ font-family: Arial, sans-serif; margin: 24px; color: #1f2937; }}
    h1 {{ margin-bottom: 4px; }}
    .summary {{ margin: 12px 0 20px; }}
    table {{ border-collapse: collapse; width: 100%; font-size: 13px; }}
    th, td {{ border: 1px solid #d1d5db; padding: 8px; vertical-align: top; }}
    th {{ position: sticky; top: 0; background: #f3f4f6; z-index: 1; }}
    .case {{ min-width: 300px; }}
    .query {{ min-width: 280px; }}
    .citation {{ min-width: 220px; }}
    .fact, .answer, .source {{ min-width: 360px; }}
    .old {{ background: #fef2f2; }}
    .proposed {{ background: #f0fdf4; }}
    .flags {{ min-width: 180px; color: #7f1d1d; }}
    code {{ background: #f3f4f6; padding: 2px 4px; }}
  </style>
</head>
<body>
  <h1>RF10.5a Metadata Gold Cleanup Review</h1>
  <div class="summary">
    Rows: <code>{len(rows)}</code>.
    Fill <code>review_status</code> with <code>accept</code>, <code>edit</code>, or <code>reject</code> in the CSV before applying cleanup.
  </div>
  <table>
    <thead>
      <tr>
        <th>Review Status</th><th>Owner Note</th><th>Case</th><th>Group</th><th>Query</th>
        <th>Expected Citations</th><th>Answer Citations</th><th>Current Facts</th>
        <th>Proposed Facts</th><th>Answer Excerpt</th><th>Source Chunk Text</th><th>Flags</th>
      </tr>
    </thead>
    <tbody>
      {''.join(body)}
    </tbody>
  </table>
</body>
</html>
"""
    path.write_text(document, encoding="utf-8")


def build_report(*, triage_path: Path, reviewed_cases_path: Path, chunks_path: Path) -> dict[str, Any]:
    missing = []
    for name, path in {"triage": triage_path, "reviewed_cases": reviewed_cases_path, "chunks": chunks_path}.items():
        if not path.is_file():
            missing.append({"requirement": name, "status": "missing", "path": str(path)})
    if missing:
        return {"campaign": "RF10.5a", "decision": DECISION_BLOCKED, "missing": missing, "rows": []}
    rows = build_rows(triage_path=triage_path, reviewed_cases_path=reviewed_cases_path, chunks_path=chunks_path)
    return {
        "campaign": "RF10.5a",
        "decision": DECISION_READY,
        "missing": [],
        "inputs": {
            "triage": str(triage_path),
            "reviewed_cases": str(reviewed_cases_path),
            "chunks": str(chunks_path),
        },
        "review_rows": len(rows),
        "case_ids": [row["case_id"] for row in rows],
        "rows": rows,
    }


def write_artifacts(out_dir: Path, report: Mapping[str, Any]) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    rows = list(report.get("rows") or [])
    write_csv(out_dir / "rf10_5a_metadata_gold_cleanup_review.csv", rows)
    write_html(out_dir / "rf10_5a_metadata_gold_cleanup_review.html", rows)
    _write_json(out_dir / "rf10_5a_metadata_gold_cleanup_review_report.json", {k: v for k, v in report.items() if k != "rows"})
    _write_json(out_dir / "missing_requirements.json", report.get("missing") or [])
    lines = [
        "# RF10.5a Metadata Gold Cleanup Review",
        "",
        f"Decision: `{report['decision']}`",
        f"Review rows: `{report.get('review_rows', 0)}`",
        "",
        "## Case IDs",
        "",
    ]
    for case_id in report.get("case_ids") or []:
        lines.append(f"- `{case_id}`")
    (out_dir / "rf10_5a_metadata_gold_cleanup_review_summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--triage", type=Path, default=DEFAULT_TRIAGE)
    parser.add_argument("--reviewed-cases", type=Path, default=DEFAULT_REVIEWED_CASES)
    parser.add_argument("--chunks", type=Path, default=DEFAULT_CORPUS_CHUNKS)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--ci", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    args = build_parser().parse_args(argv)
    report = build_report(triage_path=args.triage, reviewed_cases_path=args.reviewed_cases, chunks_path=args.chunks)
    write_artifacts(args.out_dir, report)
    print(
        json.dumps(
            {"decision": report["decision"], "review_rows": report.get("review_rows", 0), "out_dir": str(args.out_dir)},
            ensure_ascii=False,
            sort_keys=True,
        )
    )
    return 1 if args.ci and report["missing"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
