"""Build one human-review Markdown bundle for all converted table regions.

The semantic conversion remains a sidecar curation artifact.  This script only
assembles the per-table manifests/facts into one file so a reviewer can work
through the tables without opening 35 separate files.
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any, Iterable

from traffic_corpus.chunking.table_fact_chunks import normalize_form_symbols


DEFAULT_ROOT = Path("data/laws/curation/tables_v1/all_20260907")
DEFAULT_OUTPUT = Path("docs/03-corpus-data/table-review-bundle-2026-09-07.md")


def _load_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _stem(table_id: str) -> str:
    return table_id.replace("::", "_").replace(":", "_")


def _cell(value: Any) -> str:
    if value is None:
        return ""
    text = normalize_form_symbols(re.sub(r"\s+", " ", str(value)).strip())
    return text.replace("|", r"\|")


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


def _semantic_cell(value: Any) -> str:
    """Render source markers with an explicit meaning for human review."""

    text = _cell(value)
    if text == "---":
        return "không áp dụng (ký hiệu --- trong bản gốc)"
    return text


def _render_grid(headers: Iterable[Any], rows: Iterable[Iterable[Any]]) -> list[str]:
    header_values = [_cell(value) for value in headers]
    row_values = [[_cell(value) for value in row] for row in rows]
    width = max([len(header_values), *(len(row) for row in row_values)] or [0])
    if width == 0:
        return ["_(không có dữ liệu bảng)_"]
    header_values += [f"Cột {index}" for index in range(len(header_values) + 1, width + 1)]
    for row in row_values:
        row += [""] * (width - len(row))
    lines = [
        "| " + " | ".join(header_values) + " |",
        "| " + " | ".join("---" for _ in range(width)) + " |",
    ]
    lines.extend("| " + " | ".join(row) + " |" for row in row_values)
    return lines


def _header_key(value: Any) -> str:
    """Return a comparison key for detecting a repeated header row."""

    return re.sub(r"[^a-z0-9\u00c0-\u024f]+", "", str(value).lower())


def _is_repeated_header(row: list[Any], headers: list[Any]) -> bool:
    """Detect a row that repeats the semantic header, without dropping data rows."""

    if not headers or not row:
        return False
    values = list(row[: len(headers)]) + [""] * max(0, len(headers) - len(row))
    non_empty = [index for index, value in enumerate(values) if _cell(value)]
    if len(non_empty) < 2:
        return False
    return all(_header_key(values[index]) == _header_key(headers[index]) for index in non_empty)


def _is_layout_header(row: list[str], headers: list[str]) -> bool:
    """Detect merged/grouped headers that partially repeat the column labels."""

    if not headers or not row:
        return False
    matches = 0
    for index, value in enumerate(row[: len(headers)]):
        if not value:
            continue
        value_key = _header_key(value)
        header_key = _header_key(headers[index])
        if not value_key or not header_key:
            continue
        if value_key == header_key or value_key.startswith(header_key) or header_key.startswith(value_key):
            matches += 1
    return matches >= 2


def _row_key(value: str) -> str | None:
    """Extract a compact numbering key from a row's first populated cell."""

    match = re.match(r"^(\d+(?:\.\d+)*|[A-Za-z])(?:$|[.)]|\s)", value)
    return match.group(1) if match else None


