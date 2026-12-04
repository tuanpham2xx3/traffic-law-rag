"""Remove repeated Công báo page headers from chosen OCR candidates."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

from traffic_corpus.ingestion.ocr_corrections import strip_page_furniture


PAGE_MARKER = re.compile(r"(<!--\s*tc_page:\s*\d+\s+method:\s*[^>]+-->)")
PAGE_NUMBER = re.compile(r"tc_page:\s*(\d+)")


def repair(path: Path) -> list[dict[str, object]]:
    text = path.read_text(encoding="utf-8")
    parts = PAGE_MARKER.split(text)
    ledger: list[dict[str, object]] = []
    for index in range(1, len(parts), 2):
        marker = parts[index]
        match = PAGE_NUMBER.search(marker)
        if not match:
            continue
        page = int(match.group(1))
        body_index = index + 1
        fixed, removed = strip_page_furniture(parts[body_index], page=page)
        if removed:
            parts[body_index] = "\n" + fixed + "\n"
            ledger.append({"path": str(path), "page": page, "removed": removed})
    if ledger:
        path.write_text("".join(parts), encoding="utf-8", newline="\n")
    return ledger


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--index",
        type=Path,
        default=Path("data/laws/preprocessed/_runs/ocr_v2/final_candidates_20260907.json"),
    )
    parser.add_argument(
        "--ledger",
        type=Path,
        default=Path("data/laws/preprocessed/_runs/ocr_v2/page_furniture_cleanup_20260907.jsonl"),
    )
    args = parser.parse_args()
    index = json.loads(args.index.read_text(encoding="utf-8"))
    all_rows: list[dict[str, object]] = []
    for row in index["documents"]:
        all_rows.extend(repair(Path(row["candidate"])))
    args.ledger.parent.mkdir(parents=True, exist_ok=True)
    args.ledger.write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in all_rows),
        encoding="utf-8",
        newline="\n",
    )
    print(json.dumps({"pages_changed": len(all_rows), "ledger": str(args.ledger.resolve())}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
