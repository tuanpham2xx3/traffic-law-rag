"""Table post-processing: validation, hierarchical header flatten, table-to-text facts.

All helpers are pure functions that take pre-extracted rows (``list[list[Any]]``)
so they can be unit-tested without a real PDF. ``ingestion.extract`` is the only
caller that wires these into the pdfplumber pipeline.

Non-ASCII strings use Unicode escapes so the file stays valid UTF-8 regardless
of editor encoding (matches the convention in ``ingestion.clean``).
"""

from __future__ import annotations

import re
from typing import Any

# Vietnamese "Di\u1ec5n gi\u1ea3i" - prefix for the table-to-text fact line.
_FACT_PREFIX = "Di\u1ec5n gi\u1ea3i"
# Em dash used to join two header tiers: "Top <em-dash> Sub".
_HEADER_JOIN = " \u2014 "
# Truncation marker for long row labels in the fact line.
_TRUNC = "\u2026"

# Recognise caption lines like "B\u1ea3ng 2", "Ph\u1ee5 l\u1ee5c I",
# "H\xecnh 3", "Bi\u1ec3u 4". Used by the extract pipeline.
RE_TABLE_CAPTION = re.compile(
    r"^\s*(?:B\u1ea3ng|Ph\u1ee5\s*l\u1ee5c|H\xecnh|Bi\u1ec3u)\s+[IVXLCDM0-9]+",
    re.IGNORECASE,
)


def _cell_str(value: Any) -> str:
    if value is None:
        return ""
    # Collapse internal newlines / multiple whitespace so cell text never
    # injects line breaks into Markdown rows or the facts blockquote.
    s = re.sub(r"\s+", " ", str(value))
    return s.strip()


