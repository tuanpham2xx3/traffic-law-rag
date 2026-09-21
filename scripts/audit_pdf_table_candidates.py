"""Audit pdfplumber table candidates against source-PDF geometry.

This is a read-only diagnostic. It does not rewrite OCR candidates. The report
keeps accepted and rejected candidates separate so a reviewer can distinguish a
real Markdown table from a detector warning on ordinary flowing text.
"""

from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from pathlib import Path
from typing import Any

import pdfplumber

from traffic_corpus.ingestion.extract import TABLE_SETTINGS
from traffic_corpus.ingestion.tables import _cell_str, is_likely_real_table


FRONTMATTER = re.compile(r"\A---\r?\n(.*?)\r?\n---\r?\n", re.S)


def _source_pdf(candidate: Path, raw_root: Path) -> Path | None:
    text = candidate.read_text(encoding="utf-8")
    match = re.search(r"(?m)^source_pdf:\s*(.+?)\s*$", text)
    if not match:
        return None
    value = match.group(1).strip().strip('"')
    source = Path(value)
    if source.is_absolute() and source.exists():
        return source

    # Old OCR frontmatter may retain an absolute path from the machine where
    # it was extracted. Recover only the portable suffix below data/laws/raw;
    # never make this workspace depend on that former checkout.
    normalized = value.replace("\\", "/")
    marker = "/data/laws/raw/"
    if marker in normalized:
        source = Path(normalized.split(marker, 1)[1])
    elif source.is_absolute():
        source = Path(source.name)
    return raw_root / source


def _metrics(rows: list[list[Any]]) -> dict[str, object]:
    total = sum(len(row) for row in rows)
    nonempty = [
        _cell_str(cell)
        for row in rows
        for cell in row
        if _cell_str(cell)
    ]
    ncols = max((len(row) for row in rows), default=0)
    sentence_cells = sum(1 for cell in nonempty if len(cell) >= 40 and len(cell.split()) >= 6)
    occupancy = [sum(bool(_cell_str(cell)) for cell in row) for row in rows]
    return {
        "rows": len(rows),
        "max_columns": ncols,
        "total_cells": total,
        "empty_cells": total - len(nonempty),
        "empty_ratio": round((total - len(nonempty)) / total, 3) if total else 1.0,
        "sentence_cells": sentence_cells,
        "mean_occupancy": round(sum(occupancy) / len(occupancy), 3) if occupancy else 0.0,
        "text_chars": sum(len(cell) for cell in nonempty),
    }


def _geometry(page: Any, bbox: tuple[float, float, float, float]) -> dict[str, int]:
    """Count line-like objects that overlap a candidate bbox.

    ``pdfplumber`` exposes rectangle edges separately from actual line objects.
    Keeping both counts in the report makes decorative text rectangles visible
    instead of treating them as proof of a real table.
    """
    x0, top, x1, bottom = bbox

    def overlaps(edge: dict[str, Any]) -> bool:
        ex0 = float(edge.get("x0", 0))
        ex1 = float(edge.get("x1", ex0))
        etop = float(edge.get("top", edge.get("y0", 0)))
        ebottom = float(edge.get("bottom", edge.get("y1", etop)))
        return ex1 >= x0 and ex0 <= x1 and ebottom >= top and etop <= bottom

    line_edges = [edge for edge in (getattr(page, "lines", []) or []) if overlaps(edge)]
    rect_edges = [edge for edge in (getattr(page, "rect_edges", []) or []) if overlaps(edge)]
    return {"line_objects": len(line_edges), "rectangle_edges": len(rect_edges)}


