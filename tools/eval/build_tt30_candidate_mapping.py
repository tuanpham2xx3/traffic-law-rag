"""Create a reviewable TT30 candidate mapping without changing pinned corpus."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path


def build(package_path: Path, review_path: Path, output_path: Path) -> dict:
    package_path, review_path, output_path = map(Path, (package_path, review_path, output_path))
    package = json.loads(package_path.read_text(encoding="utf-8"))
    review = json.loads(review_path.read_text(encoding="utf-8"))
    if review.get("independent_verdict") != "PASS_WITH_SCOPE_NOTE" or review.get("review_status", "PASS_WITH_SCOPE_NOTE") != "PASS_WITH_SCOPE_NOTE":
        raise ValueError("independent supplemental review is not accepted")
    package_sha = hashlib.sha256(package_path.read_bytes()).hexdigest()
    review_sha = hashlib.sha256(review_path.read_bytes()).hexdigest()
    chunks = package.get("chunks", [])
    findings_text = json.dumps(review.get("findings", []), ensure_ascii=False)
    if len(chunks) != 2 or any(c.get("chunk_id") not in findings_text for c in chunks):
        raise ValueError("candidate chunks are not independently reviewed")
    mappings = []
    for chunk in chunks:
        mappings.append({
            "event_id": "tt30-observation-3" if "dieu_31" in chunk["chunk_id"] else "tt30-observation-1",
            "chunk_id": chunk["chunk_id"],
            "target": "Article31" if "dieu_31" in chunk["chunk_id"] else "Article32(1)",
            "source_page": 35,
            "source_sha256": package["source_sha256"],
            "content_hash": chunk["content_hash"],
            "review_normalized_content_hash": next(f.get("normalized_content_hash") for f in review.get("findings", []) if f.get("chunk_id") == chunk["chunk_id"]),
            "review_status": "independently_source_relative",
            "admitted": False,
        })
    result = {
        "schema": "tt30_candidate_mapping_v1",
        "package_sha256": package_sha,
        "independent_review_sha256": review_sha,
        "source_sha256": package["source_sha256"],
        "mappings": mappings,
        "pinned_corpus_integration": False,
        "current_law_admitted": False,
        "coverage_certificate": None,
        "next_gate": "Boundary tests and explicit corpus release review; do not auto-admit",
    }
    output_path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return result


if __name__ == "__main__":
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument("package", type=Path); p.add_argument("review", type=Path); p.add_argument("output", type=Path)
    args = p.parse_args()
    print(json.dumps(build(args.package, args.review, args.output), ensure_ascii=False))