def is_likely_real_table(rows: list[list[Any]]) -> tuple[bool, str]:
    """Heuristic guard against pdfplumber false-positive tables.

    Returns ``(True, "")`` if the rows look like a real tabular layout, else
    ``(False, reason)`` where ``reason`` is a short token suitable for
    appending to per-page warnings.

    Designed to reject the gibberish pattern observed in TT-38-2024-BGTVT
    where Ch\u01b0\u01a1ng III (a paragraph) was mis-detected as a 26-column
    table full of mid-word fragments.
    """
    if not rows:
        return False, "empty_rows"

    # A real table needs at least 1 header row + 1 data row. pdfplumber
    # sometimes "detects" a single-line paragraph as a 1-row table; those
    # have no data rows after rendering and are pure noise.
    if len(rows) < 2:
        return False, "too_few_rows"

    ncols = max((len(r) for r in rows), default=0)
    if ncols < 2:
        return False, "too_few_columns"

    total_cells = 0
    empty_cells = 0
    tiny_cells = 0
    fragment_cells = 0
    sparse_space_cells = 0
    boundary_fragment_cells = 0
    sentence_cells = 0

    def _starts_lower_letter(value: str) -> bool:
        """Return true only for an actual lowercase alphabetic initial.

        A broad Unicode range such as ``[\u00e0-\u1ef9]`` also contains
        uppercase Vietnamese letters (notably ``Đ``), which made legitimate
        table headers look like paragraph fragments.
        """
        first = value[:1]
        return bool(first) and first.isalpha() and first.islower()

    def _is_short_lower_tok(tok: str) -> bool:
        return bool(tok) and len(tok) <= 2 and _starts_lower_letter(tok)

    for r in rows:
        for c in r:
            s = _cell_str(c)
            total_cells += 1
            if not s:
                empty_cells += 1
                continue
            if len(s) <= 2:
                tiny_cells += 1
            if len(s) >= 40 and len(s.split()) >= 6:
                sentence_cells += 1
            # Lowercase-letter start of a cell is almost always a mid-sentence
            # continuation - pdfplumber split a paragraph at column gutters.
            # Real Vietnamese legal table cells start with uppercase, digit or
            # punctuation (proper nouns, sentence start, numeric value).
            if _starts_lower_letter(s):
                fragment_cells += 1
            # Boundary fragments: the first OR last whitespace-token is 1-2
            # lowercase letters. Catches paragraph-as-table where columns cut
            # text mid-syllable (e.g. "g 01 nam 202", "sua doi, bo sung ho",
            # "cac van ban ... dan c"). Requires >= 2 tokens so single-token
            # short cells (like "thay", "the") fall under fragment_cells.
            toks = s.split()
            if len(toks) >= 2:
                if _is_short_lower_tok(toks[0]) or _is_short_lower_tok(toks[-1]):
                    boundary_fragment_cells += 1
            # Sparse-space pattern: "01 t" or "na m 2" - single letters / digits
            # separated by spaces, typical of broken word fragments.
            if re.match(r"^\S\s\S(\s|$)", s) and len(s) <= 6:
                sparse_space_cells += 1

    if total_cells == 0:
        return False, "no_cells"

    non_empty = max(1, total_cells - empty_cells)
    empty_ratio = empty_cells / total_cells
    tiny_ratio = tiny_cells / total_cells
    fragment_ratio = fragment_cells / non_empty
    sparse_ratio = sparse_space_cells / total_cells
    boundary_ratio = boundary_fragment_cells / non_empty

    # A paragraph can be surrounded by decorative rectangles in an official
    # PDF. pdfplumber then returns a 3-4 column pseudo-table where each row has
    # only one long sentence cell and the remaining cells are empty/tiny. This
    # is not a real table even when the fragment/lowercase heuristics do not
    # fire (e.g. TT-13-2025-BCA page 19, point b khoản 1 Điều 18).
    row_occupancy = [sum(bool(_cell_str(cell)) for cell in row) for row in rows]
    mean_occupancy = sum(row_occupancy) / max(1, len(row_occupancy))
    # The same false positive also appears as a 2-column split paragraph: one
    # populated cell per row, with the next row continuing the sentence. Keep
    # this conservative (high empty ratio + long prose + very short block) so
    # ordinary key/value tables with populated cells are not discarded.
    if (
        ncols == 2
        and empty_ratio >= 0.45
        and mean_occupancy <= 1.0
        and sentence_cells >= 1
        and (sentence_cells >= 2 or len(rows) <= 3)
    ):
        return False, "sparse_sentence_rows"
    if ncols >= 3 and empty_ratio >= 0.35 and sentence_cells >= 2 and mean_occupancy <= 2.5:
        return False, "sparse_sentence_rows"

    # Wide table with too many empty cells: classic paragraph-as-table.
    if ncols > 6 and empty_ratio > 0.4:
        return False, "wide_sparse_table"

    # Too many tiny cells.
    if tiny_ratio > 0.5 and ncols >= 3:
        return False, "too_many_tiny_cells"

    # Many cells start with a lowercase Vietnamese letter - mid-sentence
    # continuations of a paragraph split into columns by pdfplumber. Real
    # legal tables start cells with uppercase or digits, so genuine tables
    # have ratio ~0; the 0.4 threshold leaves comfortable margin.
    if fragment_ratio > 0.4 and len(rows) >= 3:
        return False, "fragmented_cells"

    # Sparse-space gibberish.
    if sparse_ratio > 0.25 and len(rows) >= 3:
        return False, "sparse_space_cells"

    # Many cells start or end with a 1-2 char lowercase fragment - the
    # signature of paragraph text accidentally split at column gutters.
    # Do not reject a genuine sparse table whose header row is fully populated
    # (common blank-entry forms). In those tables short words such as "Đơn vị"
    # or "Giá trị" can naturally end a cell; a paragraph split has either
    # lowercase-starting fragments or a visibly sparse/non-header first row.
    first_row = rows[0] if rows else []
    first_row_values = [_cell_str(cell) for cell in first_row]
    full_header = (
        ncols >= 3
        and len(first_row_values) == ncols
        and all(first_row_values)
        and max((len(value) for value in first_row_values), default=0) <= 60
    )
    if boundary_ratio > 0.3 and len(rows) >= 2 and not (full_header and fragment_ratio == 0):
        return False, "boundary_fragments"

    return True, ""


