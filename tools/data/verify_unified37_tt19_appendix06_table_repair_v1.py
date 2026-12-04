"""Read-only verifier for the TT-19 Appendix 06 bounded table repair."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REPORT = ROOT / "reports/unified37-train-ready-controller-v1/tt19-appendix06-table-repair-v1"
SOURCE = ROOT / "data/laws/unified37/v1/sources/markdown/TT-19-2026-BXD-PART1.md"
PDF = ROOT / "data/laws/unified37/v1/sources/pdfs/9a6b692bcc3d5218228a5ddb206d4db4eeed02feaacc30d88c2d309fadea09af.pdf"
IMAGE = ROOT / "reports/unified37-train-ready-controller-v1/table-fidelity-audit-v1/review-pages/TT-19-2026-BXD-p0016.png"
EXPECTED = [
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


def fail(message: str) -> None:
    raise SystemExit(f"FAIL: {message}")


def main() -> None:
    manifest = json.loads((REPORT / "manifest.json").read_text(encoding="utf-8"))
    receipt_path = REPORT / "receipt.json"
    table_path = REPORT / "table.md"
    if manifest.get("schema") != "unified37-bounded-table-serialization-manifest-v1":
        fail("manifest schema")
    for name, path in (("receipt.json", receipt_path), ("table.md", table_path)):
        if not path.is_file() or sha(path) != manifest["files"].get(name):
            fail(f"manifest mismatch: {name}")
    receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
    if receipt.get("status") != "PASS_BOUNDED_TABLE_SERIALIZATION":
        fail("receipt status")
    if receipt["source"]["sha256"] != "7945220cba0b3f453b7b9d174d4cc997ad271c1dfa47b26573841a8107e3d2c0" or sha(SOURCE) != receipt["source"]["sha256"]:
        fail("selected Markdown source pin")
    if receipt["source"]["pdf_sha256"] != "9a6b692bcc3d5218228a5ddb206d4db4eeed02feaacc30d88c2d309fadea09af" or sha(PDF) != receipt["source"]["pdf_sha256"]:
        fail("PDF source pin")
    if receipt["visual_evidence"]["sha256"] != "21dfe9283b6bbc3c45155689a00bcc821f1cb28c2af3373ee6cf659734ea083e" or sha(IMAGE) != receipt["visual_evidence"]["sha256"]:
        fail("visual evidence pin")
    source_text = SOURCE.read_text(encoding="utf-8")
    start = source_text.index("| TT | Cấp kỹ thuật của đường bộ | Kích thước bao ngoài của xe, tổ hợp xe (mét) |")
    end = source_text.index("\n2. Khi có nhu cầu lưu hành xe", start)
    source_rows = [[c.strip() for c in line.strip().strip("|").split("|")] for line in source_text[start:end].splitlines()[3:]]
    if source_rows != EXPECTED:
        fail("source body rows do not match expected values")
    table = table_path.read_text(encoding="utf-8").splitlines()
    if table[1] != "| TT | Cấp kỹ thuật của đường bộ | Chiều cao (mét) | Chiều rộng (mét) |":
        fail("normalized four-leaf-column header")
    output_rows = [[c.strip() for c in line.strip().strip("|").split("|")] for line in table[3:]]
    if output_rows != EXPECTED:
        fail("normalized body grid")
    scope = receipt["scope"]
    if scope["appendix_payload_certified"] or scope["relation_closure_complete"] or scope["train_admitted"] or not scope["source_markdown_modified"]:
        if scope["source_markdown_modified"]:
            fail("source must remain immutable")
        if scope["appendix_payload_certified"] or scope["relation_closure_complete"] or scope["train_admitted"]:
            fail("bounded repair overclaims scope")
    print("PASS_BOUNDED_TABLE_SERIALIZATION: TT-19 Appendix 06 p.16, 8/8 rows and 4 leaf columns; pinned source unchanged; appendix closure/TRAIN remain false.")


if __name__ == "__main__":
    main()
