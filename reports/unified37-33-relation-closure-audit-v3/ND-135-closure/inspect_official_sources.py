from pathlib import Path
import sys
from pypdf import PdfReader

sys.stdout.reconfigure(encoding="utf-8")

root = Path(__file__).parent
checks = {
    "ND-38-2024-official.pdf": ("Điều 60.", "135/2021/NĐ-CP"),
    "ND-61-2026-official.pdf": ("Bãi bỏ một số quy định sau", "Nghị định số 135/2021/NĐ-CP"),
    "ND-184-2025-PART1": ("Điều 21.",),
}
for name, needles in checks.items():
    source_path = root / name
    if name == "ND-184-2025-PART1":
        source_path = Path.cwd() / "data/laws/unified37/v1/sources/pdfs/39b1de0315d85dd4ba33cc91c03a5c3480d0fcb204f52c0b77037b9785cb8048.pdf"
    reader = PdfReader(str(source_path))
    print(f"{name}: pages={len(reader.pages)}")
    for index, page in enumerate(reader.pages, start=1):
        text = page.extract_text() or ""
        flat = " ".join(text.split())
        if all(needle in flat for needle in needles) or "135/2021" in flat:
            print(f"  page={index}")
            print(text[:5000])
