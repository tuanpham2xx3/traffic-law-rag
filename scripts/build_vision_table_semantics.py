"""Convert vision-transcribed legal tables into review-only semantic row facts."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any


ROMAN_RE = re.compile(r"^[IVXLCDM]+$", re.I)
MONEY_RE = re.compile(r"^\d{1,3}(?:[.,]\d{3})*$|^\d+$")


def _cell(value: Any) -> str:
    return re.sub(r"\s+", " ", str(value or "")).strip()


def build_facts(record: dict[str, Any]) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    doc_id = str(record["doc_id"])
    page = int(record["page"])
    columns = [_cell(value) or f"Cột {index + 1}" for index, value in enumerate(record.get("columns") or [])]
    table_id = f"{doc_id}::p{page}::vision-table"
    category = ""
    facts: list[dict[str, Any]] = []
    warnings: list[str] = []
    for ordinal, raw in enumerate(record.get("rows") or [], start=1):
        row = [_cell(value) for value in raw]
        if len(row) < len(columns):
            row += [""] * (len(columns) - len(row))
        elif len(row) > len(columns):
            warnings.append(f"row_{ordinal}:extra_cells")
            row = row[: len(columns) - 1] + [" | ".join(row[len(columns) - 1 :])]
        if row and ROMAN_RE.fullmatch(row[0]) and len(row) > 1 and not any(row[2:]):
            category = row[1]
            continue
        values = dict(zip(columns, row))
        nonempty = [value for value in row if value]
        if not nonempty:
            continue
        row_warnings: list[str] = []
        price_columns = [index for index, name in enumerate(columns) if re.search(r"mức giá|lần đầu|định kỳ", name, re.I)]
        for index in price_columns:
            value = row[index]
            if not value:
                row_warnings.append(f"missing_value:{columns[index]}")
            elif not MONEY_RE.fullmatch(value):
                row_warnings.append(f"non_numeric_value:{columns[index]}={value}")
        status = "needs_semantic_review" if row_warnings else "needs_source_review"
        pairs = [f"{name}: {value}" for name, value in values.items() if value]
        context = f"{category}. " if category else ""
        facts.append({
            "fact_id": f"{table_id}::row-{ordinal:03d}",
            "table_id": table_id,
            "doc_id": doc_id,
            "page_start": page,
            "page_end": page,
            "category": category or None,
            "values": values,
            "source_cells": values,
            "table_type": "generic_table",
            "caption": _cell(record.get("title")),
            "row_key": row[0] if row else "",
            "subject": row[1] if len(row) > 1 else (row[0] if row else ""),
            "fact_text": context + "; ".join(pairs) + ".",
            "embedding_text": context + "; ".join(pairs) + ". " + _cell(record.get("notes")),
            "notes": _cell(record.get("notes")),
            "review_status": status,
            "warnings": row_warnings,
        })
    manifest = {
        "table_id": table_id,
        "doc_id": doc_id,
        "pages": [page],
        "title": _cell(record.get("title")),
        "columns": columns,
        "row_count": len(record.get("rows") or []),
        "fact_count": len(facts),
        "review_status": "needs_semantic_review",
        "warnings": sorted(set(warnings)),
        "source": "vision_9router",
    }
    return manifest, facts


def stitch_continuation_facts(facts: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Attach a text-only first row on a new page to the preceding data row."""

    stitched: list[dict[str, Any]] = []
    for fact in facts:
        values = fact.get("values") or {}
        cells = list(values.values())
        first_blank = bool(cells) and not _cell(cells[0])
        text_cells = [(name, value) for name, value in values.items() if value and not re.search(r"mức giá|lần đầu|định kỳ", name, re.I)]
        price_values = [value for name, value in values.items() if re.search(r"mức giá|lần đầu|định kỳ", name, re.I)]
        is_continuation = first_blank and len(text_cells) == 1 and not any(price_values)
        previous = stitched[-1] if stitched else None
        if is_continuation and previous and previous["doc_id"] == fact["doc_id"] and int(previous["page_end"]) + 1 == int(fact["page_start"]):
            name, value = text_cells[0]
            previous_value = _cell((previous.get("values") or {}).get(name))
            previous["values"][name] = f"{previous_value} {value}".strip()
            previous["page_end"] = fact["page_end"]
            previous["fact_text"] = re.sub(
                rf"{re.escape(name)}: [^;]+",
                f"{name}: {previous['values'][name]}",
                previous["fact_text"],
                count=1,
            )
            previous.setdefault("operations", []).append(f"stitched_continuation_from_page_{fact['page_start']}")
            continue
        stitched.append(fact)
    return stitched


def _review_bundle(manifests: list[dict[str, Any]], facts: list[dict[str, Any]]) -> str:
    by_table: dict[str, list[dict[str, Any]]] = {}
    for fact in facts:
        by_table.setdefault(str(fact["table_id"]), []).append(fact)
    lines = [
        "# Review bảng giá - 6 PDF bổ sung",
        "",
        "> Nguồn sự thật là ảnh PDF. Toàn bộ fact dưới đây còn ở trạng thái review-only; chưa được đưa vào embedding.",
        "",
        f"- Bảng/trang: **{len(manifests)}**",
        f"- Semantic row facts: **{len(facts)}**",
        f"- Hàng có cảnh báo: **{sum(bool(f['warnings']) for f in facts)}**",
        "",
    ]
    for index, manifest in enumerate(manifests, start=1):
        table_id = str(manifest["table_id"])
        lines += [
            f"## {index}. {table_id}", "",
            f"- Tiêu đề: {manifest['title'] or '(tiếp nối bảng trang trước)'}",
            f"- Cột: {' | '.join(manifest['columns']) or '(không có bảng)'}",
            f"- Facts: {manifest['fact_count']}", "",
        ]
        for fact in by_table.get(table_id, []):
            warning = ", ".join(fact["warnings"]) or "không"
            lines += [f"- `{fact['fact_id']}` — {fact['fact_text']}  ", f"  Cảnh báo: `{warning}`"]
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input-root", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    records: list[dict[str, Any]] = []
    for path in sorted(args.input_root.glob("*.jsonl")):
        records += [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    records = [row for row in records if not row.get("error") and row.get("rows")]
    manifests: list[dict[str, Any]] = []
    facts: list[dict[str, Any]] = []
    for record in records:
        manifest, table_facts = build_facts(record)
        manifests.append(manifest)
        facts.extend(table_facts)
    facts = stitch_continuation_facts(facts)
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "table_manifest.jsonl").write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in manifests), encoding="utf-8")
    (args.out / "table_facts_pending.jsonl").write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in facts), encoding="utf-8")
    (args.out / "table_review_bundle.md").write_text(_review_bundle(manifests, facts), encoding="utf-8")
    summary = {
        "tables": len(manifests),
        "facts": len(facts),
        "facts_with_warnings": sum(bool(row["warnings"]) for row in facts),
        "approved_facts": 0,
    }
    (args.out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
