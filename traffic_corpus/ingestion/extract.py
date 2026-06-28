"""pdfplumber: text outside table bboxes + Markdown tables."""

from __future__ import annotations

import re
from typing import Any

from traffic_corpus.ingestion.bbox import get_table_bboxes, word_center_inside_any_table
from traffic_corpus.ingestion.tables import (
    RE_TABLE_CAPTION,
    flatten_hierarchical_header,
    is_likely_real_table,
    table_to_facts,
)

# Stricter table detection: require ruling lines, ignore tiny spurious edges.
# Empirically reduces false-positive tables (e.g. plain paragraphs detected as
# wide tables) while keeping all real ruled tables in the legal-PDF corpus.
TABLE_SETTINGS = {
    "vertical_strategy": "lines",
    "horizontal_strategy": "lines",
    "snap_tolerance": 5,
    "join_tolerance": 5,
    "edge_min_length": 8,
    "min_words_vertical": 3,
    "intersection_tolerance": 5,
}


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


def table_to_markdown(rows: list[list[Any]], caption: str | None = None) -> str:
    """Render rows to a GitHub-flavoured Markdown table.

    Optional ``caption`` is rendered as a bold prefix line and reused inside the
    ``table_to_facts`` block appended after the table.

    Flattens a 2-tier merged header into one row (see
    ``ingestion.tables.flatten_hierarchical_header``) so the resulting Markdown
    has stable per-column semantics for RAG embedding.
    """
    if not rows:
        return ""
    filled = _forward_fill_rows(rows)
    flat, _ = flatten_hierarchical_header(filled)
    if not flat:
        return ""
    header = flat[0]
    data = flat[1:]
    # Defensive: if flatten collapsed the entire input into a single header row
    # (e.g. raw was a 2-row 2-tier-header pattern with no data), don't emit a
    # half-rendered table - the validator should have caught this upstream.
    if not data:
        return ""
    md_lines: list[str] = []
    if caption:
        md_lines.append(f"**{caption.strip()}**")
    md_lines.append("| " + " | ".join(escape_md_cell(c) for c in header) + " |")
    md_lines.append("| " + " | ".join("---" for _ in header) + " |")
    for r in data:
        md_lines.append("| " + " | ".join(escape_md_cell(c) for c in r) + " |")
    facts = table_to_facts(caption, [str(c) for c in header], [[str(c) for c in r] for r in data])
    body = "\n".join(md_lines)
    if facts:
        body += "\n\n" + facts
    return body


def _words_outside_tables(
    page: Any,
    accepted_bboxes: list[tuple[float, float, float, float]] | None = None,
) -> list[dict[str, Any]]:
    """Return words on the page whose centre is NOT inside an accepted table.

    When ``accepted_bboxes`` is ``None``, we fall back to all tables detected by
    pdfplumber (legacy behaviour). Passing the accepted-only list lets us
    recover words that were inside a *rejected* (false-positive) table - those
    words really belong to flowing paragraph text.
    """
    bboxes = accepted_bboxes if accepted_bboxes is not None else get_table_bboxes(page)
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


def _accepted_tables(
    page: Any, out_warnings: list[str] | None = None
) -> list[tuple[float, list[list[Any]], tuple[float, float, float, float]]]:
    """Return ``[(y, raw_rows, bbox), ...]`` for likely-real tables on ``page``.

    Tables rejected by ``is_likely_real_table`` are dropped here so the caller
    can ignore their bboxes when filtering out text. Caption attachment
    happens later in ``extract_page_markdown``.
    """
    out: list[tuple[float, list[list[Any]], tuple[float, float, float, float]]] = []
    try:
        tables = page.find_tables(table_settings=TABLE_SETTINGS) or []
    except Exception as e:
        if out_warnings is not None:
            out_warnings.append(f"find_tables_error:{type(e).__name__}")
        tables = []
    for t in tables:
        bbox_raw = getattr(t, "bbox", None)
        if bbox_raw is None and isinstance(t, dict):
            bbox_raw = t.get("bbox")
        if bbox_raw is None or len(bbox_raw) < 4:
            bbox = (0.0, 0.0, 0.0, 0.0)
        else:
            bbox = (
                float(bbox_raw[0]),
                float(bbox_raw[1]),
                float(bbox_raw[2]),
                float(bbox_raw[3]),
            )
        y = bbox[1]
        try:
            data = t.extract() if hasattr(t, "extract") else None
        except Exception:
            data = None
        if not data:
            continue
        ok, reason = is_likely_real_table(data)
        if not ok:
            if out_warnings is not None:
                out_warnings.append(f"rejected_table:{reason}")
            continue
        out.append((y, data, bbox))
    out.sort(key=lambda x: x[0])
    return out


def extract_page_markdown(page: Any, out_warnings: list[str] | None = None) -> str:
    """One page -> interleaved plain lines and Markdown tables (by vertical order).

    If a text line immediately preceding a table matches a caption pattern
    (``Bang N``, ``Phu luc N``, ``Hinh N``, ``Bieu N``), it is consumed and used
    as the table's caption so the chunker cannot separate caption from table.

    Words inside *rejected* tables are reclaimed as paragraph text since the
    rejection means pdfplumber mistook a paragraph for a table.
    """
    accepted = _accepted_tables(page, out_warnings=out_warnings)
    accepted_bboxes = [bbox for _, _, bbox in accepted]
    text_lines = _words_to_lines(_words_outside_tables(page, accepted_bboxes))

    events: list[tuple[float, str, Any]] = []
    for y, line in text_lines:
        if line:
            events.append((y, "text", line))
    for y, rows, _ in accepted:
        events.append((y, "table", rows))
    events.sort(key=lambda e: (e[0], 0 if e[1] == "text" else 1))

    parts: list[str] = []
    skip_idx: set[int] = set()
    for i, (_, kind, payload) in enumerate(events):
        if i in skip_idx:
            continue
        if kind == "text":
            parts.append(str(payload))
            continue
        caption: str | None = None
        if i > 0 and (i - 1) not in skip_idx:
            prev_y, prev_kind, prev_payload = events[i - 1]
            if prev_kind == "text" and RE_TABLE_CAPTION.match(str(prev_payload)):
                caption = str(prev_payload).strip()
                if parts and parts[-1] == caption:
                    parts.pop()
                skip_idx.add(i - 1)
        md = table_to_markdown(payload, caption=caption)
        if md.strip():
            parts.append("\n" + md + "\n")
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
            page_warnings: list[str] = []
            try:
                body = extract_page_markdown(page, out_warnings=page_warnings)
            except Exception as e:
                warnings.append(f"page_{i+1}_extract_error:{e}")
                body = ""
            for w in page_warnings:
                warnings.append(f"page_{i+1}:{w}")
            chunks.append(body)
    merged = "\n\n".join(c for c in chunks if c)
    if not merged.strip():
        # Some legal PDFs are scanned images with no text layer. pdfplumber
        # yields no words/text in that case, so we fall back to OCR.
        try:
            from traffic_corpus.ingestion.ocr import ocr_pdf_to_text

            ocr_res = ocr_pdf_to_text(pdf_path)
            if ocr_res.text.strip():
                warnings.append("ocr_fallback_used")
                warnings.extend(ocr_res.warnings)
                return ocr_res.text, n_pages, warnings
            warnings.append("ocr_fallback_failed")
            warnings.extend(ocr_res.warnings)
        except Exception as e:
            warnings.append(f"ocr_fallback_error:{type(e).__name__}")
    return merged, n_pages, warnings
