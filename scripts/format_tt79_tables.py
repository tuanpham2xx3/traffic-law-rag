"""Replace TT-79 appendix table pages with structured Markdown tables."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path


MARKER = re.compile(r"(<!--\s*tc_page:\s*\d+\s+method:\s*[^>]+-->)")
PAGE = re.compile(r"tc_page:\s*(\d+)")


def cell(value: object) -> str:
    return str(value or "").replace("|", "\\|").replace("\r", " ").replace("\n", " ").strip()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--tables", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--ledger", type=Path, required=True)
    args = parser.parse_args()
    table_rows = {int(row["page"]): row for row in (
        json.loads(line) for line in args.tables.read_text(encoding="utf-8").splitlines() if line.strip()
    ) if "error" not in row and row.get("rows")}
    parts = MARKER.split(args.candidate.read_text(encoding="utf-8"))
    ledger: list[dict[str, object]] = []
    for index in range(1, len(parts), 2):
        match = PAGE.search(parts[index])
        if not match:
            continue
        page = int(match.group(1))
        table = table_rows.get(page)
        if not table:
            continue
        columns = [cell(value) for value in table.get("columns", [])]
        if not columns:
            continue
        rows = [row for row in table.get("rows", []) if isinstance(row, list)]
        width = len(columns)
        body = [f"## {cell(table.get('title') or f'Bảng trang {page}')}" , "", "| " + " | ".join(columns) + " |",
                "| " + " | ".join("---" for _ in columns) + " |"]
        for row in rows:
            values = [cell(value) for value in row[:width]] + [""] * max(0, width - len(row))
            body.append("| " + " | ".join(values) + " |")
        notes = cell(table.get("notes"))
        if notes:
            body.extend(["", f"> Ghi chú OCR: {notes}"])
        parts[index + 1] = "\n" + "\n".join(body) + "\n"
        ledger.append({"page": page, "rows": len(rows), "columns": columns, "replaced": True})
    output = "".join(parts)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.ledger.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(output, encoding="utf-8")
    args.ledger.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in ledger), encoding="utf-8")
    print(json.dumps({"pages_replaced": len(ledger), "out": str(args.out.resolve())}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
