"""Build a deterministic, non-admitted TT30 source witness package."""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

import fitz


SOURCE_SHA_EXPECTED = "e27ee19d327979354ece0e8d4205f0149bc5118d034038894fd1527b9dc9027a"


def build_package(pdf_path: Path, output_path: Path) -> dict:
    pdf_path, output_path = Path(pdf_path), Path(output_path)
    digest = hashlib.sha256(pdf_path.read_bytes()).hexdigest()
    with fitz.open(pdf_path) as document:
        if len(document) < 35:
            raise ValueError("physical page 35 is required")
        text = document[34].get_text().strip()
    if not text:
        raise ValueError("physical page 35 has no text layer; visual adjudication required")
    chunks = []
    for match in re.finditer(r"(?ms)(?=(?:Điều|Dieu)\s+(?:31|32)\b).*?(?=\n(?:Điều|Dieu)\s+\d+\b|\Z)", text):
        body = match.group(0).strip()
        if not body:
            continue
        article = re.match(r"(?:Điều|Dieu)\s+([^\.\s]+)", body)
        article_no = article.group(1) if article else "unknown"
        chunks.append({
            "chunk_id": f"TT-30-2026-BXD::p035::dieu_{article_no}::supplemental",
            "doc_id": "TT-30-2026-BXD",
            "official_symbol": "30/2026/TT-BXD",
            "title": "Thông tư 30/2026/TT-BXD - supplemental source witness",
            "source_pdf": str(pdf_path),
            "source_sha256": digest,
            "source_page": 35,
            "page_start": 35,
            "page_end": 35,
            "text": body,
            "content_hash": hashlib.sha256(body.encode("utf-8")).hexdigest(),
            "source_relative": True,
            "admitted": False,
        })
    if not chunks:
        raise ValueError("Article31/32 witnesses not found on physical page 35")
    result = {
        "schema": "tt30_supplemental_source_witness_package_v1",
        "source_pdf": str(pdf_path), "source_sha256": digest,
        "physical_page": 35, "chunks": chunks,
        "pinned_corpus_integration": False,
        "current_law_admitted": False, "coverage_certificate": None,
        "next_gate": "Independent mapping review before any corpus pin or G4 Gold use",
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return result
