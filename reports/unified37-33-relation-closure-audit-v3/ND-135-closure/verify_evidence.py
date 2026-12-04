import hashlib
import json
import re
from pathlib import Path

from pypdf import PdfReader

ROOT = Path(__file__).parent
REPO = ROOT.parents[2]
evidence = json.loads((ROOT / "evidence.json").read_text(encoding="utf-8"))

def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()

def normalized_pages(path: Path):
    reader = PdfReader(str(path))
    pages = [" ".join((page.extract_text() or "").split()) for page in reader.pages]
    # PDF text extraction occasionally inserts spaces around a legal-symbol hyphen.
    return [re.sub(r"(?<=[A-ZĐ])\s*-\s*(?=[A-Z])", "-", text) for text in pages]

sources = {item["instrument"]: item for item in evidence["sources"]}
nd135 = sources["ND-135-2021"]
nd135_path = REPO / nd135["local_path"]
assert sha(nd135_path) == nd135["sha256"]
assert len(PdfReader(str(nd135_path)).pages) == nd135["page_count"]

nd38 = sources["ND-38-2024"]
nd38_path = REPO / nd38["local_path"]
assert sha(nd38_path) == nd38["sha256"]
nd38_pages = normalized_pages(nd38_path)
assert len(nd38_pages) == nd38["page_count"]
assert "Điều 60. Sửa đổi, bổ sung" in nd38_pages[68]
assert "135/2021/NĐ-CP" in nd38_pages[68]
assert "Bổ sung điểm k" in nd38_pages[68]
assert "Bổ sung Danh mục X" in nd38_pages[69]
assert "DANH MỤC X" in nd38_pages[70]
assert "135/2021/NĐ-CP" in nd38_pages[70]

nd184 = sources["ND-184-2025"]
nd184_path = REPO / nd184["local_corpus_path"]
assert sha(nd184_path) == nd184["sha256"]
assert "Article 21" in nd184["official_text_locations"]
assert "NĐ135" in nd184["official_text_locations"]
assert "NĐ38" in nd184["official_text_locations"]

nd61 = sources["ND-61-2026"]
nd61_path = REPO / nd61["local_path"]
assert sha(nd61_path) == nd61["sha256"]
nd61_pages = normalized_pages(nd61_path)
assert len(nd61_pages) == nd61["page_count"]
page23 = nd61_pages[20]
for phrase in (
    "Điều 23. Hiệu lực thi hành",
    "01 tháng 4 năm 2026",
    "Nghị định số 135/2021/NĐ-CP",
    "Điều 60 Nghị định số 38/2024/NĐ-CP",
    "Điều 21 Nghị định số 184/2025/NĐ-CP",
):
    assert phrase in page23, phrase

assert evidence["chain_disposition"]["scoped_nd135_chain_verified"] is True
assert evidence["chain_disposition"]["global_33_instrument_relation_closure"] is False
assert evidence["chain_disposition"]["new_split_issued"] is False
assert evidence["chain_disposition"]["new_questions_drafted"] == 0
assert evidence["chain_disposition"]["train_admitted"] == 0

manifest = json.loads((ROOT / "manifest.json").read_text(encoding="utf-8"))
for relpath, expected in manifest["file_hashes"].items():
    assert sha(ROOT / relpath) == expected, relpath
print("PASS: official-source hashes, ND38 amendment payload, ND61 repeal payload, and conservative split/closure gate")
