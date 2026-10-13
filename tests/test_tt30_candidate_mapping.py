import json
from pathlib import Path

from tools.eval.build_tt30_candidate_mapping import build


def test_candidate_mapping_requires_independent_review(tmp_path):
    package = tmp_path / "package.json"
    review = tmp_path / "review.json"
    package.write_text(json.dumps({"source_sha256": "a", "chunks": [{"chunk_id": "dieu_31", "content_hash": "h31"}, {"chunk_id": "dieu_32", "content_hash": "h32"}]}), encoding="utf-8")
    review.write_text(json.dumps({"independent_verdict": "PASS_WITH_SCOPE_NOTE", "review_status": "PASS_WITH_SCOPE_NOTE", "findings": [{"chunk_id": "dieu_31", "normalized_content_hash": "h31"}, {"chunk_id": "dieu_32", "normalized_content_hash": "h32"}]}), encoding="utf-8")
    out = tmp_path / "out.json"
    result = build(package, review, out)
    assert len(result["mappings"]) == 2
    assert result["pinned_corpus_integration"] is False
    assert all(row["admitted"] is False for row in result["mappings"])
