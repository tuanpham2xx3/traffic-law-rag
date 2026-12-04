"""Repair candidate frontmatter that was written through a non-UTF-8 shell."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path


METADATA = {
    "LAW-TTATGTDB-2024-P1": {
        "official_symbol": "36/2024/QH15",
        "title": "Luật Trật tự, an toàn giao thông đường bộ - phần 1",
        "issuer": "Quốc hội",
    },
    "LAW-TTATGTDB-2024-P2": {
        "official_symbol": "36/2024/QH15",
        "title": "Luật Trật tự, an toàn giao thông đường bộ - phần 2",
        "issuer": "Quốc hội",
    },
    "LAW-DUONGBO-2024": {
        "official_symbol": "35/2024/QH15",
        "title": "Luật Đường bộ",
        "issuer": "Quốc hội",
    },
    "ND-165-2024": {
        "official_symbol": "165/2024/NĐ-CP",
        "title": "Nghị định 165/2024/NĐ-CP",
        "issuer": "Chính phủ",
    },
    "TT-65-2024-BCA": {
        "official_symbol": "65/2024/TT-BCA",
        "title": "Thông tư 65/2024/TT-BCA",
        "issuer": "Bộ Công an",
    },
    "TT-79-2024-BCA": {
        "official_symbol": "79/2024/TT-BCA",
        "title": "Thông tư 79/2024/TT-BCA",
        "issuer": "Bộ Công an",
    },
    "ND-241-2026": {
        "official_symbol": "241/2026/NĐ-CP",
        "title": "Nghị định 241/2026/NĐ-CP",
        "issuer": "Chính phủ",
    },
    "TT-105-2026-BCA": {
        "official_symbol": "105/2026/TT-BCA",
        "title": "Thông tư 105/2026/TT-BCA",
        "issuer": "Bộ Công an",
    },
    "TT-13-2025-BCA-P1": {
        "official_symbol": "13/2025/TT-BCA",
        "title": "Thông tư 13/2025/TT-BCA - phần 1",
        "issuer": "Bộ Công an",
    },
    "TT-13-2025-BCA-P2": {
        "official_symbol": "13/2025/TT-BCA",
        "title": "Thông tư 13/2025/TT-BCA - phần 2",
        "issuer": "Bộ Công an",
    },
    "TT-51-2025-BCA": {
        "official_symbol": "51/2025/TT-BCA",
        "title": "Thông tư 51/2025/TT-BCA",
        "issuer": "Bộ Công an",
    },
    "ND-238-2026": {
        "official_symbol": "238/2026/NĐ-CP",
        "title": "Nghị định 238/2026/NĐ-CP",
        "issuer": "Chính phủ",
    },
}


def repair(path: Path, values: dict[str, str]) -> bool:
    text = path.read_text(encoding="utf-8")
    match = re.match(r"\A---\r?\n(.*?)\r?\n---\r?\n", text, re.S)
    if not match:
        raise ValueError(f"frontmatter missing: {path}")
    header = match.group(1)
    for key, value in values.items():
        line = f"{key}: {value}"
        pattern = re.compile(rf"(?m)^{re.escape(key)}:.*$")
        if not pattern.search(header):
            raise ValueError(f"frontmatter field missing: {key} ({path})")
        header = pattern.sub(line, header, count=1)
    updated = "---\n" + header + "\n---\n" + text[match.end():]
    if updated == text:
        return False
    path.write_text(updated, encoding="utf-8", newline="\n")
    return True


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--index", type=Path, default=Path("data/laws/preprocessed/_runs/ocr_v2/final_candidates_20260907.json"))
    parser.add_argument(
        "--root",
        type=Path,
        help="Repair every Markdown file below this root using its doc_id (instead of only the final index).",
    )
    args = parser.parse_args()
    changed = []
    if args.root:
        paths = sorted(args.root.rglob("*.md"))
        for path in paths:
            text = path.read_text(encoding="utf-8")
            match = re.match(r"\A---\r?\n(.*?)\r?\n---\r?\n", text, re.S)
            if not match:
                continue
            doc_match = re.search(r"(?m)^doc_id:\s*(\S+)\s*$", match.group(1))
            if not doc_match:
                continue
            doc_id = doc_match.group(1)
            values = METADATA.get(doc_id)
            if values and repair(path, values):
                changed.append(str(path))
    else:
        index = json.loads(args.index.read_text(encoding="utf-8"))
        for row in index["documents"]:
            doc_id = str(row["doc_id"])
            values = METADATA.get(doc_id)
            if not values:
                continue
            path = Path(row["candidate"])
            if repair(path, values):
                changed.append(doc_id)
    print(json.dumps({"changed": changed, "count": len(changed)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
