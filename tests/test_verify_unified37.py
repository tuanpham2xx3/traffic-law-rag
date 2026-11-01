import hashlib
import importlib
import json

import pytest


def api():
    assert importlib.util.find_spec("tools.eval.verify_unified37") is not None, "unified37 verifier missing"
    return importlib.import_module("tools.eval.verify_unified37")


def test_manifest_checks_actual_bytes_and_refuses_changed_file(tmp_path):
    path = tmp_path / "source.md"
    path.write_bytes(b"original")
    m = {"files": [{"path": "source.md", "sha256": hashlib.sha256(b"original").hexdigest(), "size_bytes": 8}]}
    assert api().verify_manifest(tmp_path, m) == 1
    path.write_bytes(b"changed!")
    with pytest.raises(ValueError, match="hash_mismatch"):
        api().verify_manifest(tmp_path, m)


@pytest.mark.parametrize("path", ["../outside.md", "C:/outside.md", "/outside.md"])
def test_manifest_cannot_escape_bundle(tmp_path, path):
    with pytest.raises(ValueError, match="unsafe_manifest_path"):
        api().verify_manifest(tmp_path, {"files": [{"path": path, "sha256": "0" * 64}]})


def test_quote_witness_verifies_exact_source_offsets_not_just_quote_flag(tmp_path):
    p = tmp_path / "sources/markdown/law.md"
    p.parent.mkdir(parents=True)
    raw = "Điều 1.\r\nMức thu 100 đồng."
    p.write_bytes(raw.encode())
    quote = "Mức thu 100 đồng."
    witness = {"markdown_path": "sources/markdown/law.md", "markdown_sha256": hashlib.sha256(raw.encode()).hexdigest(),
        "character_start": raw.index(quote), "character_end": len(raw), "exact_source_excerpt": quote,
        "exact_source_excerpt_sha256": hashlib.sha256(quote.encode()).hexdigest()}
    api().verify_quote_witness(tmp_path, witness)
    witness["exact_source_excerpt"] = "Mức thu 10 đồng."
    with pytest.raises(ValueError, match="quote_offset_mismatch"):
        api().verify_quote_witness(tmp_path, witness)


def test_source_relative_use_does_not_become_train_or_current_law_admission():
    summary = api().readiness(usable_units=463, blocked_units=145, unbound_relations=170)
    assert summary["source_relative_usable_units"] == 463
    assert summary["gate"] == "STOP_NOT_MET_TABLE_OR_RELATION_BINDING"
    assert summary["train_ready"] is False
    assert summary["current_law_certified"] is False


def test_receipt_pin_rejects_coordinated_change_to_unit_notes_and_rendered_statement(tmp_path):
    p = tmp_path / "review.jsonl"
    p.write_bytes(b'{"unit":"1000 dong","notes":"reviewed"}')
    expected = hashlib.sha256(p.read_bytes()).hexdigest()
    api().verify_receipt_pin(p, expected)
    p.write_bytes(b'{"unit":"1 dong","notes":"unreviewed discount"}')
    with pytest.raises(ValueError, match="reviewed_receipt_pin_mismatch"):
        api().verify_receipt_pin(p, expected)
