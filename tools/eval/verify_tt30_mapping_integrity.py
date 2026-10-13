"""Verify TT30 candidate mappings are bound to reviewed content and page hashes."""
from __future__ import annotations
import hashlib, json
from pathlib import Path

def verify(package_path: Path, review_path: Path, mapping_path: Path) -> dict:
    package = json.loads(Path(package_path).read_text(encoding="utf-8"))
    review = json.loads(Path(review_path).read_text(encoding="utf-8"))
    mapping = json.loads(Path(mapping_path).read_text(encoding="utf-8"))
    findings = {f["chunk_id"]: f for f in review.get("findings", []) if isinstance(f, dict) and "chunk_id" in f}
    chunks = {c["chunk_id"]: c for c in package.get("chunks", [])}
    errors = []
    if mapping.get("package_sha256") != hashlib.sha256(Path(package_path).read_bytes()).hexdigest(): errors.append("package_hash_mismatch")
    if mapping.get("independent_review_sha256") != hashlib.sha256(Path(review_path).read_bytes()).hexdigest(): errors.append("review_hash_mismatch")
    for row in mapping.get("mappings", []):
        cid = row.get("chunk_id"); chunk = chunks.get(cid); finding = findings.get(cid)
        if not chunk or not finding: errors.append(f"missing_review_binding:{cid}"); continue
        if row.get("source_sha256") != chunk.get("source_sha256"): errors.append(f"source_hash_mismatch:{cid}")
        if row.get("source_page") != chunk.get("source_page"): errors.append(f"page_mismatch:{cid}")
        if row.get("content_hash") != chunk.get("content_hash"): errors.append(f"content_hash_mismatch:{cid}")
        if row.get("review_normalized_content_hash") != finding.get("normalized_content_hash"): errors.append(f"review_hash_binding_mismatch:{cid}")
        if finding.get("package_content_hash_matches_recomputed_repaired_text") is not True: errors.append(f"review_recompute_not_passed:{cid}")
    return {"valid": not errors, "errors": errors, "mapping_count": len(mapping.get("mappings", [])), "admitted": mapping.get("current_law_admitted", False)}

if __name__ == "__main__":
    import argparse
    p = argparse.ArgumentParser(); p.add_argument("package", type=Path); p.add_argument("review", type=Path); p.add_argument("mapping", type=Path)
    args = p.parse_args(); result = verify(args.package, args.review, args.mapping); print(json.dumps(result, ensure_ascii=False)); raise SystemExit(0 if result["valid"] else 1)
