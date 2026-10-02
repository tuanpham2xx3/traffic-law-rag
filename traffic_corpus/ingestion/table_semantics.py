"""Create provenance-preserving semantic records from verified PDF tables.

The converter deliberately separates three concerns:

* ``raw_cells``: the cells returned by the extractor;
* ``normalized_cells``: whitespace/header/continuation normalization;
* ``fact_text``: a short, self-contained sentence for retrieval/embedding.

It never invents a value for an empty form field.  Ambiguous structure can be
represented with ``review_status=review_required`` instead of being guessed.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import asdict, dataclass, field
from typing import Any, Iterable

from traffic_corpus.ingestion.tables import flatten_hierarchical_header


def normalize_cell(value: Any) -> str:
    """Collapse layout whitespace without changing legal tokens."""

    if value is None:
        return ""
    return re.sub(r"\s+", " ", str(value)).strip()


def _row(values: Iterable[Any], width: int) -> list[str]:
    cells = [normalize_cell(value) for value in values]
    return (cells + [""] * width)[:width]


def _is_blank(row: list[str]) -> bool:
    return not any(row)


def _same_header(row: list[str], header: list[str]) -> bool:
    left = [cell.casefold() for cell in row]
    right = [cell.casefold() for cell in header]
    return left == right or (left and left[: len(right)] == right)


def stitch_table_pages(page_rows: list[list[list[Any]]]) -> tuple[list[list[str]], list[dict[str, Any]]]:
    """Stitch rows from consecutive pages and record structural operations.

    A continuation row with empty key/label cells is appended to the last
    populated row. Repeated headers and completely blank layout rows are
    removed. The function is intentionally conservative: rows that cannot be
    attached are retained and marked for review.
    """

    if not page_rows:
        return [], []
    width = max((len(row) for page in page_rows for row in page), default=0)
    if width == 0:
        return [], []
    first_page = [_row(row, width) for row in page_rows[0]]
    first_page = [row for row in first_page if not _is_blank(row)]
    if not first_page:
        return [], []
    header = first_page[0]
    output = [header]
    operations: list[dict[str, Any]] = []
    for page_no, page in enumerate(page_rows, start=1):
        start_at = 1 if page_no == 1 else 0
        for row_no, raw in enumerate(page[start_at:], start=start_at + 1):
            current = _row(raw, width)
            if _is_blank(current):
                operations.append({"page": page_no, "row": row_no, "action": "drop_blank_layout_row"})
                continue
            if page_no > 1 and _same_header(current, header):
                operations.append({"page": page_no, "row": row_no, "action": "drop_repeated_header"})
                continue
            # A page break or a tall merged cell can cut any content column.
            # Attach a row with no key and a single text cell to the previous
            # row in that same column (e.g. p64 continues column 2, p53
            # continues column 3). A row with x/--- markers in later columns
            # remains a continuation of the previous row as well.
            if len(output) > 1 and not current[0]:
                content_indexes = [i for i, value in enumerate(current[1:], start=1) if value]
                if current[1] == "" and current[2]:
                    target_indexes = [2]
                elif current[1] and all(
                    not value or value.strip() in {"x", "X", "---", "–––", "— — —"}
                    for value in current[2:]
                ):
                    # A nested detail row (for example the second Xi téc
                    # sub-item) has a label plus applicability markers but
                    # no new TT key.
                    output[-1][1] = f"{output[-1][1]} {current[1]}".strip()
                    for index in range(2, len(current)):
                        if current[index] and not output[-1][index]:
                            output[-1][index] = current[index]
                    operations.append({"page": page_no, "row": row_no, "action": "append_nested_detail_row", "target": len(output) - 1})
                    continue
                elif len(content_indexes) == 1 and content_indexes[0] in (1, 2):
                    target_indexes = content_indexes
                else:
                    target_indexes = []
                if target_indexes:
                    for index in target_indexes:
                        output[-1][index] = f"{output[-1][index]} {current[index]}".strip()
                    for index in range(1, len(current)):
                        if index not in target_indexes and current[index] and output[-1][index] != current[index]:
                            output[-1][index] = f"{output[-1][index]} {current[index]}".strip()
                    operations.append({"page": page_no, "row": row_no, "action": "append_to_previous_row", "target": len(output) - 1, "columns": target_indexes})
                    continue
            output.append(current)
            operations.append({"page": page_no, "row": row_no, "action": "append_row"})
    return output, operations


@dataclass
class TableFact:
    fact_id: str
    table_id: str
    doc_id: str
    pages: list[int]
    section: str | None
    row_key: str | None
    subject: str
    fact_text: str
    source_cells: dict[str, str]
    raw_cells: dict[str, str] = field(default_factory=dict)
    review_status: str = "verified"
    confidence: float = 1.0
    evidence: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


def _fact_id(table_id: str, row_key: str | None, ordinal: int) -> str:
    suffix = row_key or f"r{ordinal}"
    return f"{table_id}::{suffix}"


def _source_hash(rows: list[list[str]]) -> str:
    payload = json.dumps(rows, ensure_ascii=False, separators=(",", ":"))
    return "sha256:" + hashlib.sha256(payload.encode("utf-8")).hexdigest()


def build_semantic_facts(
    *,
    table_id: str,
    doc_id: str,
    pages: list[int],
    caption: str,
    rows: list[list[str]],
    semantic_headers: list[str] | None = None,
    context: str = "",
    visual_corrections: dict[str, str] | None = None,
    row_pages: dict[str, list[int]] | None = None,
) -> tuple[dict[str, Any], list[TableFact]]:
    """Build a manifest and row-level facts from a stitched table grid."""

    if not rows:
        raise ValueError("table has no rows")
    width = max(len(row) for row in rows)
    grid = [_row(row, width) for row in rows]
    raw_header = grid[0]
    headers = semantic_headers or raw_header
    if len(headers) != width:
        raise ValueError(f"semantic_headers width {len(headers)} != table width {width}")
    corrections = visual_corrections or {}
    page_map = row_pages or {}
    normalized: list[list[str]] = []
    for row in grid:
        fixed_row: list[str] = []
        for cell in row:
            fixed = cell
            for old, new in corrections.items():
                fixed = fixed.replace(old, new)
            fixed_row.append(fixed)
        normalized.append(fixed_row)
    facts: list[TableFact] = []
    section: str | None = None
    ordinal = 0
    for row_index, row in enumerate(normalized[1:], start=1):
        if _is_blank(row):
            continue
        key = row[0]
        non_empty = [cell for cell in row if cell]
        section_candidate = next((cell for cell in non_empty if re.match(r"^(?:I|II|III|IV)\.\s", cell)), None)
        if section_candidate and len(non_empty) == 1:
            section = section_candidate
            continue
        if not key.isdigit():
            # Preserve unclassified content in the manifest, but do not turn
            # it into a potentially misleading legal fact.
            continue
        ordinal += 1
        subject = row[1] or "(không ghi tên hạng mục)"
        detail = row[2]
        conclusion = row[3]
        cells = {
            headers[0]: key,
            headers[1]: subject,
            headers[2]: detail,
            headers[3]: conclusion,
        }
        raw = grid[row_index]
        raw_cells = {
            headers[0]: raw[0],
            headers[1]: raw[1],
            headers[2]: raw[2],
            headers[3]: raw[3],
        }
        if detail:
            fact = f"{context} Mục kiểm tra số {key} là {subject}; nội dung kiểm tra gồm: {detail.rstrip('.')} .".replace(" .", ".")
        else:
            fact = f"{context} Mục kiểm tra số {key} là {subject}; đây là vùng biểu mẫu để ghi thông số kỹ thuật đặc trưng."
        fact_pages = page_map.get(key, pages)
        facts.append(
            TableFact(
                fact_id=_fact_id(table_id, key, ordinal),
                table_id=table_id,
                doc_id=doc_id,
                pages=fact_pages,
                section=section,
                row_key=key,
                subject=subject,
                fact_text=fact,
                source_cells=cells,
                raw_cells=raw_cells,
                evidence=[f"PDF trang {pages[0]}–{pages[-1]}", f"source_hash={_source_hash(grid)}"],
            )
        )
    manifest = {
        "table_id": table_id,
        "doc_id": doc_id,
        "pages": pages,
        "caption": caption,
        "table_type": "inspection_checklist_form",
        "raw_header": raw_header,
        "semantic_header": headers,
        "normalized_rows": normalized,
        "source_hash": _source_hash(grid),
        "fact_count": len(facts),
        "review_status": "verified_visual",
        "visual_corrections": corrections,
        "row_page_map": page_map,
    }
    return manifest, facts


def render_semantic_markdown(manifest: dict[str, Any], facts: list[TableFact]) -> str:
    """Render a reviewer-friendly pilot artifact, not the production index."""

    headers = manifest["semantic_header"]
    lines = [
        f"# Pilot semantic conversion — {manifest['table_id']}",
        "",
        f"- Văn bản: `{manifest['doc_id']}`",
        f"- Trang PDF: {', '.join(map(str, manifest['pages']))}",
        f"- Caption: {manifest['caption']}",
        f"- Loại: `{manifest['table_type']}`",
        f"- Review: `{manifest['review_status']}`",
        f"- Source hash: `{manifest['source_hash']}`",
        "",
        "## Header ngữ nghĩa",
        "",
        " | ".join(headers),
        "",
        "## Facts dùng cho embedding",
        "",
    ]
    for fact in facts:
        section = f" [{fact.section}]" if fact.section else ""
        lines.append(f"- `{fact.fact_id}`{section}: {fact.fact_text}")
        lines.append(f"  - Nguồn: PDF trang {fact.pages[0]}–{fact.pages[-1]}, hàng `{fact.row_key}`")
    lines += [
        "",
        "## Ghi chú bảo toàn",
        "",
        "- Bản này chỉ là semantic sidecar; chưa thay thế Markdown nguồn.",
        "- Ô kết luận trống được giữ trống; không suy ra Đạt/Không đạt.",
        "- Mọi fact đều có `source_cells`, `row_key` và trang PDF để truy ngược.",
    ]
    return "\n".join(lines) + "\n"


_PLACEHOLDER_RE = re.compile(r"^(?:[-—–]?\s*[.…·_]+\s*|□+|…+|\.{2,})$")


def _is_placeholder(value: str) -> bool:
    return bool(value) and bool(_PLACEHOLDER_RE.match(value.strip()))


def _semantic_value(value: str) -> str:
    """Give common table markers a meaning while retaining raw source cells."""

    stripped = value.strip()
    if re.fullmatch(r"x(?:\s*\(\d+\))?", stripped, re.I):
        suffix = re.search(r"(\(\d+\))", stripped)
        return "có áp dụng" + (f" {suffix.group(1)}" if suffix else "")
    if stripped in {"---", "–––", "— — —"}:
        return "không áp dụng"
    return stripped


def _field_label(value: str) -> str:
    """Remove visual fill-in leaders from a form field label."""

    label = re.sub(r"\s*[.…·_]{3,}.*$", "", value).strip()
    label = re.sub(r"\s*[□]+$", "", label).strip()
    return label.rstrip(":").strip()


def _unique_headers(headers: list[str]) -> list[str]:
    seen: dict[str, int] = {}
    output: list[str] = []
    for index, value in enumerate(headers, start=1):
        base = value or f"Cột {index}"
        seen[base] = seen.get(base, 0) + 1
        output.append(base if seen[base] == 1 else f"{base} ({seen[base]})")
    return output


def infer_table_headers(width: int) -> list[str]:
    """Conservative labels for a table that has no explicit header row."""

    templates = {
        2: ["Trường/hạng mục", "Giá trị"],
        3: ["Mục/hạng mục", "Nội dung", "Giá trị/đơn vị"],
        4: ["Mục", "Hạng mục", "Nội dung", "Kết luận"],
        5: ["Mục", "Thông số kỹ thuật", "Đơn vị", "Trước cải tạo", "Sau cải tạo"],
    }
    return templates.get(width, [f"Cột {index}" for index in range(1, width + 1)])


def _looks_numbered(value: str) -> bool:
    return bool(re.match(r"^(?:\d+(?:\.\d+)*|[a-z]\))$", value.strip(), re.I))


def _looks_form_cell(value: str) -> bool:
    return value.endswith(":") or "□" in value or "…" in value


def build_generic_semantic_facts(
    *,
    table_id: str,
    doc_id: str,
    pages: list[int],
    caption: str,
    rows: list[list[str]],
    context: str = "",
    row_pages: dict[str, list[int]] | None = None,
    semantic_headers: list[str] | None = None,
) -> tuple[dict[str, Any], list[TableFact]]:
    """Convert a verified table-like region without assuming four columns.

    This is intentionally a safe first pass for the remaining inventory. It
    produces useful schema facts for blank forms and row facts for populated
    matrices, while leaving the original grid in the manifest for later
    Gemini/manual review.
    """

    if not rows:
        raise ValueError("table has no rows")
    width = max(len(row) for row in rows)
    grid = [_row(row, width) for row in rows]
    preamble: list[str] = []
    mode = "header"
    first_nonempty = sum(bool(value) for value in grid[0])
    second_nonempty = sum(bool(value) for value in grid[1]) if len(grid) > 1 else 0
    first = grid[0]
    if first_nonempty <= 1 and second_nonempty >= 1:
        second = grid[1]
        if any("TT" == value or "STT" == value or "Mục" == value or "Thông số" in value for value in second):
            preamble = [value for value in first if value]
            grid = grid[1:]
        elif any(_looks_form_cell(value) for value in second if value) or any(
            _looks_form_cell(value)
            for row in grid[1 : min(len(grid), 5)]
            for value in row
            if value
        ):
            mode = "form"
            preamble = [value for value in first if value]
            grid = grid[1:]
        else:
            # Caption/section rows such as "Thông tin các trục" or
            # "Số lượng xe" precede a real header but contain only one cell.
            preamble = [value for value in first if value]
            grid = grid[1:]
    if mode != "form" and grid:
        if _looks_numbered(grid[0][0]) or any(_looks_form_cell(value) for value in grid[0] if value):
            mode = "form" if any(_looks_form_cell(value) for value in grid[0] if value) and not _looks_numbered(grid[0][0]) else "no_header"
    if mode in {"header", "no_header"} and grid:
        flattened, consumed = flatten_hierarchical_header(grid)
        if consumed == 2:
            grid = flattened
    if mode == "no_header":
        headers = semantic_headers or infer_table_headers(width)
        data_rows = grid
        header_inferred = True
    elif mode == "form":
        headers = semantic_headers or infer_table_headers(width)
        data_rows = grid
        header_inferred = True
    else:
        headers = _unique_headers(grid[0])
        data_rows = grid[1:]
        header_inferred = False
    if len(headers) != width:
        headers = _unique_headers((headers + [""] * width)[:width])
    # A blank grid with numbered rows is an empty form, not N separate facts.
    # Parameter tables (where the first header is "Thông số") retain one fact
    # per named parameter even when the value columns are blank.
    if mode != "form" and data_rows:
        has_named_parameter = (
            "thông số" in headers[0].casefold()
            and any(row[0] and not _is_placeholder(row[0]) for row in data_rows)
        )
        only_keys_or_placeholders = all(
            not any(value and not _is_placeholder(value) for value in row[1:])
            for row in data_rows
        )
        if only_keys_or_placeholders and not has_named_parameter:
            data_rows = []
    page_map = row_pages or {}
    facts: list[TableFact] = []
    section: str | None = None
    ordinal = 0
    row_key_occurrences: dict[str, int] = {}
    for data_index, row in enumerate(data_rows, start=1):
        if _is_blank(row):
            continue
        key = row[0]
        non_empty = [value for value in row if value]
        if len(non_empty) == 1 and re.match(r"^(?:I|II|III|IV|V|VI)\.?\s", non_empty[0], re.I):
            section = non_empty[0]
            continue
        if len(non_empty) == 1 and re.match(r"^\d+\.\s+", key):
            section = non_empty[0]
            continue
        if len(non_empty) == 2 and re.fullmatch(r"[a-z]\)", key, re.I) and not any(row[2:]):
            section = non_empty[1]
            continue
        values = {headers[index]: row[index] for index in range(width)}
        visible_values = [value for value in row if value and not _is_placeholder(value)]
        if mode == "form":
            fields = [_field_label(value) for value in visible_values if value not in preamble]
            fields = [field for field in fields if field]
            if not fields:
                continue
            # A single unpunctuated cell is normally a section label inside a
            # form; do not embed it as a fake field/value pair.
            if len(fields) == 1 and not _looks_form_cell(visible_values[0]):
                section = fields[0]
                continue
            ordinal += 1
            fact_text = f"{context} Biểu mẫu có các trường: {'; '.join(fields)}; giá trị cần điền hiện đang để trống."
            subject = fields[0]
            row_key = key or None
        else:
            if not visible_values:
                # Keep a blank data row as schema information, but never as a
                # factual value.
                if not key:
                    continue
            ordinal += 1
            row_key = key or None
            subject = (
                row[1]
                if len(row) > 1 and row[1] and (_looks_numbered(key) or not row[0])
                else (row[0] or "bản ghi")
            )
            if _is_placeholder(key) and len(row) > 1 and row[1]:
                subject = row[1]
                fact_text = f"{context} Biểu mẫu có trường: {subject}; giá trị chi tiết cần điền hiện đang để trống."
                row_key = None
                fact_pages = page_map.get("placeholder", pages)
                fact_key = None
                facts.append(
                    TableFact(
                        fact_id=_fact_id(table_id, None, ordinal),
                        table_id=table_id,
                        doc_id=doc_id,
                        pages=fact_pages,
                        section=section,
                        row_key=None,
                        subject=subject,
                        fact_text=fact_text,
                        source_cells=values,
                        raw_cells=values,
                        review_status="needs_semantic_review",
                        confidence=0.85 if header_inferred else 0.92,
                        evidence=[f"PDF trang {fact_pages[0]}–{fact_pages[-1]}"],
                    )
                )
                continue
            pairs = [
                f"{headers[index]}={_semantic_value(row[index])}"
                for index in range(width)
                if index > 0
                and row[index]
                and not _is_placeholder(row[index])
                and row[index] != subject
            ]
            if pairs:
                fact_text = f"{context} Hàng {key or ordinal} xác định {subject}; " + "; ".join(pairs) + "."
            else:
                fact_text = f"{context} Hàng {key or ordinal} của biểu mẫu có trường {subject}; các giá trị chi tiết chưa được điền."
        fact_pages = page_map.get(str(row_key), pages) if row_key else pages
        fact_key = str(row_key) if row_key else None
        if fact_key:
            row_key_occurrences[fact_key] = row_key_occurrences.get(fact_key, 0) + 1
            if row_key_occurrences[fact_key] > 1:
                fact_key = f"{fact_key}::n{row_key_occurrences[str(row_key)]}"
        facts.append(
            TableFact(
                fact_id=_fact_id(table_id, fact_key, ordinal),
                table_id=table_id,
                doc_id=doc_id,
                pages=fact_pages,
                section=section,
                row_key=str(row_key) if row_key else None,
                subject=subject,
                fact_text=fact_text,
                source_cells=values,
                raw_cells=values,
                review_status="needs_semantic_review",
                confidence=0.85 if header_inferred else 0.92,
                evidence=[f"PDF trang {fact_pages[0]}–{fact_pages[-1]}"],
            )
        )
    if not facts and headers:
        fields = [header for header in headers if header and not header.startswith("Cột ")]
        if fields:
            facts.append(
                TableFact(
                    fact_id=_fact_id(table_id, None, 1),
                    table_id=table_id,
                    doc_id=doc_id,
                    pages=pages,
                    section=None,
                    row_key=None,
                    subject=caption,
                    fact_text=f"{context} Biểu mẫu có các trường/cột: {'; '.join(fields)}; chưa có giá trị được điền.",
                    source_cells={header: "" for header in headers},
                    raw_cells={header: "" for header in headers},
                    review_status="needs_semantic_review",
                    confidence=0.8,
                    evidence=[f"PDF trang {pages[0]}–{pages[-1]}"],
                )
            )
    manifest = {
        "table_id": table_id,
        "doc_id": doc_id,
        "pages": pages,
        "caption": caption,
        "table_type": "form_schema" if mode == "form" else "generic_table",
        "mode": mode,
        "header_inferred": header_inferred,
        "semantic_header": headers,
        "preamble": preamble,
        "normalized_rows": rows,
        "source_hash": _source_hash([_row(row, width) for row in rows]),
        "fact_count": len(facts),
        "review_status": "needs_semantic_review",
        "row_page_map": page_map,
    }
    return manifest, facts
