import hashlib

from tools.data.question_pool_train_v1_audit import audit_fast_lane


def fixture():
    controller = [{
        "source_unit_id": "sourcebody:one",
        "body_sha256": hashlib.sha256(b"A exact source body.").hexdigest(),
        "text": "A exact source body.",
        "source_chunk_ids": ["doc::article::chunk-1"],
        "source_groups": ["doc::article"],
        "canonical_family": "doc::article",
        "source_records": [{"chunk_id": "doc::article::chunk-1", "content_hash": "sha256:one"}],
    }]
    inventory = [{
        "unit_id": "sourcebody:inventory-one",
        "body_sha256": hashlib.sha256(b"A exact source body.").hexdigest(),
        "text": "A exact source body.",
        "chunk_ids": ["doc::article::chunk-1"],
        "source_groups": ["doc::article"],
        "canonical_family": "doc::article",
        "source_records": [{"chunk_id": "doc::article::chunk-1", "content_hash": "sha256:one"}],
    }]
    splits = [{
        "chunk_id": "doc::article::chunk-1",
        "split": "train",
        "train_admitted": False,
        "component_id": "doc::article",
        "reason": "canonical_article_pending_split",
    }]
    blocked = [{"canonical_family": "doc::article", "reason": "missing reconciled closure; not proof of Gold leakage"}]
    return controller, inventory, splits, blocked


def test_exact_inventory_match_does_not_infer_admission_or_gold_leakage():
    controller, inventory, splits, blocked = fixture()
    result = audit_fast_lane(controller, inventory, splits, blocked)

    assert result["source_identity_match_count"] == 1
    assert result["current_split_train_not_admitted_body_count"] == 1
    assert result["current_train_admitted_body_count"] == 0
    assert result["source_blocked_family_overlap_body_count"] == 1
    assert result["gold_protected_scope_status"] == "not_certified"
    assert result["gate"] == "STOP_NOT_MET_CURRENT_SPLIT"


def test_inventory_text_or_identity_mismatch_is_reported():
    controller, inventory, splits, blocked = fixture()
    inventory[0]["text"] = "Different body."
    result = audit_fast_lane(controller, inventory, splits, blocked)

    assert result["source_identity_match_count"] == 0
    assert "body_text_mismatch:sourcebody:one" in result["source_identity_issues"]