def _render_semantic_rows(headers: Iterable[Any], rows: Iterable[Iterable[Any]]) -> list[str]:
    """Render every table row as explicit ``column=value`` pairs.

    OCR/table extraction often leaves grouped headers and merged cells in the
    normalized row list.  Repeated header rows are omitted; all other rows are
    retained and labelled so a reviewer can distinguish data from layout notes.
    Empty cells are explicit instead of silently disappearing, which makes
    missing values and merged-cell assumptions visible during manual review.
    """

    header_values = [_cell(value) for value in headers]
    row_values = [[_cell(value) for value in row] for row in rows]
    width = max([len(header_values), *(len(row) for row in row_values)] or [0])
    if width == 0:
        return ["_(không có dữ liệu bảng)_"]

    column_names = header_values + [f"Cột {index}" for index in range(len(header_values) + 1, width + 1)]
    column_names = [name or f"Cột {index}" for index, name in enumerate(column_names, start=1)]
    lines = [
        "- Cột chuẩn: " + "; ".join(column_names),
    ]
    data_index = 0
    for row_index, row in enumerate(row_values, start=1):
        if _is_repeated_header(row, header_values):
            continue
        values = row + [""] * (width - len(row))
        values = values[:width]
        populated = [(index, value) for index, value in enumerate(values) if value]
        non_empty = populated[0][1] if populated else ""
        pairs = [
            f"{column_names[index]}={_semantic_cell(value) or '(trống trong bản gốc)'}"
            for index, value in enumerate(values)
        ]
        if values[0] in {"a)", "b)", "c)", "d)"}:
            lines.append("- Dòng nhóm: " + "; ".join(f"{column_names[index]}={value}" for index, value in populated))
            continue
        if _is_layout_header(values, header_values) or (not values[0] and len(populated) <= 2):
            layout_pairs = [
                f"{column_names[index]}={value}"
                for index, value in populated
            ]
            if layout_pairs:
                lines.append("- Dòng bố cục/nhóm: " + "; ".join(layout_pairs))
            else:
                lines.append("- Dòng bố cục/nhóm: (trống trong bản gốc)")
            continue
        if not non_empty:
            row_label = f"không đánh số {row_index}"
        else:
            row_label = _row_key(non_empty)
            if row_label is None:
                data_index += 1
                row_label = f"không đánh số {data_index} ({non_empty})"
        lines.append(f"- Hàng {row_label}: " + "; ".join(pairs))
    return lines


def _review_rows(manifest: dict[str, Any], rows: Iterable[Iterable[Any]]) -> list[list[Any]]:
    """Apply source-confirmed review corrections without mutating sidecars."""

    result = [list(row) for row in rows]
    table_id = manifest.get("table_id", "")
    if manifest.get("doc_id") != "TT-47-2024-BGTVT" or table_id != "TT-47-2024-BGTVT::p63-64::t1":
        return result
    corrected: list[list[Any]] = []
    for row in result:
        if len(row) >= 2 and str(row[0]).strip() == "10" and "Xi téc" in str(row[1]):
            xe_o_to = row[2] if len(row) > 2 else ""
            ro_mooc = row[3] if len(row) > 3 else ""
            corrected.extend(
                [
                    ["10.1", "Xi téc — Vỏ xi téc ở trạng thái vận hành và trạng thái chịu áp suất (nếu có)", xe_o_to, ro_mooc],
                    ["10.2", "Xi téc — Mối hàn giữa xi téc và chân đỡ", xe_o_to, ro_mooc],
                ]
            )
        else:
            corrected.append(row)
    return corrected


