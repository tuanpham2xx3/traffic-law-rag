"""Validate TT30 supplemental witnesses without admitting them to corpus/runtime."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path


def validate(package_path: Path, root: Path = Path(".")) -> dict:
    package_path, root = Path(package_path), Path(root)
    package = json.loads(package_path.read_text(encoding="utf-8"))
    pdf = root / package["source_pdf"]
    pdf_sha = hashlib.sha256(pdf.read_bytes()).hexdigest()
    errors = []
    if pdf_sha != package.get("source_sha256"):
        errors.append("source_sha256_mismatch")
    chunks = package.get("chunks")
    if not isinstance(chunks, list) or len(chunks) != 2:
        errors.append("expected_two_article_witnesses")
    ids = set()
    for chunk in chunks or []:
        if chunk.get("chunk_id") in ids:
            errors.append("duplicate_chunk_id")
        ids.add(chunk.get("chunk_id"))
        if chunk.get("page_start") != 35 or chunk.get("page_end") != 35:
            errors.append("invalid_physical_page")
        if chunk.get("source_sha256") != pdf_sha:
            errors.append("chunk_source_hash_mismatch")
        if hashlib.sha256(chunk.get("text", "").encode("utf-8")).hexdigest() != chunk.get("content_hash"):
            errors.append("content_hash_mismatch")
        if chunk.get("admitted") is not False or chunk.get("source_relative") is not True:
            errors.append("unsafe_admission_flag")
    if package.get("pinned_corpus_integration") is not False:
        errors.append("package_must_not_claim_pinned_integration")
    if package.get("current_law_admitted") is not False or package.get("coverage_certificate") is not None:
        errors.append("package_must_not_claim_current_law")
    return {"valid": not errors, "errors": errors, "chunk_count": len(chunks or []), "source_sha256": pdf_sha, "admitted": False}


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("package", type=Path)
    args = parser.parse_args()
    result = validate(args.package)
    print(json.dumps(result, ensure_ascii=False))
    raise SystemExit(0 if result["valid"] else 1)
