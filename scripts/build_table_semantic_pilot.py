"""Build the first semantic-table pilot from TT-47 pages 52-53."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import pdfplumber

from traffic_corpus.ingestion.table_semantics import (
    build_semantic_facts,
    render_semantic_markdown,
    stitch_table_pages,
)


DEFAULT_PDF = Path("data/laws/raw/LAW-TTATGTDB-2024_bundle/TT-47-2024-BGTVT.pdf")
DEFAULT_OUT = Path("data/laws/curation/tables_v1/pilot/TT-47-2024-BGTVT-p52-53-t1")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--pdf", type=Path, default=DEFAULT_PDF)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()

    with pdfplumber.open(args.pdf) as pdf:
        page_rows = [pdf.pages[51].extract_tables()[0], pdf.pages[52].extract_tables()[0]]
    rows, operations = stitch_table_pages(page_rows)
    manifest, facts = build_semantic_facts(
        table_id="TT-47-2024-BGTVT::p52-53::t1",
        doc_id="TT-47-2024-BGTVT",
        pages=[52, 53],
        caption="Mẫu số 02. Phiếu kiểm định dùng cho xe máy chuyên dùng",
        rows=rows,
        semantic_headers=["TT", "Hạng mục kiểm tra", "Nội dung kiểm tra", "Kết luận (1)"],
        context="Trong Mẫu số 02, Phiếu kiểm định xe máy chuyên dùng:",
        # The PDF image confirms this OCR text token; retain the original
        # cells in the manifest and record the correction explicitly.
        visual_corrections={"Đồi với": "Đối với"},
        row_pages={str(row): [52] if row <= 6 else [53] for row in range(1, 19)},
    )
    manifest["stitch_operations"] = operations
    manifest["raw_page_row_counts"] = [len(page) for page in page_rows]
    manifest["raw_page_rows"] = page_rows
    args.out.parent.mkdir(parents=True, exist_ok=True)
    (args.out.with_suffix(".manifest.json")).write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    with args.out.with_suffix(".facts.jsonl").open("w", encoding="utf-8", newline="\n") as handle:
        for fact in facts:
            handle.write(json.dumps(fact.as_dict(), ensure_ascii=False, sort_keys=True) + "\n")
    args.out.with_suffix(".semantic.md").write_text(render_semantic_markdown(manifest, facts), encoding="utf-8")
    print(json.dumps({"table_id": manifest["table_id"], "facts": len(facts), "rows": len(rows), "out": str(args.out)}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
