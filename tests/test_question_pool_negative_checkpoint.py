import json
import pytest
from tools.data.question_pool_coverage_execution_v3_2 import parse_json_response
from tools.data.question_pool_negative_checkpoint import persist_batch_checkpoint


def test_duplicate_key_fails_closed_and_checkpoints_ids_before_next_send(tmp_path):
    body = '{"verdicts":[{"id":"a","support":"none","support":"full"}]}'
    with pytest.raises(ValueError, match="duplicate_json_key:support"):
        parse_json_response(body)

    items = tmp_path / "items"
    results = tmp_path / "results.jsonl"
    record = {
        "request_id": "api-duplicate-key",
        "candidate_ids": ["a", "b"],
        "ok": False,
        "schema_valid": False,
        "error": "ValueError:invalid_json_response:duplicate_json_key:support",
        "decisions": [
            {"id": "a", "label": "unlabeled", "schema_valid": False},
            {"id": "b", "label": "unlabeled", "schema_valid": False},
        ],
        "train_admitted": False,
    }
    persist_batch_checkpoint(items, results, record)

    def next_send():
        rows = [json.loads(p.read_text(encoding="utf-8")) for p in items.glob("*.json")]
        assert {r["id"] for r in rows} == {"a", "b"}
        assert all(r["label"] == "unlabeled" for r in rows)
        saved = json.loads(results.read_text(encoding="utf-8").splitlines()[0])
        assert saved["candidate_ids"] == ["a", "b"]

    next_send()
