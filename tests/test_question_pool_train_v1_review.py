import hashlib
import json
from pathlib import Path

from tools.data.question_pool_train_v1_review import make_receipt, persist_receipt, reduce_state, validate_receipt


ROOT = Path(__file__).resolve().parents[1]
CONTROLLER = ROOT / "reports/question-pool-train-v1-fast-lane/controller-v1.jsonl"


def load_first():
    row = json.loads(CONTROLLER.read_text(encoding="utf-8").splitlines()[0])
    quote = row["text"]
    receipt = {
        "schema": "question-pool-train-v1-review-receipt-v1",
        "source_unit_id": row["source_unit_id"],
        "body_sha256": row["body_sha256"],
        "reviewer": "Codex /root",
        "provider_calls": 0,
        "reviewed_at": "2026-11-01T10:00:00+07:00",
        "disposition": "verified",
        "reason": "Exact source body contains one self-contained operative rule.",
        "answer_units": [
            {
                "unit_id": "fast-unit:test-1",
                "fact": quote,
                "exact_quote": quote,
                "quote_sha256": hashlib.sha256(quote.encode("utf-8")).hexdigest(),
            }
        ],
        "train_admitted": False,
    }
    return row, receipt


def test_valid_receipt_requires_exact_source_identity_and_quote():
    row, receipt = load_first()
    assert validate_receipt(row, receipt) == []

    wrong_hash = {**receipt, "body_sha256": "0" * 64}
    assert "body_sha256_mismatch" in validate_receipt(row, wrong_hash)

    bad_unit = {**receipt["answer_units"][0], "exact_quote": "không có trong nguồn"}
    wrong_quote = {**receipt, "answer_units": [bad_unit]}
    assert "answer_unit_0_quote_not_in_visible_body" in validate_receipt(row, wrong_quote)


def test_codex_provenance_and_no_provider_calls_are_mandatory():
    row, receipt = load_first()
    assert "reviewer_must_be_codex_root" in validate_receipt(row, {**receipt, "reviewer": "Gemini"})
    assert "provider_calls_must_be_zero" in validate_receipt(row, {**receipt, "provider_calls": 1})


def test_zero_units_are_allowed_only_with_explicit_verified_or_blocked_reason():
    row, receipt = load_first()
    zero = {**receipt, "answer_units": [], "reason": "Heading context only; no independent answer unit."}
    assert validate_receipt(row, zero) == []

    no_reason = {**zero, "reason": ""}
    assert "reason_required" in validate_receipt(row, no_reason)

    admitted_zero = {**zero, "disposition": "admitted", "train_admitted": True}
    assert "admitted_requires_answer_units" in validate_receipt(row, admitted_zero)
    assert "invalid_disposition" in validate_receipt(row, {**receipt, "disposition": "admitted"})


def test_reducer_is_idempotent_and_rejects_conflicting_receipts():
    row, receipt = load_first()
    reduced = reduce_state([row], [receipt, receipt])
    assert len(reduced) == 1
    assert reduced[0]["state"] == "verified"
    assert reduced[0]["train_admitted"] is False
    assert reduced[0]["review_receipt_sha256"]

    conflict = {**receipt, "disposition": "blocked", "answer_units": [], "reason": "Conflicting review."}
    try:
        reduce_state([row], [receipt, conflict])
    except ValueError as exc:
        assert "conflicting_receipts" in str(exc)
    else:
        raise AssertionError("conflicting receipts must stop reduction")


def test_semantic_review_cannot_set_train_admission():
    row, receipt = load_first()
    assert "train_admitted_must_remain_false" in validate_receipt(
        row, {**receipt, "train_admitted": True}
    )


def test_receipt_persistence_is_append_only_idempotent_and_conflict_safe(tmp_path):
    row, receipt = load_first()
    path = tmp_path / "batch-001.jsonl"
    first_hash = persist_receipt(path, row, receipt)
    second_hash = persist_receipt(path, row, receipt)
    assert first_hash == second_hash
    assert len(path.read_text(encoding="utf-8").splitlines()) == 1

    other = {**receipt, "reason": "A different review decision."}
    try:
        persist_receipt(path, row, other)
    except ValueError as exc:
        assert "conflicting_existing_receipt" in str(exc)
    else:
        raise AssertionError("a different review must never overwrite an existing receipt")


def test_make_receipt_binds_each_fact_to_exact_visible_source_body():
    row, _ = load_first()
    review = {
        "source_unit_id": row["source_unit_id"],
        "disposition": "verified",
        "reason": "Fact matches source.",
        "facts": ["A fact supported by the source."],
    }
    receipt = make_receipt(row, review, "2026-11-01T01:30:00+00:00", "2026-11-01T01:31:00+00:00")
    assert receipt["answer_units"][0]["exact_quote"] == row["text"]
    assert receipt["answer_units"][0]["quote_sha256"] == hashlib.sha256(row["text"].encode()).hexdigest()
    assert validate_receipt(row, receipt) == []
