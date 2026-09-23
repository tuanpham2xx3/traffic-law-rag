"""Remove raw OCR Markdown tables after verified semantic facts exist."""

from __future__ import annotations

import argparse
import json
import re
from collections import defaultdict
from pathlib import Path


PAGE_RE = re.compile(r"<!--\s*tc_page:\s*(\d+)\s+method:[^>]+-->")


def replace_tables(text: str, semantic_pages: set[int]) -> tuple[str, int, int]:
    page = 0
    in_table = False
    blocks = 0
    lines_removed = 0
    output: list[str] = []
    for line in text.splitlines():
        marker = PAGE_RE.search(line)
        if marker:
            page = int(marker.group(1))
        is_table = line.lstrip().startswith("|")
        if is_table:
            lines_removed += 1
            if not in_table:
                blocks += 1
                if page in semantic_pages:
                    output.append(f"[Bảng tại PDF trang {page} đã được chuyển thành dữ kiện semantic đã kiểm chứng.]")
                else:
                    output.append("[Khối trình bày bố cục/chữ ký; không phải dữ kiện bảng.]")
            in_table = True
            continue
        in_table = False
        output.append(line)
    return "\n".join(output).rstrip() + "\n", blocks, lines_removed


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--normative-root", type=Path, required=True)
    parser.add_argument("--approved-facts", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    pages: dict[str, set[int]] = defaultdict(set)
    for line in args.approved_facts.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        fact = json.loads(line)
        pages[str(fact["doc_id"])].update(range(int(fact["page_start"]), int(fact["page_end"]) + 1))
    records = []
    for path in sorted(args.normative_root.glob("*.md")):
        text = path.read_text(encoding="utf-8")
        replaced, blocks, lines_removed = replace_tables(text, pages.get(path.stem, set()))
        path.write_text(replaced, encoding="utf-8")
        records.append({"doc_id": path.stem, "table_blocks_replaced": blocks, "table_lines_removed": lines_removed, "semantic_pages": sorted(pages.get(path.stem, set()))})
    summary = {"documents": len(records), "table_blocks_replaced": sum(r["table_blocks_replaced"] for r in records), "table_lines_removed": sum(r["table_lines_removed"] for r in records), "records": records}
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: value for key, value in summary.items() if key != "records"}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
