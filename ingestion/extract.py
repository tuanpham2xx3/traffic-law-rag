"""pdfplumber: text outside table bboxes + Markdown tables."""

from __future__ import annotations

import re
from typing import Any

from ingestion.bbox import get_table_bboxes, word_center_inside_any_table


def escape_md_cell(value: Any) -> str:
    if value is None:
        return ""
    s = str(value).replace("\n", " ").replace("\r", "")
    return s.replace("|", "\\|")


def _forward_fill_rows(rows: list[list[Any]]) -> list[list[str]]:
    """Fill None vertically per column (simple merged-cell flatten)."""
    if not rows:
        return []
    ncols = max(len(r) for r in rows)
    filled: list[list[str]] = []
    last_non_null: list[str | None] = [None] * ncols
    for r in rows:
        row = list(r) + [None] * (ncols - len(r))
        out_row: list[str] = []
        for c in range(ncols):
            cell = row[c] if c < len(row) else None
            if cell is None or (isinstance(cell, str) and not cell.strip()):
                cell = last_non_null[c]
            text = "" if cell is None else str(cell).strip()
            if text:
                last_non_null[c] = text
            out_row.append(text)
        filled.append(out_row)
    return filled


def table_to_markdown(rows: list[list[Any]]) -> str:
    if not rows:
        return ""
    rows = _forward_fill_rows(rows)
    header = rows[0]
    lines = [
        "| " + " | ".join(escape_md_cell(c) for c in header) + " |",
        "| " + " | ".join("---" for _ in header) + " |",
    ]
    for r in rows[1:]:
        lines.append("| " + " | ".join(escape_md_cell(c) for c in r) + " |")
    return "\n".join(lines)


def _words_outside_tables(page: Any) -> list[dict[str, Any]]:
    bboxes = get_table_bboxes(page)
    words = page.extract_words() or []
    out: list[dict[str, Any]] = []
    for w in words:
        x0, top, x1, bottom = float(w["x0"]), float(w["top"]), float(w["x1"]), float(w["bottom"])
        if not word_center_inside_any_table(x0, top, x1, bottom, bboxes):
            out.append(w)
    out.sort(key=lambda w: (round(float(w["top"]) / 2) * 2, float(w["x0"])))
    return out


def _words_to_lines(words: list[dict[str, Any]], y_tol: float = 3.5) -> list[tuple[float, str]]:
    if not words:
        return []
    lines: list[tuple[float, str]] = []
    current: list[dict[str, Any]] = []
    line_y: float | None = None

    def flush() -> None:
        nonlocal current, line_y
        if not current:
            line_y = None
            return
        current.sort(key=lambda w: float(w["x0"]))
        parts = [w.get("text", "") for w in current]
        text = " ".join(p for p in parts if p).strip()
        y_avg = sum(float(w["top"]) for w in current) / len(current)
        lines.append((y_avg, text))
        current = []
        line_y = None

    for w in words:
        top = float(w["top"])
        if line_y is None:
            line_y = top
            current = [w]
            continue
        if abs(top - line_y) <= y_tol:
            current.append(w)
            line_y = (line_y * (len(current) - 1) + top) / len(current)
        else:
            flush()
            line_y = top
            current = [w]
    flush()
    return lines


def _table_y_and_md(page: Any) -> list[tuple[float, str]]:
    out: list[tuple[float, str]] = []
    for t in page.find_tables() or []:
        bbox = getattr(t, "bbox", None)
        if bbox is None and isinstance(t, dict):
            bbox = t.get("bbox")
        y = float(bbox[1]) if bbox and len(bbox) >= 2 else 0.0
        try:
            data = t.extract() if hasattr(t, "extract") else None
        except Exception:
            data = None
        if not data:
            continue
        md = table_to_markdown(data)
        if md.strip():
            out.append((y, md))
    out.sort(key=lambda x: x[0])
    return out


def extract_page_markdown(page: Any) -> str:
    """One page ? interleaved plain lines and Markdown tables (by vertical order)."""
    text_lines = _words_to_lines(_words_outside_tables(page))
    tables = _table_y_and_md(page)
    events: list[tuple[float, str, str]] = []
    for y, line in text_lines:
        if line:
            events.append((y, "text", line))
    for y, md in tables:
        events.append((y, "table", md))
    events.sort(key=lambda e: (e[0], 0 if e[1] == "text" else 1))

    parts: list[str] = []
    for _, kind, payload in events:
        if kind == "text":
            parts.append(payload)
        else:
            parts.append("\n" + payload + "\n")
    return "\n".join(parts).strip()


def pdf_to_raw_markdown(pdf_path: str) -> tuple[str, int, list[str]]:
    """Full document: pages separated by form feed marker (stripped later)."""
    import pdfplumber

    warnings: list[str] = []
    chunks: list[str] = []
    n_pages = 0
    with pdfplumber.open(pdf_path) as pdf:
        n_pages = len(pdf.pages)
        for i, page in enumerate(pdf.pages):
            try:
                body = extract_page_markdown(page)
            except Exception as e:
                warnings.append(f"page_{i+1}_extract_error:{e}")
                body = ""
            chunks.append(body)
    merged = "\n\n".join(c for c in chunks if c)
    return merged, n_pages, warnings
