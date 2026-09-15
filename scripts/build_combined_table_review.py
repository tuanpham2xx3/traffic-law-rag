"""Combine reviewed table sidecars into one human-review bundle.

This is intentionally review-only.  It never rewrites the production corpus
and it keeps pending rows visible so a reviewer can see what is not eligible
for indexing yet.
"""

from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from traffic_corpus.chunking.table_fact_chunks import normalize_form_symbols


APPROVED = {"verified", "verified_visual", "verified_manual_source"}


def _load_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _page_label(pages: list[Any]) -> str:
    if not pages:
        return "?"
    if len(pages) == 1:
        return str(pages[0])
    return f"{pages[0]}–{pages[-1]}"


def _cell(value: Any) -> str:
    if value is None:
        return ""
    return normalize_form_symbols(" ".join(str(value).split())).replace("|", r"\|")


def _display_fact_text(value: Any) -> str:
    """Render machine-friendly ``column=value`` facts naturally for reviewers."""

    text = _cell(value)
    parts: list[str] = []
    for segment in text.split(";"):
        segment = segment.strip()
        if not segment:
            continue
        if "=" in segment:
            key, value = segment.split("=", 1)
            segment = f"{key.strip()}: {value.strip() or '[trống]'}"
        parts.append(segment)
    return "; ".join(parts)


def _normalize_fact(fact: dict[str, Any]) -> dict[str, Any]:
    """Normalize form glyphs for derived facts while retaining raw_cells."""

    normalized = dict(fact)
    for key in ("fact_id", "table_id", "row_key", "caption", "subject", "fact_text", "embedding_text", "evidence"):
        if isinstance(normalized.get(key), str):
            normalized[key] = normalize_form_symbols(normalized[key])
    normalized["source_cells"] = {
        normalize_form_symbols(str(key)): normalize_form_symbols(value)
        for key, value in (fact.get("source_cells") or {}).items()
    }
    return normalized


def _normalize_manifest(manifest: dict[str, Any]) -> dict[str, Any]:
    normalized = dict(manifest)
    for key in ("table_id", "doc_id", "caption"):
        if isinstance(normalized.get(key), str):
            normalized[key] = normalize_form_symbols(normalized[key])
    for key in ("semantic_header", "normalized_rows", "raw_header", "raw_page_rows"):
        if key in normalized:
            value = normalized[key]
            if isinstance(value, list):
                normalized[key] = [
                    [normalize_form_symbols(cell) for cell in row] if isinstance(row, list)
                    else normalize_form_symbols(row)
                    for row in value
                ]
    return normalized


def _render_grid(headers: list[Any], rows: list[list[Any]]) -> list[str]:
    width = max([len(headers), *(len(row) for row in rows)] or [0])
    if width == 0:
        return ["_(không có dữ liệu bảng)_"]
    names = [_cell(value) or f"Cột {index}" for index, value in enumerate(headers, start=1)]
    names += [f"Cột {index}" for index in range(len(names) + 1, width + 1)]
    lines = ["| " + " | ".join(names) + " |", "| " + " | ".join("---" for _ in range(width)) + " |"]
    for row in rows:
        values = [_cell(value) for value in row[:width]] + [""] * max(0, width - len(row))
        lines.append("| " + " | ".join(values[:width]) + " |")
    return lines


def _fact_line(fact: dict[str, Any]) -> str:
    source = fact.get("source_cells") or fact.get("raw_cells") or {}
    pairs = "; ".join(f"{_cell(key)}: {_cell(value) or '[trống]'}" for key, value in source.items())
    source_label = pairs or "(form trống/schema, không có giá trị)"
    status = fact.get("review_status", "unknown")
    return f"- **{_cell(fact.get('fact_id', ''))}** [{status}] — {_display_fact_text(fact.get('fact_text', ''))}  \n  - Nguồn: trang {_page_label(fact.get('pages', []))}; ô nguồn: {source_label}"


