import json
from pathlib import Path

import pytest

from tools.data import freeze_train431_handoff as module


def test_answer_passage_supports_both_reviewed_handoff_schemas():
    assert module.answer_passage({"positive": {"passage": "A"}}) == "A"
    assert module.answer_passage({"positive_passage": "B"}) == "B"
    assert module.answer_passage({"id": "q", "candidates": [{"id": "q", "passage": "C"}]}) == "C"


def test_negative_receipts_keep_duplicate_reviews_and_verdicts(tmp_path, monkeypatch):
    reviews = tmp_path / "reviews"
    reviews.mkdir()
    row = {"query_id": "q", "negative_reviews": [{"visible_sha256": "h", "verdict": "PASS_ZERO_FACT"}]}
    (reviews / "reviewer-1.jsonl").write_text(json.dumps(row) + "\n", encoding="utf-8")
    (reviews / "repair-review.jsonl").write_text(json.dumps(row) + "\n", encoding="utf-8")
    monkeypatch.setattr(module, "REVIEWS", reviews)
    assert module.negative_receipts() == {("q", "h"): ["PASS_ZERO_FACT", "PASS_ZERO_FACT"]}


def test_negative_receipt_does_not_hide_conflicting_review(tmp_path, monkeypatch):
    reviews = tmp_path / "reviews"
    reviews.mkdir()
    rows = [
        {"query_id": "q", "negative_reviews": [{"visible_sha256": "h", "verdict": "PASS_ZERO_FACT"}]},
        {"query_id": "q", "negative_reviews": [{"visible_sha256": "h", "verdict": "HOLD"}]},
    ]
    (reviews / "reviewer-1.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    (reviews / "repair-review.jsonl").write_text("", encoding="utf-8")
    monkeypatch.setattr(module, "REVIEWS", reviews)
    found = module.negative_receipts()
    assert found[("q", "h")] == ["PASS_ZERO_FACT", "HOLD"]
    assert any(v != "PASS_ZERO_FACT" for v in found[("q", "h")])
