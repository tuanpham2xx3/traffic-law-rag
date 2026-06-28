"""Convert a .docx file to clean Markdown using mammoth + ingestion.clean."""

from __future__ import annotations

import sys
from pathlib import Path

import mammoth

# Ensure the project root is on sys.path so package imports work from direct execution.
project_root = Path(__file__).resolve().parents[1]
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

from traffic_corpus.ingestion.clean import clean_text, format_headings


def docx_to_markdown(docx_path: Path) -> str:
    """Extract markdown from .docx using mammoth, then clean with ingestion tools."""
    with open(docx_path, "rb") as f:
        result = mammoth.convert_to_markdown(f)

    raw_md = result.value
    messages = result.messages
    if messages:
        print(f"[WARN] mammoth messages:", file=sys.stderr)
        for msg in messages:
            print(f"  - {msg}", file=sys.stderr)

    # Apply the ingestion cleaning pipeline
    cleaned = clean_text(raw_md)
    final = format_headings(cleaned)
    return final


def main() -> None:
    if len(sys.argv) < 2:
        print("Usage: py -3 -m tools.docs.docx_to_md <input.docx> [output.md]")
        sys.exit(1)

    docx_path = Path(sys.argv[1])
    if not docx_path.is_file():
        print(f"Error: file not found: {docx_path}", file=sys.stderr)
        sys.exit(2)

    if len(sys.argv) >= 3:
        out_path = Path(sys.argv[2])
    else:
        out_path = docx_path.with_suffix(".md")

    md_content = docx_to_markdown(docx_path)
    out_path.write_text(md_content, encoding="utf-8")
    print(f"OK: {out_path}  ({len(md_content):,} chars)")


if __name__ == "__main__":
    main()
