#!/usr/bin/env python3
"""Extract TVPL data-type anchors from saved HTML without dependencies."""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path


def decode_html(raw: bytes) -> tuple[str, str, int]:
    """Decode using BOM/meta charset and report replacement characters."""
    head = raw[:4096].decode("ascii", errors="ignore")
    match = re.search(r"charset\s*=\s*['\"]?([\w.-]+)", head, re.I)
    candidates = ["utf-8-sig"]
    if match:
        candidates.insert(0, match.group(1))
    candidates.extend(["utf-8", "windows-1258"])
    for encoding in dict.fromkeys(candidates):
        try:
            return raw.decode(encoding), encoding, 0
        except (UnicodeDecodeError, LookupError):
            continue
    text = raw.decode("utf-8", errors="replace")
    return text, "utf-8-replace", text.count("\ufffd")


class MarkerParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=False)
        self.markers: list[dict[str, object]] = []
        self.active: dict[str, object] | None = None
        self.depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_map = dict(attrs)
        if self.active is not None:
            self.depth += 1
            self.active["outer"].append(self.get_starttag_text() or "")
        elif tag.lower() == "a" and attr_map.get("data-type"):
            self.active = {
                "anchor": attr_map.get("name"), "class": attr_map.get("class"),
                "data_action": attr_map.get("data-action"),
                "data_type": attr_map.get("data-type"), "text_parts": [],
                "outer": [self.get_starttag_text() or ""],
            }
            self.depth = 0

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if self.active is not None:
            self.active["outer"].append(self.get_starttag_text() or "")

    def handle_data(self, data: str) -> None:
        if self.active is not None:
            self.active["text_parts"].append(data)
            self.active["outer"].append(data)

    def _handle_ref(self, token: str) -> None:
        if self.active is not None:
            self.active["text_parts"].append(html.unescape(token))
            self.active["outer"].append(token)

    def handle_entityref(self, name: str) -> None:
        self._handle_ref(f"&{name};")

    def handle_charref(self, name: str) -> None:
        self._handle_ref(f"&#{name};")

    def handle_endtag(self, tag: str) -> None:
        if self.active is None:
            return
        self.active["outer"].append(f"</{tag}>")
        if self.depth:
            self.depth -= 1
        elif tag.lower() == "a":
            marker = {k: v for k, v in self.active.items() if k not in {"text_parts", "outer"}}
            marker["text"] = " ".join("".join(self.active["text_parts"]).split())
            marker["outer_html"] = "".join(self.active["outer"])
            self.markers.append(marker)
            self.active = None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("html_file", type=Path)
    ap.add_argument("--output", type=Path)
    args = ap.parse_args()
    raw = args.html_file.read_bytes()
    decoded, encoding, replacements = decode_html(raw)
    parser = MarkerParser()
    parser.feed(decoded)
    result = {
        "schema": "tvpl-marker-extract-v1",
        "source_file": str(args.html_file.resolve()),
        "source_sha256": hashlib.sha256(raw).hexdigest(),
        "detected_encoding": encoding,
        "replacement_character_count": replacements,
        "marker_count": len(parser.markers),
        "markers": parser.markers,
    }
    rendered = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered, encoding="utf-8")
    else:
        if hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(encoding="utf-8")
        print(rendered, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