def flatten_hierarchical_header(
    rows: list[list[Any]],
) -> tuple[list[list[str]], int]:
    """Collapse a 2-tier merged header into a single row.

    Detects the common pattern where ``rows[0]`` has ``None``/empty cells over
    which ``rows[1]`` provides sub-headers. Produces a single header row of
    the form ``"Top <em-dash> Sub"`` (forward-filling the top row from left to
    right to handle horizontal merges).

    Returns ``(new_rows, n_header_rows_consumed)``. If no 2-tier pattern is
    detected, returns ``(rows_as_str, 1)`` unchanged (rows stringified).
    """
    if not rows:
        return [], 0
    if len(rows) < 2:
        return [[_cell_str(c) for c in rows[0]]], 1

    r0 = rows[0]
    r1 = rows[1]
    ncols = max(len(r0), len(r1))

    def at(row: list[Any], i: int) -> str:
        return _cell_str(row[i]) if i < len(row) else ""

    # Detect: at least one column where r0 is empty AND r1 has content; AND
    # at least one column where both r0 and r1 have content (otherwise the
    # whole r1 is just a normal data row, not sub-headers).
    has_subheader_col = False
    has_overlap_col = False
    for i in range(ncols):
        top, sub = at(r0, i), at(r1, i)
        if not top and sub:
            has_subheader_col = True
        if top and sub:
            has_overlap_col = True

    rows_str: list[list[str]] = [[at(r, i) for i in range(ncols)] for r in rows]

    if not (has_subheader_col and has_overlap_col):
        return rows_str, 1

    # Forward-fill r0 left-to-right (handles horizontally merged top cells).
    last_top = ""
    merged: list[str] = []
    for i in range(ncols):
        top = rows_str[0][i]
        sub = rows_str[1][i]
        if top:
            last_top = top
        effective_top = top or last_top
        if effective_top and sub and effective_top != sub:
            merged.append(f"{effective_top}{_HEADER_JOIN}{sub}")
        else:
            merged.append(effective_top or sub)

    return [merged] + rows_str[2:], 2


def _truncate(s: str, max_len: int) -> str:
    s = s.strip()
    if len(s) <= max_len:
        return s
    return s[: max_len - 1].rstrip() + _TRUNC


def table_to_facts(
    caption: str | None,
    header: list[str],
    data_rows: list[list[str]],
    *,
    max_rows: int = 20,
    max_label_len: int = 80,
) -> str:
    """Generate a quoted "di\u1ec5n gi\u1ea3i" sentence block for RAG embedding.

    Returns ``""`` (empty) when the table is too large (``> max_rows``) or has
    fewer than 2 columns - embedding the verbose form would only bloat chunks
    without adding semantic value in those cases.

    Output shape (single Markdown blockquote):

        > Di\u1ec5n gi\u1ea3i <caption>: <row1_label>: <h1>=<v1>; <h2>=<v2>. <row2_label>: ...

    The caller is expected to append this AFTER the markdown table so a
    retriever pulling either form gets the same facts.
    """
    if not header or len(header) < 2:
        return ""
    if not data_rows or len(data_rows) > max_rows:
        return ""

    parts: list[str] = []
    for row in data_rows:
        if not row:
            continue
        label = _truncate(row[0], max_label_len)
        if not label:
            continue
        pairs: list[str] = []
        for j in range(1, min(len(row), len(header))):
            h = header[j].strip()
            v = row[j].strip() if j < len(row) else ""
            if not h or not v:
                continue
            pairs.append(f"{h}={v}")
        if not pairs:
            continue
        parts.append(f"{label}: " + "; ".join(pairs))

    if not parts:
        return ""

    caption_part = f" {caption.strip()}" if caption and caption.strip() else ""
    return f"> {_FACT_PREFIX}{caption_part}: " + ". ".join(parts) + "."
