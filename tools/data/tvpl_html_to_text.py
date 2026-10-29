"""Serialize a TVPL legal-body HTML fragment without splitting inline text nodes.

This intentionally does not perform main-content discovery.  Callers must first
select the verified TVPL legal body (currently ``.content1``).  Block elements
produce line boundaries, inline elements do not, and table rows retain explicit
cell separators.
"""

from __future__ import annotations

import re
from collections.abc import Iterable

from lxml import etree, html as lxml_html


BLOCK_TAGS = {
    "address",
    "article",
    "aside",
    "blockquote",
    "div",
    "dl",
    "dt",
    "dd",
    "fieldset",
    "figcaption",
    "figure",
    "footer",
    "form",
    "h1",
    "h2",
    "h3",
    "h4",
    "h5",
    "h6",
    "header",
    "hr",
    "li",
    "main",
    "nav",
    "ol",
    "p",
    "pre",
    "section",
    "ul",
}
DROP_TAGS = {"script", "style", "template", "noscript"}


def _tag_name(node: etree._Element) -> str:
    tag = node.tag
    if not isinstance(tag, str):
        return ""
    return tag.rsplit("}", 1)[-1].lower()


def _collapse_inline(text: str) -> str:
    return re.sub(r"[\s\u00a0]+", " ", text).strip()


def _cell_text(cell: etree._Element) -> str:
    # Inline tags must not inject separators: <span>t</span><span>ăng</span>
    # is the single word "tăng". Source whitespace is normalized afterwards.
    return _collapse_inline("".join(cell.itertext()))


def _serialize_table(table: etree._Element) -> list[str]:
    lines: list[str] = []
    for row in table.xpath(".//tr[not(ancestor::table[2])]"):
        cells = row.xpath("./th|./td")
        values = [_cell_text(cell) for cell in cells]
        if any(values):
            lines.append(" | ".join(values))
    return lines


def _walk(node: etree._Element, output: list[str]) -> None:
    tag = _tag_name(node)
    # lxml represents comments and processing instructions as nodes whose
    # ``tag`` is not a string. Their payload is provenance/implementation
    # metadata, not visible legal text.
    if not tag:
        return
    if tag in DROP_TAGS:
        return
    if tag == "table":
        output.append("\n")
        output.extend(line + "\n" for line in _serialize_table(node))
        return

    if tag in BLOCK_TAGS:
        output.append("\n")
    if tag == "br":
        output.append("\n")
    if node.text:
        output.append(node.text)
    for child in node:
        _walk(child, output)
        if child.tail:
            output.append(child.tail)
    if tag in BLOCK_TAGS:
        output.append("\n")


def legal_html_to_text(fragment: str | etree._Element) -> str:
    """Convert an already-selected legal HTML fragment to stable plain text."""

    root = lxml_html.fromstring(fragment) if isinstance(fragment, str) else fragment
    chunks: list[str] = []
    _walk(root, chunks)
    lines = [_collapse_inline(line) for line in "".join(chunks).splitlines()]

    compact: list[str] = []
    for line in lines:
        if line:
            compact.append(line)
        elif compact and compact[-1] != "":
            compact.append("")
    return "\n".join(compact).strip()
