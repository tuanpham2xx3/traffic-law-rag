"""Read-only QA for the isolated Gemini/9Router OCR cleanup run."""

from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data/laws/preprocessed/clean-gemini-9router-20260908"
MARKER = re.compile(r"^<!-- tc_page: (\d+) method: .+ -->$")


def main() -> int:
    results = []
    for path in sorted(OUT.glob("*.clean.md")):
        text = path.read_text(encoding="utf-8")
        pages = [int(line.split()[2]) for line in text.splitlines() if MARKER.match(line)]
        known_bad = {
            needle: text.count(needle)
            for needle in (
                "CHINHPHU.VN",
                "Thời gian ký",
                "Mẫu số08TNĐS",
                "“Z7",
                "12/202%",
                "37/2 024",
                "QHI 19",
            )
        }
        results.append(
            {
                "file": path.name,
                "pages": len(pages),
                "page_range": [min(pages), max(pages)] if pages else [],
                "missing_pages": [p for p in range(min(pages), max(pages) + 1) if p not in pages] if pages else [],
                "pipes": text.count("|"),
                "section_glyphs": text.count("§"),
                "question_marks": text.count("?"),
                "unicode_controls": sum(1 for c in text if ord(c) < 32 and c not in "\n\r\t"),
                "empty_page_notes": text.count("tc_page_empty"),
                "placeholders": text.count("[Cần điền thông tin]"),
                "known_bad_residuals": known_bad,
            }
        )
    pdf_hashes = {
        p.name: hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted((OUT / "source_pdfs").glob("*.pdf"))
    }
    report = {"documents": results, "source_pdf_sha256": pdf_hashes}
    (OUT / "qa_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    sys.stdout.buffer.write((json.dumps(report, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
