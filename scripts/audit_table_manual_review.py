"""Inventory Markdown tables that need manual review before RAG release.

The OCR pipeline intentionally keeps uncertain tables instead of silently
rewriting legal content.  This audit creates a per-table ledger so a reviewer
can check the source PDF page-by-page.
"""

from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from pathlib import Path


PAGE_MARKER = re.compile(r"<!--\s*tc_page:\s*(\d+)\s+method:\s*[^>]+-->")
TABLE_LINE = re.compile(r"^\s*\|.*\|\s*$")


def _cells(line: str) -> list[str]:
    value = line.strip()
    if value.startswith("|"):
        value = value[1:]
    if value.endswith("|"):
        value = value[:-1]
    return [part.strip() for part in value.split("|")]


def _is_separator(line: str) -> bool:
    cells = _cells(line)
    return bool(cells) and all(re.fullmatch(r":?-{3,}:?", cell) for cell in cells)


def _page_at(markers: list[re.Match[str]], offset: int) -> int | None:
    page: int | None = None
    for marker in markers:
        if marker.start() > offset:
            break
        page = int(marker.group(1))
    return page


def _normalise(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip().casefold()


def _has_repeated_prefix(row: list[str]) -> bool:
    values = [_normalise(cell) for cell in row if len(_normalise(cell)) >= 24]
    for index, left in enumerate(values):
        for right in values[index + 1 :]:
            common = 0
            for left_char, right_char in zip(left, right):
                if left_char != right_char:
                    break
                common += 1
            if common >= 32 and common >= min(len(left), len(right)) * 0.55:
                return True
    return False


def _audit_table(
    *,
    doc_id: str,
    path: Path,
    page: int | None,
    start_line: int,
    lines: list[str],
    following_lines: list[str],
) -> dict[str, object]:
    rows = [_cells(line) for line in lines]
    separator_count = sum(_is_separator(line) for line in lines)
    column_counts = [len(row) for row in rows]
    nonempty_cells = [cell for row in rows for cell in row if cell]
    duplicate_cells = [
        value
        for value, count in Counter(_normalise(cell) for cell in nonempty_cells).items()
        if len(value) >= 24 and count >= 2
    ]
    duplicate_rows = 0
    for row in rows:
        values = [_normalise(cell) for cell in row if len(_normalise(cell)) >= 24]
        if values and (len(values) != len(set(values)) or _has_repeated_prefix(row)):
            duplicate_rows += 1

    explanation = bool(
        following_lines
        and re.search(r"^\s*>?\s*Diễn giải:", following_lines[0], re.I)
    )
    risks: list[str] = []
    if separator_count == 0:
        risks.append("no_markdown_separator")
    if len(set(column_counts)) > 1:
        risks.append("inconsistent_column_count")
    if duplicate_rows or duplicate_cells:
        risks.append("duplicated_cell_content")
    if explanation:
        risks.append("auto_explanation_after_table")
    if max((len(line) for line in lines), default=0) > 900:
        risks.append("overlong_row")

    if any(risk in risks for risk in ("duplicated_cell_content", "inconsistent_column_count")):
        severity = "high"
    elif risks:
        severity = "medium"
    else:
        severity = "low"

    preview = " ".join(line.strip() for line in lines[:2])
    return {
        "doc_id": doc_id,
        "path": str(path),
        "page": page,
        "start_line": start_line,
        "end_line": start_line + len(lines) - 1,
        "row_count": len(rows),
        "column_counts": column_counts,
        "separator_count": separator_count,
        "severity": severity,
        "risks": risks,
        "duplicate_cell_count": len(duplicate_cells),
        "preview": preview[:500],
    }


def audit_document(doc_id: str, path: Path) -> list[dict[str, object]]:
    text = path.read_text(encoding="utf-8")
    lines = text.splitlines()
    markers = list(PAGE_MARKER.finditer(text))
    records: list[dict[str, object]] = []
    index = 0
    offset = 0
    while index < len(lines):
        line = lines[index]
        if not TABLE_LINE.match(line):
            offset += len(line) + 1
            index += 1
            continue
        start = index
        block: list[str] = []
        while index < len(lines) and TABLE_LINE.match(lines[index]):
            block.append(lines[index])
            index += 1
        following = lines[index : index + 1]
        records.append(
            _audit_table(
                doc_id=doc_id,
                path=path,
                page=_page_at(markers, offset),
                start_line=start + 1,
                lines=block,
                following_lines=following,
            )
        )
        offset += sum(len(value) + 1 for value in block)
    return records


def _markdown(records: list[dict[str, object]], *, generated: str) -> str:
    by_doc: dict[str, list[dict[str, object]]] = {}
    for record in records:
        by_doc.setdefault(str(record["doc_id"]), []).append(record)
    flagged = [record for record in records if record["severity"] != "low"]
    lines = [
        "# Table manual-review ledger",
        "",
        f"Generated: `{generated}`",
        "",
        "Mỗi record trỏ về trang PDF và dòng Markdown tương ứng. Bảng mức `high` phải đối chiếu PDF trước khi index RAG; không tự động sửa nội dung pháp lý.",
        "",
        f"- Tổng bảng/table-like blocks: **{len(records)}**",
        f"- Cần review (medium/high): **{len(flagged)}**",
        "",
        "## Tổng quan theo file",
        "",
        "| Doc | Tổng bảng | High | Medium | Low | Trang cần xem |",
        "|---|---:|---:|---:|---:|---|",
    ]
    for doc_id, items in sorted(by_doc.items()):
        pages = sorted({str(item["page"]) for item in items if item["severity"] != "low"})
        counts = Counter(str(item["severity"]) for item in items)
        lines.append(
            f"| `{doc_id}` | {len(items)} | {counts['high']} | {counts['medium']} | {counts['low']} | {', '.join(pages) or '—'} |"
        )
    lines.extend(["", "## Bảng cần kiểm thủ công", ""])
    if not flagged:
        lines.append("Không có bảng bị đánh dấu medium/high.")
    else:
        lines.extend([
            "| Severity | Doc | Trang | Dòng | Shape | Risk | Preview |",
            "|---|---|---:|---:|---|---|---|",
        ])
        for record in flagged:
            shape = ",".join(str(value) for value in record["column_counts"])
            preview = str(record["preview"]).replace("|", "\\|")
            lines.append(
                f"| {record['severity']} | `{record['doc_id']}` | {record['page'] or '—'} | "
                f"{record['start_line']}-{record['end_line']} | `{shape}` | "
                f"{', '.join(record['risks'])} | {preview} |"
            )
    lines.extend(["", "## Cách kiểm", "", "1. Mở đúng trang PDF theo cột `Trang`.", "2. So từng cột/hàng với block Markdown ở dòng đã ghi.", "3. Nếu bảng sai, giữ bản gốc và tạo bản sửa có log; không xoá bảng chỉ vì parser báo rủi ro.", ""])
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--index", type=Path, default=Path("data/laws/preprocessed/_runs/ocr_v2/final_candidates_20260907.json"))
    parser.add_argument("--output-md", type=Path, default=Path("docs/03-corpus-data/table-manual-review-2026-09-07.md"))
    parser.add_argument("--output-jsonl", type=Path, default=Path("data/laws/eval/research/table_manual_review_20260907.jsonl"))
    args = parser.parse_args()

    index = json.loads(args.index.read_text(encoding="utf-8"))
    records: list[dict[str, object]] = []
    for row in index["documents"]:
        path = Path(row["candidate"])
        if path.exists():
            records.extend(audit_document(str(row["doc_id"]), path))

    args.output_md.parent.mkdir(parents=True, exist_ok=True)
    args.output_md.write_text(_markdown(records, generated="2026-09-07"), encoding="utf-8")
    args.output_jsonl.parent.mkdir(parents=True, exist_ok=True)
    args.output_jsonl.write_text(
        "".join(json.dumps(record, ensure_ascii=False) + "\n" for record in records),
        encoding="utf-8",
    )
    print(json.dumps({
        "tables": len(records),
        "flagged": sum(record["severity"] != "low" for record in records),
        "high": sum(record["severity"] == "high" for record in records),
        "medium": sum(record["severity"] == "medium" for record in records),
        "output_md": str(args.output_md),
        "output_jsonl": str(args.output_jsonl),
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