def _review_facts(manifest: dict[str, Any], facts: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Keep the facts section aligned with source-confirmed row splits."""

    table_id = manifest.get("table_id", "")
    if manifest.get("doc_id") != "TT-47-2024-BGTVT" or table_id != "TT-47-2024-BGTVT::p63-64::t1":
        return facts
    corrected: list[dict[str, Any]] = []
    for fact in facts:
        if str(fact.get("row_key", "")).strip() != "10":
            corrected.append(fact)
            continue
        for suffix, subject in (
            ("10.1", "Xi téc — Vỏ xi téc ở trạng thái vận hành và trạng thái chịu áp suất (nếu có)"),
            ("10.2", "Xi téc — Mối hàn giữa xi téc và chân đỡ"),
        ):
            clone = dict(fact)
            cells = dict(fact.get("source_cells") or fact.get("raw_cells") or {})
            cells["STT"] = suffix
            cells["Nội dung tính toán"] = subject
            clone["fact_id"] = f"{fact.get('fact_id', table_id + '::10')}::{suffix}"
            clone["row_key"] = suffix
            clone["subject"] = subject
            clone["source_cells"] = cells
            clone["raw_cells"] = dict(cells)
            clone["fact_text"] = (
                f"Trong {manifest.get('doc_id')}, bảng tại PDF trang 63–64: Hàng {suffix} xác định {subject}; "
                "Nội dung cải tạo — Xe ô tô=có áp dụng; Nội dung cải tạo — Rơ moóc, sơ mi rơ moóc=có áp dụng."
            )
            corrected.append(clone)
    return corrected


def _slug(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")


def _page_label(pages: list[int]) -> str:
    if not pages:
        return "?"
    if len(pages) == 1:
        return str(pages[0])
    return f"{pages[0]}–{pages[-1]}"


def _risk(manifest: dict[str, Any]) -> str:
    risks: list[str] = []
    if manifest.get("review_status") == "verified_visual":
        risks.append("đã pilot/đối chiếu")
    else:
        risks.append("cần rà semantic")
    if manifest.get("header_inferred"):
        risks.append("suy luận header")
    if len(manifest.get("pages", [])) > 1:
        risks.append("ghép nhiều trang")
    if len(manifest.get("extraction_table_counts", [])) > 1:
        risks.append("nhiều vùng crop")
    if manifest.get("table_type") == "form_schema":
        risks.append("form/schema")
    return "; ".join(risks)


def _accepted_region_label(regions: list[dict[str, Any]]) -> str:
    labels: list[str] = []
    for region in regions:
        page = region.get("page", "?")
        candidate = region.get("candidate_no", "?")
        bbox = region.get("bbox")
        suffix = f", bbox={bbox}" if bbox else ""
        labels.append(f"p.{page}, candidate #{candidate}{suffix}")
    return "; ".join(labels) or "không có metadata vùng"


def _fact_source(fact: dict[str, Any]) -> str:
    pages = _page_label(fact.get("pages", []))
    row_key = _cell(fact.get("row_key")) or "(không đánh số)"
    cells = fact.get("source_cells") or fact.get("raw_cells") or {}
    pairs = [f"{_cell(key)}={_cell(value)}" for key, value in cells.items() if _cell(value)]
    cell_text = "; ".join(pairs) if pairs else "(các ô trống/biểu mẫu)"
    return f"trang {pages}; hàng {row_key}; ô nguồn: {cell_text}"


def build_bundle(root: Path = DEFAULT_ROOT, output: Path = DEFAULT_OUTPUT) -> dict[str, Any]:
    manifest_path = root / "table_manifest.jsonl"
    manifests = _load_jsonl(manifest_path)
    manifests.sort(key=lambda item: (item.get("doc_id", ""), item.get("pages", [10**9])[0], item.get("table_id", "")))

    verified = sum(item.get("review_status") == "verified_visual" for item in manifests)
    pending = len(manifests) - verified
    accepted_regions = sum(len(item.get("accepted_regions", [])) for item in manifests)
    bundle_date_match = re.search(r"\d{4}-\d{2}-\d{2}", output.name)
    bundle_date = bundle_date_match.group(0) if bundle_date_match else "2026-09-07"

    lines: list[str] = [
        f"# Gói review chuyển hóa bảng — {bundle_date}",
        "",
        "> Mục đích: rà thủ công một chỗ trước khi đưa semantic facts vào pipeline embedding. Không cần mở từng file riêng.",
        "> Cách dùng: đối chiếu **Bảng chuẩn hóa** với PDF theo trang/vùng; kiểm tra **Semantic facts**; cuối mỗi mục đánh dấu `PASS` hoặc `FIX`.",
        "",
        "## Tổng quan",
        "",
        f"- Nguồn sidecar: `{root.as_posix()}`",
        f"- Vùng được chấp nhận: **{accepted_regions}**",
        f"- Bảng logic sau khi ghép trang: **{len(manifests)}**",
        f"- Đã pilot/đối chiếu hình ảnh: **{verified}**",
        f"- Chờ review thủ công: **{pending}**",
        "- Bundle này chỉ phục vụ review; chưa tự động thay thế index BM25/dense production.",
        "",
        "## Mục lục nhanh",
        "",
        "| # | Table ID | Văn bản | Trang | Facts | Trạng thái | Rủi ro |",
        "|---:|---|---|---:|---:|---|---|",
    ]

    for index, manifest in enumerate(manifests, start=1):
        table_id = manifest.get("table_id", "(unknown)")
        anchor = _slug(table_id)
        status = manifest.get("review_status", "unknown")
        status_label = "PASS pilot" if status == "verified_visual" else "CHỜ REVIEW"
        pages = manifest.get("pages", [])
        lines.append(
            f"| {index} | [{table_id}](#{anchor}) | {manifest.get('doc_id', '')} | {_page_label(pages)} | {manifest.get('fact_count', 0)} | {status_label} | {_risk(manifest)} |"
        )

    for index, manifest in enumerate(manifests, start=1):
        table_id = manifest.get("table_id", "(unknown)")
        stem = _stem(table_id)
        facts_path = root / f"{stem}.facts.jsonl"
        facts = _load_jsonl(facts_path) if facts_path.exists() else []
        headers = manifest.get("semantic_header") or manifest.get("raw_header") or []
        rows = _review_rows(manifest, manifest.get("normalized_rows") or [])
        facts = _review_facts(manifest, facts)
        corrections = manifest.get("visual_corrections") or []
        lines.extend(
            [
                "",
                "---",
                "",
                f"## {index}. {table_id}",
                "",
                f"- **Văn bản:** `{manifest.get('doc_id', '')}`",
                f"- **Trang PDF:** `{_page_label(manifest.get('pages', []))}`",
                f"- **Loại/mode:** `{manifest.get('table_type', '')}` / `{manifest.get('mode', '')}`",
                f"- **Trạng thái:** `{manifest.get('review_status', 'unknown')}`",
                f"- **Source hash:** `{manifest.get('source_hash', '')}`",
                f"- **Vùng nguồn:** {_accepted_region_label(manifest.get('accepted_regions', []))}",
                "",
                "### A. Bảng chuẩn hóa để đối chiếu PDF",
                "",
            ]
        )
        lines.extend(_render_grid(headers, rows))
        lines.extend(
            [
                "",
                "### A2. Dòng semantic (cột → giá trị)",
                "",
                "> Mỗi hàng được viết lại theo dạng `tên cột=giá trị`; ô trống được giữ nguyên dưới dạng `(trống trong bản gốc)`. Dòng tiêu đề lặp bị bỏ qua, còn dòng nhóm/merged vẫn giữ để đối chiếu bố cục.",
                "",
            ]
        )
        lines.extend(_render_semantic_rows(headers, rows))
        if corrections:
            lines.extend(["", "**Hiệu chỉnh nhìn thấy/đã ghi nhận:**"])
            for correction in corrections:
                lines.append(f"- `{json.dumps(correction, ensure_ascii=False)}`")
        operations = manifest.get("stitch_operations") or []
        if operations:
            summary: dict[str, int] = {}
            for operation in operations:
                action = operation.get("action", "unknown")
                summary[action] = summary.get(action, 0) + 1
            op_text = "; ".join(f"{key}={value}" for key, value in sorted(summary.items()))
            lines.extend(["", f"**Thao tác parser:** {op_text}"])

        lines.extend(["", "### B. Semantic facts dự kiến dùng cho embedding", ""])
        if not facts:
            lines.append("_(không tìm thấy facts sidecar)_")
        else:
            for fact in facts:
                confidence = fact.get("confidence")
                confidence_label = f"; confidence={confidence}" if confidence is not None else ""
                lines.append(f"- **{_cell(fact.get('fact_id', ''))}** — {_display_fact_text(fact.get('fact_text', ''))}")
                lines.append(f"  - Nguồn: {_fact_source(fact)}{confidence_label}")

        lines.extend(
            [
                "",
                "### C. Checklist review",
                "",
                "- [ ] Header/cột được nhận diện đúng",
                "- [ ] Từng hàng, thứ tự và nội dung khớp PDF",
                "- [ ] Merged cell/hàng tiếp nối giữa các trang đúng",
                "- [ ] Số, đơn vị, ký hiệu, `x`, `---`, ô trống đúng nghĩa",
                "- [ ] Không có fact thừa hoặc mất fact",
                "- [ ] Có thể truy ngược fact về đúng trang/hàng/ô nguồn",
                "- **Kết luận:** `PASS` / `FIX`",
                "- **Ghi chú:**",
                "",
            ]
        )

    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text("\n".join(lines), encoding="utf-8")
    return {
        "output": str(output),
        "accepted_regions": accepted_regions,
        "logical_tables": len(manifests),
        "verified_visual": verified,
        "pending_review": pending,
        "facts": sum(item.get("fact_count", 0) for item in manifests),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    print(json.dumps(build_bundle(args.root, args.output), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
