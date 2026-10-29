import json
from pathlib import Path

from tools.data.amendment_train_chunks import audit_chunk_revision, map_chunk_rows


def row(chunk_id, text, *, article="Điều 1", page=1, heading=None):
    return {
        "chunk_id": chunk_id, "doc_id": "DOC", "text": text,
        "article_path": {"article": article}, "page_start": page, "page_end": page,
        "heading_chain": heading or [article],
    }


def test_exact_body_with_changed_article_is_not_same_location():
    old = [row("old", "Nội dung", article="Điều 42")]
    new = [row("new", "Nội dung", article="Điều 41")]
    mapped = map_chunk_rows(old, new)
    assert mapped[0]["status"] == "exact_body_metadata_changed"
    assert mapped[0]["eligible_for_label_rebind"] is False


def test_inline_article_references_cannot_become_heading_without_audit():
    new = [row("new", "Dẫn chiếu Điều 42, Điều 43 để thực hiện.", article="Điều 42",
               heading=["Điều 42, Điều 43"])]
    report = audit_chunk_revision(new, [])
    assert report["gate"] == "STOP_NOT_MET_CHUNK_REVISION"
    assert report["heading_reference_traps"] == ["new"]


def test_duplicate_new_ids_and_unmapped_eligible_units_block():
    old = [row("old", "Không còn trong bản mới")]
    new = [row("dup", "A"), row("dup", "B")]
    report = audit_chunk_revision(new, map_chunk_rows(old, new))
    assert report["duplicate_new_ids"] == ["dup"]
    assert report["unmapped_eligible_units"] == 1
    assert report["gate"] == "STOP_NOT_MET_CHUNK_REVISION"


def test_exact_same_location_revision_passes_without_stale_id_reuse():
    old = [row("old", "Nội dung")]
    new = [row("new", "Nội dung")]
    mapping = map_chunk_rows(old, new)
    report = audit_chunk_revision(new, mapping)
    assert mapping[0]["eligible_for_label_rebind"] is True
    assert report["gate"] == "PASS_CHUNK_REVISION"
    assert report["stale_ids_reused"] == 0