def audit(index: Path, raw_root: Path) -> list[dict[str, object]]:
    payload = json.loads(index.read_text(encoding="utf-8"))
    records: list[dict[str, object]] = []
    for item in payload.get("documents", []):
        doc_id = str(item.get("doc_id", ""))
        candidate = Path(str(item.get("candidate", "")))
        if not candidate.exists():
            continue
        source = _source_pdf(candidate, raw_root)
        if source is None or not source.exists():
            records.append({"doc_id": doc_id, "status": "missing_source", "candidate": str(candidate), "source": str(source or "")})
            continue
        try:
            pdf = pdfplumber.open(source)
        except Exception as exc:
            records.append({"doc_id": doc_id, "status": "open_error", "source": str(source), "error": type(exc).__name__})
            continue
        with pdf:
            for page_no, page in enumerate(pdf.pages, start=1):
                try:
                    tables = page.find_tables(table_settings=TABLE_SETTINGS) or []
                except Exception as exc:
                    records.append({"doc_id": doc_id, "status": "find_error", "page": page_no, "source": str(source), "error": type(exc).__name__})
                    continue
                for table_no, table in enumerate(tables, start=1):
                    rows = table.extract() or []
                    accepted, reason = is_likely_real_table(rows)
                    bbox_raw = getattr(table, "bbox", (0, 0, 0, 0))
                    bbox = tuple(float(value) for value in bbox_raw[:4])
                    records.append({
                        "doc_id": doc_id,
                        "source": str(source),
                        "page": page_no,
                        "candidate_no": table_no,
                        "status": "accepted" if accepted else "rejected",
                        "reason": reason,
                        "bbox": [round(value, 2) for value in bbox],
                        "geometry": _geometry(page, bbox),
                        "metrics": _metrics(rows),
                        "preview": " ".join(_cell_str(cell) for row in rows[:2] for cell in row if _cell_str(cell))[:400],
                    })
    return records


def _markdown(records: list[dict[str, object]]) -> str:
    candidates = [record for record in records if record.get("status") in {"accepted", "rejected"}]
    accepted = [record for record in candidates if record["status"] == "accepted"]
    rejected = [record for record in candidates if record["status"] == "rejected"]
    lines = [
        "# PDF table-candidate audit",
        "",
        "Read-only audit using the same `TABLE_SETTINGS` as ingestion. A candidate is not considered a real table solely because `pdfplumber` found it; the validator result and geometry are recorded separately.",
        "",
        f"- Source-PDF candidates: **{len(candidates)}**",
        f"- Accepted by validator: **{len(accepted)}**",
        f"- Rejected/reclaimed as text: **{len(rejected)}**",
        f"- Missing/error records: **{len(records) - len(candidates)}**",
        "",
        "## Accepted candidates — must match a visible table in the PDF",
        "",
        "| Doc | Page | Candidate | Rows | Cols | Empty ratio | Line objects | Rectangle edges | Preview |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---|",
    ]
    for record in accepted:
        metrics = record["metrics"]
        geometry = record["geometry"]
        lines.append(
            f"| `{record['doc_id']}` | {record['page']} | {record['candidate_no']} | {metrics['rows']} | {metrics['max_columns']} | {metrics['empty_ratio']} | {geometry['line_objects']} | {geometry['rectangle_edges']} | {str(record['preview']).replace('|', '\\|')} |"
        )
    lines.extend([
        "",
        "## Rejected candidates — text reclaimed",
        "",
        "| Doc | Page | Candidate | Reason | Rows | Cols | Empty ratio | Line objects | Rectangle edges | Preview |",
        "|---|---:|---:|---|---:|---:|---:|---:|---:|---|",
    ])
    for record in rejected:
        metrics = record["metrics"]
        geometry = record["geometry"]
        lines.append(
            f"| `{record['doc_id']}` | {record['page']} | {record['candidate_no']} | `{record['reason']}` | {metrics['rows']} | {metrics['max_columns']} | {metrics['empty_ratio']} | {geometry['line_objects']} | {geometry['rectangle_edges']} | {str(record['preview']).replace('|', '\\|')} |"
        )
    lines.extend([
        "",
        "## Review rule",
        "",
        "1. Open the source PDF at each accepted page and confirm visible row/column structure.",
        "2. If the page is flowing prose or only has decorative rectangles, keep it rejected and do not emit Markdown table syntax.",
        "3. If a rejected candidate is visibly a table, add a fixture before weakening the validator.",
        "",
    ])
    return "\n".join(lines)


