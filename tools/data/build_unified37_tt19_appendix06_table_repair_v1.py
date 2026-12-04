"""Build a hash-pinned, bounded serialization repair for TT-19 Appendix 06."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REPORT = ROOT / "reports/unified37-train-ready-controller-v1/tt19-appendix06-table-repair-v1"
SOURCE = ROOT / "data/laws/unified37/v1/sources/markdown/TT-19-2026-BXD-PART1.md"
PDF = ROOT / "data/laws/unified37/v1/sources/pdfs/9a6b692bcc3d5218228a5ddb206d4db4eeed02feaacc30d88c2d309fadea09af.pdf"
IMAGE = ROOT / "reports/unified37-train-ready-controller-v1/table-fidelity-audit-v1/review-pages/TT-19-2026-BXD-p0016.png"
VISUAL = ROOT / "reports/unified37-train-ready-controller-v1/table-fidelity-audit-v1/visual-review.json"
EXPECTED_SOURCE_SHA = "7945220cba0b3f453b7b9d174d4cc997ad271c1dfa47b26573841a8107e3d2c0"
EXPECTED_PDF_SHA = "9a6b692bcc3d5218228a5ddb206d4db4eeed02feaacc30d88c2d309fadea09af"
EXPECTED_IMAGE_SHA = "21dfe9283b6bbc3c45155689a00bcc821f1cb28c2af3373ee6cf659734ea083e"
ROWS = [
    ["1", "Đường cao tốc", "4,75", "3,0"],
    ["2", "Đường cao tốc phân kỳ đầu tư", "4,75", "2,8"],
    ["3", "Đường cấp I", "4,50", "3,0"],
    ["4", "Đường cấp II", "4,50", "3,0"],
    ["5", "Đường cấp III đồng bằng", "4,50", "3,0"],
    ["6", "Đường cấp III miền núi", "4,50", "2,8"],
    ["7", "Đường cấp IV đồng bằng", "4,35", "2,8"],
    ["8", "Đường bộ các cấp còn lại", "4,35", "2,5"],
]


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    REPORT.mkdir(parents=True, exist_ok=True)
    source_text = SOURCE.read_text(encoding="utf-8")
    table_start = source_text.index("| TT | Cấp kỹ thuật của đường bộ | Kích thước bao ngoài của xe, tổ hợp xe (mét) |")
    table_end = source_text.index("\n2. Khi có nhu cầu lưu hành xe", table_start)
    original_table = source_text[table_start:table_end]
    source_rows = []
    for line in original_table.splitlines()[3:]:
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if cells:
            source_rows.append(cells)
    if source_rows != ROWS:
        raise SystemExit("Source table body differs from the pinned visual transcription; no repair emitted.")
    if sha(SOURCE) != EXPECTED_SOURCE_SHA or sha(PDF) != EXPECTED_PDF_SHA:
        raise SystemExit("Pinned source hash changed; no repair emitted.")
    image_sha = sha(IMAGE)
    if image_sha != EXPECTED_IMAGE_SHA:
        raise SystemExit("Rendered evidence image hash changed; no repair emitted.")
    visual = json.loads(VISUAL.read_text(encoding="utf-8"))
    if visual["tt19_appendix06_table"]["rows"] != ROWS:
        raise SystemExit("Pinned visual-review transcription differs from expected rows.")
    if len(visual["tt19_appendix06_table"]["leaf_columns"]) != 4:
        raise SystemExit("Expected four leaf columns.")

    normalized = [
        "Tiêu đề nhóm: **Kích thước bao ngoài của xe, tổ hợp xe (mét)** (gồm hai cột Chiều cao và Chiều rộng).",
        "| TT | Cấp kỹ thuật của đường bộ | Chiều cao (mét) | Chiều rộng (mét) |",
        "|---:|---|---:|---:|",
        *["| " + " | ".join(row) + " |" for row in ROWS],
    ]
    table_path = REPORT / "table.md"
    table_path.write_text("\n".join(normalized) + "\n", encoding="utf-8", newline="\n")
    receipt = {
        "schema": "unified37-bounded-table-serialization-repair-v1",
        "status": "PASS_BOUNDED_TABLE_SERIALIZATION",
        "source_doc": "TT-19-2026-BXD-PART1",
        "source_appendix": "Phụ lục số 06",
        "edge_id": "rel_61ea0d33b83dc5bc78d8639d",
        "source": {"markdown": "data/laws/unified37/v1/sources/markdown/TT-19-2026-BXD-PART1.md", "sha256": sha(SOURCE), "pdf": "data/laws/unified37/v1/sources/pdfs/9a6b692bcc3d5218228a5ddb206d4db4eeed02feaacc30d88c2d309fadea09af.pdf", "pdf_sha256": sha(PDF)},
        "visual_evidence": {"image": "reports/unified37-train-ready-controller-v1/table-fidelity-audit-v1/review-pages/TT-19-2026-BXD-p0016.png", "sha256": image_sha, "physical_pdf_page": 16, "reviewer": "Codex /root", "visual_review_json": "reports/unified37-train-ready-controller-v1/table-fidelity-audit-v1/visual-review.json", "visual_review_sha256": sha(VISUAL)},
        "comparison": {"source_body_rows": len(source_rows), "visual_transcribed_rows": len(ROWS), "exact_body_values_match": source_rows == ROWS, "leaf_columns": 4, "group_header": "Kích thước bao ngoài của xe, tổ hợp xe (mét)", "grouped_columns": ["Chiều cao", "Chiều rộng"]},
        "scope": {"table_serialization_repaired": True, "appendix_payload_certified": False, "other_appendix_content_reviewed": False, "relation_closure_complete": False, "train_admitted": False, "source_markdown_modified": False},
        "provider_calls": 0,
        "output": {"path": "table.md", "sha256": sha(table_path)},
    }
    (REPORT / "receipt.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    manifest = {"schema": "unified37-bounded-table-serialization-manifest-v1", "files": {"table.md": sha(table_path), "receipt.json": sha(REPORT / "receipt.json")}}
    (REPORT / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({"status": receipt["status"], "rows": len(source_rows), "visual_page": 16, "source_unchanged": True, "train_admitted": False, "manifest_sha256": sha(REPORT / "manifest.json")}, indent=2))


if __name__ == "__main__":
    main()
