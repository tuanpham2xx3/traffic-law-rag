import pytest

from tools.data import unified37_train_ready_controller as controller


def test_protected_wording_never_survives_metadata_projection():
    row = {"gold_id": "case-id", "source_chunk_id": "chunk-id", "decision": "reserved",
           "query": "protected query", "answer": "protected answer",
           "required_facts": ["protected fact"], "extra": {"query": "nested secret"},
           "relation_component_id": {"query": "malformed allowed field"}}
    assert controller.metadata_only(row) == {
        "gold_id": "case-id", "source_chunk_id": "chunk-id", "decision": "reserved"}


def test_hash_drift_fails_before_controller_artifact_write(monkeypatch):
    original = controller.load

    def changed_pin(path):
        value = original(path)
        if path == controller.BASE / "manifest.json":
            value["inputs"] = {"data/laws/unified37/v1/documents.jsonl": "0" * 64}
        return value

    monkeypatch.setattr(controller, "load", changed_pin)
    before = (controller.OUT / "manifest.json").read_bytes()
    with pytest.raises(ValueError, match="INPUT_HASH_MISMATCH"):
        controller.prepare()
    assert (controller.OUT / "manifest.json").read_bytes() == before
