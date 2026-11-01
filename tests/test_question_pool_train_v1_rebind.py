import hashlib

import pytest

from tools.data.question_pool_train_v1_rebind import build_rebind, verify_rebind


def _sha(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _fixtures():
    text = "Nguoi lai xe phai chap hanh quy tac."
    chunk_id = "LAW::dieu_1::khoan_1::0001"
    body_hash = _sha(text)
    source_hash = "sha256:old"
    controller = [{
        "source_unit_id": "sourcebody:1",
        "body_sha256": body_hash,
        "text": text,
        "canonical_family": "LAW::dieu_1",
        "source_groups": ["LAW::dieu_1"],
        "source_chunk_ids": [chunk_id],
        "source_records": [{"chunk_id": chunk_id, "content_hash": source_hash}],
    }]
    inventory = [{
        "unit_id": "sourcebody:1",
        "body_sha256": body_hash,
        "text": text,
        "canonical_family": "LAW::dieu_1",
        "source_groups": ["LAW::dieu_1"],
        "chunk_ids": [chunk_id],
        "source_records": [{"chunk_id": chunk_id, "content_hash": source_hash}],
    }]
    current_chunks = [{
        "chunk_id": chunk_id,
        "content_hash": "sha256:current",
        "text": text,
    }]
    return controller, inventory, current_chunks


def test_text_equal_hash_change_is_rebind_revision_not_text_error():
    controller, inventory, current = _fixtures()
    rows, summary = build_rebind(controller, inventory, current)

    assert summary["gate"] == "PASS_SOURCE_REBIND"
    assert summary["body_count"] == 1
    assert summary["hash_revision_required_count"] == 1
    assert rows[0]["disposition"] == "hash_revision_required"
    assert rows[0]["source_content_hash"] == "sha256:old"
    assert rows[0]["current_content_hash"] == "sha256:current"
    assert rows[0]["train_admitted"] is False
    assert verify_rebind(rows, expected_body_count=1) == []


def test_exact_current_hash_is_classified_exact():
    controller, inventory, current = _fixtures()
    current[0]["content_hash"] = "sha256:old"

    rows, summary = build_rebind(controller, inventory, current)

    assert summary["exact_current_count"] == 1
    assert rows[0]["disposition"] == "exact_current"


def test_missing_chunk_is_blocked_without_inventing_mapping():
    controller, inventory, _ = _fixtures()
    rows, summary = build_rebind(controller, inventory, [])

    assert summary["gate"] == "STOP_NOT_MET_SOURCE_REBIND"
    assert rows[0]["disposition"] == "blocked_missing_current_chunk"
    assert rows[0]["current_content_hash"] is None


def test_text_drift_is_blocked_and_not_rewritten():
    controller, inventory, current = _fixtures()
    current[0]["text"] = "Noi dung khac."

    rows, summary = build_rebind(controller, inventory, current)

    assert summary["gate"] == "STOP_NOT_MET_SOURCE_REBIND"
    assert rows[0]["disposition"] == "blocked_text_drift"
    assert rows[0]["body_sha256"] == controller[0]["body_sha256"]
    assert rows[0]["train_admitted"] is False


def test_duplicate_current_chunk_id_fails_closed():
    controller, inventory, current = _fixtures()

    with pytest.raises(ValueError, match="duplicate_current_chunk_id"):
        build_rebind(controller, inventory, current + current)


def test_duplicate_source_identity_fails_closed():
    controller, inventory, current = _fixtures()

    with pytest.raises(ValueError, match="duplicate_controller_source_identity"):
        build_rebind(controller + controller, inventory, current)


def test_duplicate_inventory_identity_fails_closed():
    controller, inventory, current = _fixtures()

    with pytest.raises(ValueError, match="duplicate_inventory_source_identity"):
        build_rebind(controller, inventory + inventory, current)
