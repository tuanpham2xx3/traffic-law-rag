"""Verify the pinned local PDFs against byte hashes observed from official portal attachments.

The official hashes were obtained by streaming the Government portal's PDF
attachments on 2026-11-05. This offline verifier checks that the corpus PDF and
source registry still match that recorded official artifact. It does not fetch
the web, certify legal validity, or close amendment/effect relations.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from tools.data.all33_answer_units import ROOT


SOURCES = {
    "ND-166-2024": {
        "source_id": "ND-166-2024",
        "sha256": "64c50afe88122a43fd632955bc3b1a3bc15a235c5cf34157847c58b89099a557",
        "official_record_url": "https://vanban.chinhphu.vn/?classid=1&docid=212253&pageid=27160&typegroupid=4",
        "official_pdf_url": "https://datafiles.chinhphu.vn/cpp/files/vbpq/2025/01/166-nd.signed.pdf",
        "issued": "2024-12-26",
        "effective": "2025-01-01",
    },
    "ND-151-2024": {
        "source_id": "ND-151-2024-PART1",
        "sha256": "6ec6583812e0db65512e04babd30e03c3bf48bf9752a59a88804ac32929552d3",
        "official_record_url": "https://vanban.chinhphu.vn/?classid=1&docid=211956&pageid=27160",
        "official_pdf_url": "https://datafiles.chinhphu.vn/cpp/files/vbpq/2024/12/151-cp.signed.pdf",
        "issued": "2024-11-15",
        "effective": "2025-01-01",
    },
    "ND-158-2024": {
        "source_id": "ND-158-2024-PART1",
        "sha256": "2c9a9e4dbaebf415b33980370b3c184b50d1edc4b220b7f473674527a1c47fe5",
        "official_record_url": "https://vanban.chinhphu.vn/?classid=1&docid=212082&pageid=27160&typegroupid=4",
        "official_pdf_url": "https://datafiles.chinhphu.vn/cpp/files/vbpq/2024/12/158_2024_nd-cp_18122024-signed.pdf",
        "issued": "2024-12-18",
        "effective": "2025-01-01",
    },
    "ND-168-2024": {
        "source_id": "ND-168-2024",
        "sha256": "7bb11b939d162499ab404aa41a940cce05dbf071d9cbae7a8898b00d4b4a48bd",
        "official_record_url": "https://vanban.chinhphu.vn/?classid=1&docid=212167&pageid=27160",
        "official_pdf_url": "https://datafiles.chinhphu.vn/cpp/files/vbpq/2025/01/168-nd-cp.signed.pdf",
        "issued": "2024-12-26",
        "effective": "2025-01-01",
    },
    "TT-73-2024-BCA": {
        "source_id": "TT-73-2024-BCA",
        "sha256": "8765a3e0fd00faf3b38b21bbd9e9614b152ae2a6f9ffc8af47d836fb1e767f9c",
        "official_record_url": "https://vanban.chinhphu.vn/?classid=1&docid=211864&orggroupid=4&pageid=27160",
        "official_pdf_url": "https://datafiles.chinhphu.vn/cpp/files/vbpq/2024/11/73-bca.pdf",
        "issued": "2024-11-15",
        "effective": "2025-01-01",
    },
    "TT-12-2025-BCA": {
        "source_id": "TT-12-2025-BCA-PART1",
        "sha256": "307f993f81e3949da59812a0cbabef58f6d1c4b62caecf8362b84c65ae949ed3",
        "official_record_url": "https://vanban.chinhphu.vn/?docid=213022&pageid=27160",
        "official_pdf_url": "https://datafiles.chinhphu.vn/cpp/files/vbpq/2025/3/15-bca.signed.pdf",
        "issued": "2025-02-28",
        "effective": "2025-03-01",
    },
}


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def verify() -> dict[str, Any]:
    registry_path = ROOT / "data/laws/unified37/v1/sources.jsonl"
    registry = [json.loads(line) for line in registry_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    by_source = {row.get("source_id"): row for row in registry}
    records = []
    errors = []
    for instrument_id, expected in SOURCES.items():
        row = by_source.get(expected["source_id"])
        if not row:
            errors.append(f"missing_source_registry_row:{expected['source_id']}")
            continue
        bindings = row.get("pdf_bindings") or []
        if not bindings:
            errors.append(f"missing_pdf_binding:{instrument_id}")
            continue
        binding = bindings[0]
        pdf = ROOT / "data/laws/unified37/v1" / binding["path"]
        actual = sha256_file(pdf) if pdf.is_file() else None
        if actual != expected["sha256"]:
            errors.append(f"official_pdf_hash_mismatch:{instrument_id}:{actual}")
        mismatched_bindings = [item.get("sha256") for item in bindings if item.get("sha256") != expected["sha256"]]
        if mismatched_bindings:
            errors.append(f"registry_pdf_hash_mismatch:{instrument_id}:{mismatched_bindings}")
        if row.get("source_id") != expected["source_id"]:
            errors.append(f"source_id_mismatch:{instrument_id}")
        records.append({
            "instrument_id": instrument_id,
            "source_id": expected["source_id"],
            "official_record_url": expected["official_record_url"],
            "official_pdf_url": expected["official_pdf_url"],
            "issued": expected["issued"],
            "effective": expected["effective"],
            "expected_official_pdf_sha256": expected["sha256"],
            "corpus_pdf_sha256": actual,
            "registry_pdf_sha256": binding.get("sha256"),
            "registry_binding_count": len(bindings),
            "corpus_page_count": binding.get("page_count"),
            "hash_match": actual == expected["sha256"] == binding.get("sha256"),
        })
    return {
        "schema": "train432-official-source-identity-v1",
        "gate": "PASS_OFFICIAL_PDF_BYTE_IDENTITY" if not errors and len(records) == len(SOURCES) else "HOLD_OFFICIAL_PDF_BYTE_IDENTITY",
        "records": records,
        "records_verified": len(records),
        "expected_records": len(SOURCES),
        "errors": errors,
        "source_authority_scope": "official portal record plus exact attachment-byte match for these six instruments only",
        "legal_current_validity_certified": False,
        "amendment_effect_closure_complete": False,
        "evaluation_authorized": False,
        "model_training_authorized": False,
        "provider_calls": 0,
        "source_mutations": 0,
    }


def main() -> None:
    print(json.dumps(verify(), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