def build_bundle(*, old_root: Path, new_root: Path, out_root: Path, output: Path) -> dict[str, Any]:
    manifests: list[dict[str, Any]] = []
    facts: list[dict[str, Any]] = []
    seen_tables: set[str] = set()
    seen_facts: set[str] = set()
    for root in (old_root, new_root):
        for manifest in _load_jsonl(root / "table_manifest.jsonl"):
            table_id = str(manifest.get("table_id", ""))
            if table_id and table_id not in seen_tables:
                manifests.append(_normalize_manifest(manifest))
                seen_tables.add(table_id)
        for fact in _load_jsonl(root / "table_facts.jsonl"):
            fact_id = str(fact.get("fact_id", ""))
            if fact_id and fact_id not in seen_facts:
                facts.append(_normalize_fact(fact))
                seen_facts.add(fact_id)

    manifests.sort(key=lambda row: (str(row.get("doc_id", "")), (row.get("pages") or [10**9])[0], str(row.get("table_id", ""))))
    table_type_by_id = {
        str(row.get("table_id", "")): str(row.get("table_type", ""))
        for row in manifests
        if row.get("table_id")
    }
    for fact in facts:
        if not fact.get("table_type"):
            inferred_type = table_type_by_id.get(str(fact.get("table_id", "")))
            if inferred_type:
                fact["table_type"] = inferred_type
    facts_by_table: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for fact in facts:
        facts_by_table[str(fact.get("table_id", ""))].append(fact)

    out_root.mkdir(parents=True, exist_ok=True)
    manifest_text = "".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in manifests)
    fact_text = "".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in facts)
    (out_root / "table_manifest.jsonl").write_text(manifest_text, encoding="utf-8", newline="\n")
    (out_root / "manifest.jsonl").write_text(manifest_text, encoding="utf-8", newline="\n")
    (out_root / "table_facts.jsonl").write_text(fact_text, encoding="utf-8", newline="\n")
    approved_facts = [row for row in facts if row.get("review_status") in APPROVED]
    (out_root / "approved_table_facts.jsonl").write_text(
        "".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in approved_facts),
        encoding="utf-8",
        newline="\n",
    )

    pending_tables = [row for row in manifests if row.get("review_status") not in {"verified_visual", "verified_manual_source"}]
    pending_facts = [row for row in facts if row.get("review_status") not in APPROVED]
    form_tables = [row for row in manifests if row.get("table_type") == "form_schema"]
    old_regions = sum(len(row.get("accepted_regions", [])) for row in _load_jsonl(old_root / "table_manifest.jsonl"))
    new_blocks = len(_load_jsonl(new_root / "table_manifest.jsonl"))
    report = {
        "logical_tables": len(manifests),
        "facts": len(facts),
        "approved_facts": len(approved_facts),
        "accepted_regions": old_regions,
        "accepted_blocks": old_regions + new_blocks,
        "pending_tables": len(pending_tables),
        "pending_facts": len(pending_facts),
        "form_schema_tables": len(form_tables),
        "facts_by_doc": dict(sorted(Counter(str(row.get("doc_id", "")) for row in facts).items())),
        "facts_by_table_type": dict(sorted(Counter(str(row.get("table_type", "")) for row in facts).items())),
        "source_sidecars": [str(old_root), str(new_root)],
        "production_data_modified": False,
    }
    (out_root / "conversion_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    queue = [
        "# Semantic review queue — combined table sidecars",
        "",
        "Pending tables remain visible here and are not eligible for a production index until manually verified.",
        "",
        "| Table ID | Văn bản | Trang | Loại | Facts | Trạng thái |",
        "|---|---|---:|---|---:|---|",
    ]
    for row in manifests:
        queue.append(
            f"| `{row.get('table_id', '')}` | `{row.get('doc_id', '')}` | {_page_label(row.get('pages', []))} | `{row.get('table_type', '')}` | {row.get('fact_count', 0)} | `{row.get('review_status', 'unknown')}` |"
        )
    (out_root / "semantic_review_queue.md").write_text("\n".join(queue) + "\n", encoding="utf-8", newline="\n")

    lines = [
        "# Gói review semantic bảng — 2026-09-09",
        "",
        "> Một file để rà trước khi đưa facts vào embedding/index. Đây là candidate review-only; không thay thế production corpus.",
        "",
        "## Tổng quan",
        "",
        f"- Bảng logic: **{len(manifests)}**; facts: **{len(facts)}**; form/schema: **{len(form_tables)}**.",
        f"- Bảng còn pending từ sidecar cũ: **{len(pending_tables)}**; fact pending: **{len(pending_facts)}**.",
        f"- Sidecar tổng hợp: `{out_root.as_posix()}`.",
        "- Fact mới ngoài TT-47 được gắn `verified_manual_source`; form rỗng chỉ có một schema fact, không bịa giá trị.",
        "- Dấu hiệu cần chú ý: TT-51 có STT 16 lặp trong nguồn gốc; hãy đối chiếu PDF trước khi promote.",
        "",
        "## Mục lục",
        "",
        "| # | Table ID | Văn bản | Trang | Facts | Trạng thái |",
        "|---:|---|---|---:|---:|---|",
    ]
    for number, row in enumerate(manifests, start=1):
        anchor = str(row.get("table_id", "")).lower().replace("::", "-").replace(" ", "-")
        lines.append(f"| {number} | [{row.get('table_id', '')}](#{anchor}) | {row.get('doc_id', '')} | {_page_label(row.get('pages', []))} | {row.get('fact_count', 0)} | `{row.get('review_status', 'unknown')}` |")

    for number, row in enumerate(manifests, start=1):
        table_id = str(row.get("table_id", ""))
        lines += [
            "", "---", "", f"## {number}. {table_id}", "",
            f"- Văn bản: `{row.get('doc_id', '')}`; PDF trang: `{_page_label(row.get('pages', []))}`; loại: `{row.get('table_type', '')}`; trạng thái: `{row.get('review_status', 'unknown')}`.",
            f"- Source hash: `{row.get('source_hash', '')}`.",
        ]
        if row.get("column_groups"):
            lines += ["", "### Cấu trúc cột gộp", "", "```json", json.dumps(row["column_groups"], ensure_ascii=False, indent=2), "```"]
        headers = row.get("semantic_header") or row.get("raw_header") or []
        normalized_rows = row.get("normalized_rows") or []
        if headers or normalized_rows:
            lines += ["", "### Bảng chuẩn hóa đối chiếu PDF", ""]
            lines.extend(_render_grid(headers, normalized_rows))
        lines += ["", "### Facts / schema dùng cho embedding", ""]
        table_facts = facts_by_table.get(table_id, [])
        if table_facts:
            lines.extend(_fact_line(fact) for fact in table_facts)
        else:
            lines.append("_(không có facts sidecar)_")
        lines += ["", "### Checklist", "", "- [ ] Header/cột đúng", "- [ ] Hàng/thứ tự/giá trị khớp PDF", "- [ ] Số, đơn vị, ký hiệu và ô trống đúng nghĩa", "- [ ] Không có fact thừa/mất", "- [ ] Truy ngược được về trang/ô nguồn", "- Kết luận: `PASS` / `FIX`", "- Ghi chú:", ""]

    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text("\n".join(lines), encoding="utf-8", newline="\n")
    return {**report, "output": str(output), "review_bundle": str(out_root)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--old-root", type=Path, default=Path("data/laws/curation/tables_v1/all_20260907"))
    parser.add_argument("--new-root", type=Path, default=Path("data/laws/curation/tables_v1/non_tt47_20260909"))
    parser.add_argument("--out-root", type=Path, default=Path("data/laws/curation/tables_v1/all_20260909"))
    parser.add_argument("--output", type=Path, default=Path("docs/03-corpus-data/table-review-bundle-all-2026-09-09.md"))
    args = parser.parse_args()
    print(json.dumps(build_bundle(old_root=args.old_root, new_root=args.new_root, out_root=args.out_root, output=args.output), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
