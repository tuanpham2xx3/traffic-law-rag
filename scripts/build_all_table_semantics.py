"""Convert all accepted PDF-table regions into semantic sidecars.

The accepted audit is the only inventory source. Three known page-spanning
tables are stitched; the difficult TT-47 pages 52-53 are imported from the
visually verified pilot. Every output remains ``needs_semantic_review`` until
the aggregate fidelity/retrieval gates are run.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
from collections import Counter
from pathlib import Path
from typing import Any

import pdfplumber

from traffic_corpus.ingestion.table_semantics import (
    build_generic_semantic_facts,
    render_semantic_markdown,
    stitch_table_pages,
)


AUDIT = Path("data/laws/eval/research/pdf_table_candidate_audit_20260907.jsonl")
DEFAULT_OUT = Path("data/laws/curation/tables_v1/all_20260907")
PILOT_BASE = Path("data/laws/curation/tables_v1/pilot/TT-47-2024-BGTVT-p52-53-t1")


def _key(doc_id: str, page: int, candidate_no: int) -> tuple[str, int, int]:
    return doc_id, page, candidate_no


def _slug(value: str) -> str:
    return re.sub(r"[^a-zA-Z0-9._-]+", "_", value).strip("_")


def _load_accepted(path: Path) -> list[dict[str, Any]]:
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip() and json.loads(line).get("status") == "accepted"
    ]


def _make_groups(records: list[dict[str, Any]]) -> tuple[list[list[dict[str, Any]]], dict[tuple[str, int, int], str]]:
    by_key = {_key(r["doc_id"], r["page"], r["candidate_no"]): r for r in records}
    groups: list[list[dict[str, Any]]] = []
    assigned: dict[tuple[str, int, int], str] = {}

    # Each tuple is one accepted region. The first three groups are genuine
    # multi-page tables; the p52 portion is not an accepted candidate because
    # it is the continuation context for the already verified p53 region.
    spans = [
        ("TT-47-2024-BGTVT::p43-44::t1", [("TT-47-2024-BGTVT", 43, 1), ("TT-47-2024-BGTVT", 44, 1)]),
        ("TT-47-2024-BGTVT::p63-64::t1", [("TT-47-2024-BGTVT", 63, 1), ("TT-47-2024-BGTVT", 64, 1)]),
        ("TT-47-2024-BGTVT::p75-76::t1", [("TT-47-2024-BGTVT", 75, 1), ("TT-47-2024-BGTVT", 76, 1)]),
    ]
    for table_id, refs in spans:
        group = [by_key[ref] for ref in refs]
        groups.append(group)
        for ref in refs:
            assigned[ref] = table_id

    pilot_ref = ("TT-47-2024-BGTVT", 53, 1)
    assigned[pilot_ref] = "TT-47-2024-BGTVT::p52-53::t1"
    for record in records:
        ref = _key(record["doc_id"], record["page"], record["candidate_no"])
        if ref in assigned:
            continue
        table_id = f"{record['doc_id']}::p{record['page']}::t{record['candidate_no']}"
        groups.append([record])
        assigned[ref] = table_id
    return groups, assigned


def _extract_rows(pdf: Any, record: dict[str, Any]) -> tuple[list[list[Any]], int]:
    page = pdf.pages[record["page"] - 1]
    tables = page.crop(tuple(record["bbox"])).extract_tables()
    if not tables:
        return [], 0
    # A crop occasionally contains a tiny second layout table. The largest
    # grid is the accepted candidate; retain the count in the manifest.
    table = max(tables, key=lambda candidate: (len(candidate), sum(len(row) for row in candidate)))
    return table, len(tables)


def _normalize_variable_width(table_id: str, rows: list[list[Any]]) -> list[list[Any]]:
    """Collapse a one-off subcell column in the p63-64 continuation table.

    The PDF draws a nested detail cell for the ``Xi téc`` row only. pdfplumber
    therefore reports five cells on page 64 but four on page 63. Joining the
    detail into the subject column restores the stable four-column schema.
    """

    if table_id != "TT-47-2024-BGTVT::p63-64::t1":
        return rows
    normalized: list[list[Any]] = []
    for row in rows:
        if len(row) == 5:
            subject = " ".join(str(value).strip() for value in (row[1], row[2]) if value and str(value).strip())
            normalized.append([row[0], subject, row[3], row[4]])
        else:
            normalized.append(row)
    return normalized


def _semantic_headers_for(record: dict[str, Any], rows: list[list[Any]]) -> list[str] | None:
    if record["doc_id"] == "LAW-DUONGBO-2024" and record["page"] == 67 and record["candidate_no"] == 1:
        return ["Mã mục", "Nội dung/quy định", "Cơ quan/văn bản"]
    return None


def _context(record: dict[str, Any], pages: list[int]) -> str:
    return f"Trong {record['doc_id']}, bảng tại PDF trang {pages[0]}–{pages[-1]}:"


def _load_pilot() -> tuple[dict[str, Any], list[dict[str, Any]]]:
    manifest = json.loads(PILOT_BASE.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    facts = [json.loads(line) for line in PILOT_BASE.with_suffix(".facts.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    return manifest, facts


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--audit", type=Path, default=AUDIT)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()

    records = _load_accepted(args.audit)
    groups, assigned = _make_groups(records)
    expected = {_key(r["doc_id"], r["page"], r["candidate_no"]) for r in records}
    if set(assigned) != expected:
        raise RuntimeError(f"inventory mismatch: assigned={len(assigned)} expected={len(expected)}")

    args.out.mkdir(parents=True, exist_ok=True)
    aggregate_facts: list[dict[str, Any]] = []
    aggregate_tables: list[dict[str, Any]] = []
    pilot_manifest, pilot_facts = _load_pilot()
    pilot_record = next(r for r in records if _key(r["doc_id"], r["page"], r["candidate_no"]) == ("TT-47-2024-BGTVT", 53, 1))
    pilot_manifest["accepted_regions"] = [{"doc_id": pilot_record["doc_id"], "page": pilot_record["page"], "candidate_no": pilot_record["candidate_no"]}]
    aggregate_tables.append(pilot_manifest)
    aggregate_facts.extend(pilot_facts)
    pilot_stem = _slug(pilot_manifest["table_id"])
    for suffix in ("manifest.json", "facts.jsonl", "semantic.md"):
        source = PILOT_BASE.with_suffix(f".{suffix}")
        target = args.out / f"{pilot_stem}.{suffix}"
        shutil.copyfile(source, target)

    pdf_cache: dict[str, Any] = {}
    try:
        for group in groups:
            ref = _key(group[0]["doc_id"], group[0]["page"], group[0]["candidate_no"])
            if ref == ("TT-47-2024-BGTVT", 53, 1):
                continue
            source = group[0]["source"]
            if source not in pdf_cache:
                pdf_cache[source] = pdfplumber.open(source)
            pdf = pdf_cache[source]
            page_rows: list[list[list[Any]]] = []
            table_counts: list[int] = []
            for record in group:
                extracted, count = _extract_rows(pdf, record)
                # Apply after extraction because only this logical table has
                # a one-off nested cell that changes width between pages.
                table_id_hint = assigned[_key(group[0]["doc_id"], group[0]["page"], group[0]["candidate_no"])]
                extracted = _normalize_variable_width(table_id_hint, extracted)
                page_rows.append(extracted)
                table_counts.append(count)
            rows, operations = stitch_table_pages(page_rows)
            pages = [record["page"] for record in group]
            table_id = assigned[ref]
            semantic_headers = _semantic_headers_for(group[0], rows)
            manifest, facts = build_generic_semantic_facts(
                table_id=table_id,
                doc_id=group[0]["doc_id"],
                pages=pages,
                caption=f"Bảng vùng candidate tại trang {pages[0]}" if len(pages) == 1 else f"Bảng nối trang {pages[0]}–{pages[-1]}",
                rows=rows,
                context=_context(group[0], pages),
                semantic_headers=semantic_headers,
            )
            manifest["accepted_regions"] = [
                {"doc_id": record["doc_id"], "page": record["page"], "candidate_no": record["candidate_no"], "bbox": record["bbox"]}
                for record in group
            ]
            manifest["raw_page_rows"] = page_rows
            manifest["extraction_table_counts"] = table_counts
            manifest["stitch_operations"] = operations
            stem = _slug(table_id)
            (args.out / f"{stem}.manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            (args.out / f"{stem}.semantic.md").write_text(render_semantic_markdown(manifest, facts), encoding="utf-8")
            with (args.out / f"{stem}.facts.jsonl").open("w", encoding="utf-8", newline="\n") as handle:
                for fact in facts:
                    handle.write(json.dumps(fact.as_dict() if hasattr(fact, "as_dict") else fact, ensure_ascii=False, sort_keys=True) + "\n")
            aggregate_tables.append(manifest)
            aggregate_facts.extend([fact.as_dict() for fact in facts])
    finally:
        for pdf in pdf_cache.values():
            pdf.close()

    # Make the verified pilot visible in the same aggregate without copying or
    # mutating its source artifacts.
    (args.out / "table_manifest.jsonl").write_text("\n".join(json.dumps(row, ensure_ascii=False, sort_keys=True) for row in aggregate_tables) + "\n", encoding="utf-8")
    (args.out / "table_facts.jsonl").write_text("\n".join(json.dumps(row, ensure_ascii=False, sort_keys=True) for row in aggregate_facts) + "\n", encoding="utf-8")
    report = {
        "accepted_regions": len(records),
        "logical_tables": len(aggregate_tables),
        "facts": len(aggregate_facts),
        "pilot_regions_included": 1,
        "generic_tables_needing_review": sum(row.get("review_status") == "needs_semantic_review" for row in aggregate_tables),
        "facts_by_doc": dict(Counter(row["doc_id"] for row in aggregate_facts)),
        "output_dir": str(args.out),
    }
    (args.out / "conversion_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    review_rows: list[dict[str, Any]] = []
    for table in aggregate_tables:
        if table.get("review_status") != "needs_semantic_review":
            continue
        risks: list[str] = []
        if table.get("header_inferred"):
            risks.append("header_inferred")
        if len(table.get("pages") or []) > 1:
            risks.append("multi_page_stitch")
        if any(count > 1 for count in table.get("extraction_table_counts") or []):
            risks.append("multiple_tables_in_crop")
        if table.get("table_type") == "form_schema":
            risks.append("blank_form_or_field_schema")
        if not risks:
            risks.append("semantic_rewrite_review")
        review_rows.append({
            "table_id": table["table_id"],
            "doc_id": table["doc_id"],
            "pages": table["pages"],
            "fact_count": table["fact_count"],
            "risks": risks,
            "review_status": table["review_status"],
        })
    (args.out / "semantic_review_queue.jsonl").write_text(
        "\n".join(json.dumps(row, ensure_ascii=False, sort_keys=True) for row in review_rows) + "\n",
        encoding="utf-8",
    )
    queue_lines = [
        "# Semantic table review queue",
        "",
        f"- Tổng bảng cần semantic review: **{len(review_rows)}**",
        "- Đây là sidecar để review, chưa phải lệnh loại bảng khỏi corpus.",
        "",
        "| Table ID | Trang | Facts | Rủi ro |",
        "|---|---:|---:|---|",
    ]
    queue_lines.extend(
        f"| `{row['table_id']}` | {','.join(map(str, row['pages']))} | {row['fact_count']} | {', '.join(row['risks'])} |"
        for row in review_rows
    )
    (args.out / "semantic_review_queue.md").write_text("\n".join(queue_lines) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
