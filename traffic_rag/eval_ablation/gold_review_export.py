"""Export RF10.4a derived-gold review CSV and HTML."""

from __future__ import annotations

import argparse
import csv
import html
import json
import re
from pathlib import Path
from typing import Any, Mapping

from traffic_rag.eval_ablation.answer_benchmark import _fact_tokens, _load_chunks, _retrieval_map
from traffic_rag.eval_ablation.gold_expansion import _clean_fact, _sentences
from traffic_rag.eval_ablation.schemas import DEFAULT_CORPUS_CHUNKS


DEFAULT_ADDITIONS = Path("data/laws/eval/rf10_4a/eval_set/gold_expansion_additions.json")
DEFAULT_EXPANDED_CASES = Path("data/laws/eval/rf10_4a/eval_set/eval_cases_expanded.json")
DEFAULT_RETRIEVAL_RESULTS = Path("data/laws/eval/rf10/retrieval_benchmark_official/rf10_retrieval_benchmark_results.jsonl")
DEFAULT_OUT_DIR = Path("data/laws/eval/rf10_4a/gold_review")


def _load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _normalize(text: Any) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip()


def _chunk_text(chunk: Mapping[str, Any] | None) -> str:
    if not chunk:
        return ""
    return _normalize(chunk.get("text") or chunk.get("enriched_text") or "")


def _support_sentence(fact: str, chunk_text: str) -> str:
    fact_norm = _normalize(fact).casefold()
    best = ""
    best_overlap = -1
    fact_tokens = _fact_tokens(fact)
    for sentence in _sentences(chunk_text):
        cleaned = _clean_fact(sentence)
        if not cleaned:
            continue
        cleaned_norm = cleaned.casefold()
        if fact_norm and fact_norm in cleaned_norm:
            return cleaned
        overlap = len(fact_tokens & _fact_tokens(cleaned))
        if overlap > best_overlap:
            best = cleaned
            best_overlap = overlap
    return best


def _flags(*, case: Mapping[str, Any], fact: str, support: str, citation: str, retrieved: list[str]) -> list[str]:
    flags: list[str] = []
    lowered = fact.casefold()
    if not support:
        flags.append("no_support_sentence")
    elif len(_fact_tokens(fact) & _fact_tokens(support)) / max(1, len(_fact_tokens(fact))) < 0.75:
        flags.append("weak_support_match")
    if citation not in retrieved:
        flags.append("expected_citation_not_retrieved")
    if "|" in fact or "validity metadata" in lowered:
        flags.append("metadata_or_heading_noise")
    if "công báo" in lowered or "cong bao" in lowered:
        flags.append("publication_header_noise")
    if len(fact) < 40:
        flags.append("too_short")
    if len(fact) > 260:
        flags.append("too_long")
    if len(_fact_tokens(case.get("query")) & _fact_tokens(fact)) < 2 and str(case.get("query_group")) != "exact_guard":
        flags.append("low_query_overlap")
    if re.fullmatch(r"(điều|khoản|điểm)\s+[\w\s.,;-]+", lowered):
        flags.append("heading_like")
    return flags


def _recommendation(flags: list[str]) -> str:
    severe = {
        "no_support_sentence",
        "metadata_or_heading_noise",
        "publication_header_noise",
        "expected_citation_not_retrieved",
        "heading_like",
    }
    if severe & set(flags):
        return "edit_or_reject"
    if flags:
        return "review"
    return "accept"