def _checklist(records: list[dict[str, object]]) -> str:
    """Build a compact human checklist from the source-PDF audit records."""
    candidates = [record for record in records if record.get("status") in {"accepted", "rejected"}]
    accepted = [record for record in candidates if record["status"] == "accepted"]
    rejected = [record for record in candidates if record["status"] == "rejected"]
    lines = [
        "# PDF table manual-check checklist",
        "",
        "Mở PDF gốc theo từng dòng. Chỉ đánh dấu bảng thật khi nhìn thấy cấu trúc hàng/cột; đoạn văn, ghi chú, biểu mẫu không có lưới dữ liệu thì để dạng text.",
        "",
        f"- Tổng ứng viên: **{len(candidates)}**",
        f"- Cần kiểm thủ công (được giữ): **{len(accepted)}**",
        f"- Đã loại và trả về text: **{len(rejected)}**",
        "",
        "## A. Bảng được giữ — kiểm tra trước khi index",
        "",
        "| Check | Doc | Trang PDF | Ứng viên | Shape | Empty ratio | Preview |",
        "|---|---|---:|---:|---|---:|---|",
    ]
    for record in accepted:
        metrics = record["metrics"]
        preview = str(record["preview"]).replace("|", "\\|")
        lines.append(
            f"| [ ] | `{record['doc_id']}` | {record['page']} | {record['candidate_no']} | "
            f"{metrics['rows']}x{metrics['max_columns']} | {metrics['empty_ratio']} | {preview} |"
        )
    lines.extend([
        "",
        "## B. Ứng viên đã loại — đối chiếu nhanh nếu cần",
        "",
        "| Doc | Trang PDF | Ứng viên | Lý do loại | Shape | Preview |",
        "|---|---:|---:|---|---|---|",
    ])
    for record in rejected:
        metrics = record["metrics"]
        preview = str(record["preview"]).replace("|", "\\|")
        lines.append(
            f"| `{record['doc_id']}` | {record['page']} | {record['candidate_no']} | `{record['reason']}` | "
            f"{metrics['rows']}x{metrics['max_columns']} | {preview} |"
        )
    lines.extend([
        "",
        "## Quy tắc chốt",
        "",
        "- Bảng thật: có lưới/ô hoặc bố cục hàng-cột nhìn thấy rõ trong PDF.",
        "- Text thường: không tạo Markdown table; giữ nguyên thứ tự đọc và marker trang.",
        "- Nếu ứng viên bị loại nhưng nhìn thấy bảng thật, ghi lại trang và tạo regression fixture trước khi nới bộ lọc.",
        "",
    ])
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--index", type=Path, default=Path("data/laws/preprocessed/_runs/ocr_v2/final_candidates_20260907.json"))
    parser.add_argument("--raw-root", type=Path, default=Path("data/laws/raw"))
    parser.add_argument("--output-md", type=Path, default=Path("docs/03-corpus-data/pdf-table-candidate-audit-2026-09-07.md"))
    parser.add_argument("--output-jsonl", type=Path, default=Path("data/laws/eval/research/pdf_table_candidate_audit_20260907.jsonl"))
    parser.add_argument("--checklist-md", type=Path, default=Path("docs/03-corpus-data/pdf-table-manual-checklist-2026-09-07.md"))
    args = parser.parse_args()
    records = audit(args.index, args.raw_root)
    args.output_md.parent.mkdir(parents=True, exist_ok=True)
    args.output_md.write_text(_markdown(records), encoding="utf-8")
    args.output_jsonl.parent.mkdir(parents=True, exist_ok=True)
    args.output_jsonl.write_text("".join(json.dumps(record, ensure_ascii=False) + "\n" for record in records), encoding="utf-8")
    args.checklist_md.parent.mkdir(parents=True, exist_ok=True)
    args.checklist_md.write_text(_checklist(records), encoding="utf-8")
    candidates = [record for record in records if record.get("status") in {"accepted", "rejected"}]
    counts = Counter(str(record.get("status")) for record in candidates)
    print(json.dumps({"candidates": len(candidates), "accepted": counts["accepted"], "rejected": counts["rejected"], "records": len(records), "output_md": str(args.output_md), "output_jsonl": str(args.output_jsonl), "checklist_md": str(args.checklist_md)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
