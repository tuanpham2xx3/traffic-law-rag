"""Ensure a candidate has one page marker for every raw OCR page."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path


MARKER = re.compile(r"<!--\s*tc_page:\s*(\d+)\s+method:\s*([^>]+?)\s*-->")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--raw-dir", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    text = args.candidate.read_text(encoding="utf-8")
    matches = list(MARKER.finditer(text))
    if not matches:
        raise SystemExit("candidate has no page markers")
    preamble = text[: matches[0].start()]
    existing: dict[int, tuple[str, str]] = {}
    for index, match in enumerate(matches):
        end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        existing[int(match.group(1))] = (match.group(2).strip(), text[match.end() : end].strip())
    raw: dict[int, str] = {}
    for path in sorted(args.raw_dir.glob("*.json")):
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
            raw[int(payload["page"])] = str(payload.get("method") or "tesseract")
        except (OSError, ValueError, KeyError, json.JSONDecodeError):
            continue
    sections = [preamble.rstrip()]
    inserted: list[int] = []
    for page in sorted(raw):
        method, body = existing.get(page, (raw[page], ""))
        sections.append(f"<!-- tc_page: {page} method: {method} -->")
        if body:
            sections.append(body)
        else:
            sections.append("<!-- tc_page_empty -->")
            if page not in existing:
                inserted.append(page)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text("\n\n".join(sections).rstrip() + "\n", encoding="utf-8")
    print(json.dumps({"expected": len(raw), "existing": len(existing), "inserted": inserted}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