def build_rows(
    *,
    additions_path: Path,
    expanded_cases_path: Path,
    chunks_path: Path,
    retrieval_results_path: Path,
) -> list[dict[str, Any]]:
    additions = _load_json(additions_path)
    cases = {str(case["case_id"]): case for case in _load_json(expanded_cases_path)}
    chunks = _load_chunks(chunks_path)
    retrieval = _retrieval_map(retrieval_results_path)
    rows: list[dict[str, Any]] = []
    for addition in additions:
        case_id = str(addition["case_id"])
        case = cases.get(case_id) or {}
        retrieved = [str(item) for item in (retrieval.get(case_id) or {}).get("retrieved_citations") or []]
        citations = [str(item) for item in addition.get("expected_citations") or []]
        for fact_index, fact in enumerate(addition.get("derived_required_facts") or [], start=1):
            fact = str(fact)
            citation = citations[min(fact_index - 1, len(citations) - 1)] if citations else ""
            if citation not in chunks and citations:
                citation = citations[0]
            chunk = chunks.get(citation)
            evidence = _chunk_text(chunk)
            support = _support_sentence(fact, evidence)
            flags = _flags(case=case, fact=fact, support=support, citation=citation, retrieved=retrieved)
            rows.append(
                {
                    "case_id": case_id,
                    "query_group": case.get("query_group") or addition.get("query_group"),
                    "query": case.get("query") or "",
                    "fact_index": fact_index,
                    "expected_citation": citation,
                    "citation_in_retrieved": citation in retrieved,
                    "derived_fact": fact,
                    "support_sentence": support,
                    "source_chunk_text": evidence,
                    "flags": ";".join(flags),
                    "recommendation": _recommendation(flags),
                    "manual_status": "",
                    "manual_note": "",
                }
            )
    return rows


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fields = [
        "recommendation",
        "manual_status",
        "manual_note",
        "case_id",
        "query_group",
        "query",
        "fact_index",
        "expected_citation",
        "citation_in_retrieved",
        "derived_fact",
        "support_sentence",
        "flags",
        "source_chunk_text",
    ]
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def write_html(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    counts: dict[str, int] = {}
    for row in rows:
        counts[str(row["recommendation"])] = counts.get(str(row["recommendation"]), 0) + 1
    body = []
    for row in rows:
        rec = str(row["recommendation"])
        body.append(
            "<tr class='{rec}'>"
            "<td>{rec}</td><td></td><td></td><td>{group}</td><td class='case'>{case_id}</td>"
            "<td class='query'>{query}</td><td>{citation}</td><td class='fact'>{fact}</td>"
            "<td class='support'>{support}</td><td class='flags'>{flags}</td>"
            "</tr>".format(
                rec=html.escape(rec),
                group=html.escape(str(row["query_group"])),
                case_id=html.escape(str(row["case_id"])),
                query=html.escape(str(row["query"])),
                citation=html.escape(str(row["expected_citation"])),
                fact=html.escape(str(row["derived_fact"])),
                support=html.escape(str(row["support_sentence"])),
                flags=html.escape(str(row["flags"])),
            )
        )
    document = f"""<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>RF10.4a Derived Gold Review</title>
  <style>
    body {{ font-family: Arial, sans-serif; margin: 24px; color: #1f2937; }}
    h1 {{ margin-bottom: 4px; }}
    .summary {{ margin: 12px 0 20px; }}
    table {{ border-collapse: collapse; width: 100%; font-size: 13px; }}
    th, td {{ border: 1px solid #d1d5db; padding: 8px; vertical-align: top; }}
    th {{ position: sticky; top: 0; background: #f3f4f6; z-index: 1; }}
    tr.accept {{ background: #f0fdf4; }}
    tr.review {{ background: #fff7ed; }}
    tr.edit_or_reject {{ background: #fef2f2; }}
    .case {{ min-width: 260px; }}
    .query {{ min-width: 260px; }}
    .fact, .support {{ min-width: 320px; }}
    .flags {{ min-width: 160px; color: #7f1d1d; }}
    code {{ background: #f3f4f6; padding: 2px 4px; }}
  </style>
</head>
<body>
  <h1>RF10.4a Derived Gold Review</h1>
  <div class="summary">
    Rows: <code>{len(rows)}</code>
    Accept: <code>{counts.get('accept', 0)}</code>
    Review: <code>{counts.get('review', 0)}</code>
    Edit/Reject: <code>{counts.get('edit_or_reject', 0)}</code>
  </div>
  <table>
    <thead>
      <tr>
        <th>Recommendation</th><th>Manual Status</th><th>Manual Note</th><th>Group</th><th>Case</th>
        <th>Query</th><th>Citation</th><th>Derived Fact</th><th>Support Sentence</th><th>Flags</th>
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


def write_summary(path: Path, rows: list[dict[str, Any]]) -> None:
    counts: dict[str, int] = {}
    flag_counts: dict[str, int] = {}
    for row in rows:
        counts[str(row["recommendation"])] = counts.get(str(row["recommendation"]), 0) + 1
        for flag in str(row.get("flags") or "").split(";"):
            if flag:
                flag_counts[flag] = flag_counts.get(flag, 0) + 1
    payload = {
        "rows": len(rows),
        "recommendation_counts": dict(sorted(counts.items())),
        "flag_counts": dict(sorted(flag_counts.items())),
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def build_case_rows(fact_rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    grouped: dict[str, list[dict[str, Any]]] = {}
    for row in fact_rows:
        grouped.setdefault(str(row["case_id"]), []).append(row)
    case_rows: list[dict[str, Any]] = []
    rank = {"edit_or_reject": 3, "review": 2, "accept": 1}
    for case_id, rows in grouped.items():
        recommendations = [str(row["recommendation"]) for row in rows]
        case_rec = max(recommendations, key=lambda value: rank.get(value, 0))
        flags = sorted({flag for row in rows for flag in str(row.get("flags") or "").split(";") if flag})
        citations = []
        for row in rows:
            citation = str(row.get("expected_citation") or "")
            if citation and citation not in citations:
                citations.append(citation)
        facts = [f"{row['fact_index']}. {row['derived_fact']}" for row in rows]
        supports = [f"{row['fact_index']}. {row['support_sentence']}" for row in rows]
        first = rows[0]
        case_rows.append(
            {
                "recommendation": case_rec,
                "manual_status": "",
                "manual_note": "",
                "case_id": case_id,
                "query_group": first.get("query_group") or "",
                "query": first.get("query") or "",
                "fact_count": len(rows),
                "expected_citations": "\n".join(citations),
                "derived_facts": "\n".join(facts),
                "support_sentences": "\n".join(supports),
                "flags": ";".join(flags),
            }
        )
    return sorted(case_rows, key=lambda row: (rank.get(str(row["recommendation"]), 0), str(row["query_group"]), str(row["case_id"])), reverse=True)


def write_case_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fields = [
        "recommendation",
        "manual_status",
        "manual_note",
        "case_id",
        "query_group",
        "query",
        "fact_count",
        "expected_citations",
        "derived_facts",
        "support_sentences",
        "flags",
    ]
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def write_case_html(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    counts: dict[str, int] = {}
    for row in rows:
        counts[str(row["recommendation"])] = counts.get(str(row["recommendation"]), 0) + 1
    body = []
    for row in rows:
        rec = str(row["recommendation"])
        body.append(
            "<tr class='{rec}'>"
            "<td>{rec}</td><td></td><td></td><td>{group}</td><td class='case'>{case_id}</td>"
            "<td class='query'>{query}</td><td>{fact_count}</td><td class='citation'>{citations}</td>"
            "<td class='fact'>{facts}</td><td class='support'>{supports}</td><td class='flags'>{flags}</td>"
            "</tr>".format(
                rec=html.escape(rec),
                group=html.escape(str(row["query_group"])),
                case_id=html.escape(str(row["case_id"])),
                query=html.escape(str(row["query"])),
                fact_count=html.escape(str(row["fact_count"])),
                citations="<br>".join(html.escape(part) for part in str(row["expected_citations"]).splitlines()),
                facts="<br>".join(html.escape(part) for part in str(row["derived_facts"]).splitlines()),
                supports="<br>".join(html.escape(part) for part in str(row["support_sentences"]).splitlines()),
                flags=html.escape(str(row["flags"])),
            )
        )
    document = f"""<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>RF10.4a Case-Level Derived Gold Review</title>
  <style>
    body {{ font-family: Arial, sans-serif; margin: 24px; color: #1f2937; }}
    h1 {{ margin-bottom: 4px; }}
    .summary {{ margin: 12px 0 20px; }}
    table {{ border-collapse: collapse; width: 100%; font-size: 13px; }}
    th, td {{ border: 1px solid #d1d5db; padding: 8px; vertical-align: top; }}
    th {{ position: sticky; top: 0; background: #f3f4f6; z-index: 1; }}
    tr.accept {{ background: #f0fdf4; }}
    tr.review {{ background: #fff7ed; }}
    tr.edit_or_reject {{ background: #fef2f2; }}
    .case {{ min-width: 260px; }}
    .query {{ min-width: 280px; }}
    .citation {{ min-width: 220px; }}
    .fact, .support {{ min-width: 360px; }}
    .flags {{ min-width: 160px; color: #7f1d1d; }}
    code {{ background: #f3f4f6; padding: 2px 4px; }}
  </style>
</head>
<body>
  <h1>RF10.4a Case-Level Derived Gold Review</h1>
  <div class="summary">
    Cases: <code>{len(rows)}</code>
    Accept: <code>{counts.get('accept', 0)}</code>
    Review: <code>{counts.get('review', 0)}</code>
    Edit/Reject: <code>{counts.get('edit_or_reject', 0)}</code>
  </div>
  <table>
    <thead>
      <tr>
        <th>Recommendation</th><th>Manual Status</th><th>Manual Note</th><th>Group</th><th>Case</th>
        <th>Query</th><th>Facts</th><th>Citations</th><th>Derived Facts</th><th>Support Sentences</th><th>Flags</th>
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


def write_case_summary(path: Path, rows: list[dict[str, Any]]) -> None:
    counts: dict[str, int] = {}
    for row in rows:
        counts[str(row["recommendation"])] = counts.get(str(row["recommendation"]), 0) + 1
    payload = {
        "cases": len(rows),
        "recommendation_counts": dict(sorted(counts.items())),
        "fact_rows": sum(int(row["fact_count"]) for row in rows),
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--additions", type=Path, default=DEFAULT_ADDITIONS)
    parser.add_argument("--expanded-cases", type=Path, default=DEFAULT_EXPANDED_CASES)
    parser.add_argument("--chunks", type=Path, default=DEFAULT_CORPUS_CHUNKS)
    parser.add_argument("--retrieval-results", type=Path, default=DEFAULT_RETRIEVAL_RESULTS)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    rows = build_rows(
        additions_path=args.additions,
        expanded_cases_path=args.expanded_cases,
        chunks_path=args.chunks,
        retrieval_results_path=args.retrieval_results,
    )
    write_csv(args.out_dir / "rf10_4a_derived_gold_review.csv", rows)
    write_html(args.out_dir / "rf10_4a_derived_gold_review.html", rows)
    write_summary(args.out_dir / "rf10_4a_derived_gold_review_summary.json", rows)
    case_rows = build_case_rows(rows)
    write_case_csv(args.out_dir / "rf10_4a_derived_gold_case_review.csv", case_rows)
    write_case_html(args.out_dir / "rf10_4a_derived_gold_case_review.html", case_rows)
    write_case_summary(args.out_dir / "rf10_4a_derived_gold_case_review_summary.json", case_rows)
    print(json.dumps({"cases": len(case_rows), "rows": len(rows), "out_dir": str(args.out_dir)}, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
