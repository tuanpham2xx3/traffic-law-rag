import hashlib
import json
from pathlib import Path
import pytest

from tools.data.amendment_train_source_edition import materialize_source_edition


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def make_inputs(tmp_path: Path):
    docs = tmp_path / "docs"
    docs.mkdir()
    sources = []
    for index in range(18):
        doc_id = "ND-151-2024-PART1" if index == 0 else f"DOC-{index}"
        path = docs / f"{doc_id}.md"
        text = "đầu\nđiểm b khoản 4; điểm b, điểm đ khoản 5 Điều này.\ncuối\n" if index == 0 else f"nguồn {index}\n"
        path.write_text(text, encoding="utf-8")
        sources.append({"doc_id": doc_id, "draft_path": str(path), "draft_sha256": sha(path)})
    manifest = tmp_path / "sources.json"
    manifest.write_text(json.dumps({"sources": sources}), encoding="utf-8")
    revision = tmp_path / "nd151-revision.md"
    revision.write_text("đầu\nđiểm b khoản 4; điểm b, điểm d khoản 5 Điều này.\ncuối\n", encoding="utf-8")
    dd = tmp_path / "dd.json"
    dd.write_text(json.dumps({
        "source_path": sources[0]["draft_path"], "source_sha256": sources[0]["draft_sha256"],
        "revision_path": str(revision), "revision_sha256": sha(revision),
        "before": "điểm b khoản 4; điểm b, điểm đ khoản 5 Điều này.",
        "after": "điểm b khoản 4; điểm b, điểm d khoản 5 Điều này.",
        "exact_replacements": 1, "confirmed_choice": "d",
    }), encoding="utf-8")
    decisions = tmp_path / "decisions.json"
    rows = ([{"packet_id": f"punct-{i}", "decision": "agent_keep_original_punctuation_no_corpus_change",
              "source_modified": False, "admitted": False} for i in range(405)] +
            [{"packet_id": f"lex-{i}", "decision": "agent_accepted_lexical_revision_proposal",
              "source_modified": False, "admitted": False,
              "lexical_proposal": {"wrong_phrase": "x", "corrected_phrase": "y"}} for i in range(64)] +
            [{"packet_id": f"blocked-{i}", "decision": "agent_keep_original_block_unverified_change",
              "source_modified": False, "admitted": False} for i in range(55)] +
            [{"packet_id": f"align-{i}", "decision": "agent_keep_original_block_alignment_or_payload",
              "source_modified": False, "admitted": False} for i in range(74)])
    decisions.write_text(json.dumps(rows), encoding="utf-8")
    return manifest, dd, decisions


def test_materializes_exactly_eighteen_sources_and_one_nd151_patch(tmp_path):
    manifest, dd, decisions = make_inputs(tmp_path)
    output = tmp_path / "edition"
    report = materialize_source_edition(manifest, dd, decisions, output)
    assert report["gate"] == "PASS_SOURCE_EDITION"
    assert report["source_files"] == 18
    assert report["nd151_revision_applied"] is True
    assert report["source_files_changed"] == 1
    assert report["unexplained_deletions"] == 0
    assert report["unbound_edits"] == 0
    revised = output / "documents" / "ND-151-2024-PART1.md"
    assert "điểm d khoản 5" in revised.read_text(encoding="utf-8")


def test_blocked_items_are_quarantined_and_not_applied(tmp_path):
    manifest, dd, decisions = make_inputs(tmp_path)
    output = tmp_path / "edition"
    report = materialize_source_edition(manifest, dd, decisions, output)
    assert report["blocked_items_quarantined"] == 129
    rows = [json.loads(line) for line in (output / "source-quarantine.jsonl").read_text(encoding="utf-8").splitlines()]
    assert len(rows) == 129
    assert all(row["admitted"] is False for row in rows)


def test_unbound_lexical_proposals_are_recorded_not_silently_applied(tmp_path):
    manifest, dd, decisions = make_inputs(tmp_path)
    output = tmp_path / "edition"
    report = materialize_source_edition(manifest, dd, decisions, output)
    assert report["lexical_proposals_applied"] == 0
    assert report["lexical_proposals_pending_binding"] == 64
    rows = [json.loads(line) for line in (output / "lexical-pending.jsonl").read_text(encoding="utf-8").splitlines()]
    assert len(rows) == 64


def test_explicit_verified_unique_lexical_revision_can_be_applied(tmp_path):
    manifest, dd, decisions = make_inputs(tmp_path)
    data = json.loads(decisions.read_text(encoding="utf-8"))
    data[405].update({"doc_id": "DOC-1", "evidence_verified": True})
    data[405]["lexical_proposal"] = {"wrong_phrase": "nguồn 1", "corrected_phrase": "nguồn một"}
    decisions.write_text(json.dumps(data), encoding="utf-8")
    output = tmp_path / "edition"
    report = materialize_source_edition(manifest, dd, decisions, output)
    assert report["lexical_proposals_applied"] == 1
    assert report["source_files_changed"] == 2
    assert (output / "documents" / "DOC-1.md").read_text(encoding="utf-8") == "nguồn một\n"


def test_ambiguous_or_unverified_lexical_revision_is_quarantined(tmp_path):
    manifest, dd, decisions = make_inputs(tmp_path)
    data = json.loads(decisions.read_text(encoding="utf-8"))
    data[405].update({"doc_id": "DOC-1", "evidence_verified": True})
    data[405]["lexical_proposal"] = {"wrong_phrase": "n", "corrected_phrase": "N"}
    decisions.write_text(json.dumps(data), encoding="utf-8")
    report = materialize_source_edition(manifest, dd, decisions, tmp_path / "edition")
    assert report["gate"] == "PASS_SOURCE_EDITION"
    assert report["lexical_proposals_applied"] == 0
    assert report["lexical_proposals_pending_binding"] == 64


def test_hash_drift_fails_before_output_creation(tmp_path):
    manifest, dd, decisions = make_inputs(tmp_path)
    data = json.loads(manifest.read_text(encoding="utf-8"))
    data["sources"][1]["draft_sha256"] = "0" * 64
    manifest.write_text(json.dumps(data), encoding="utf-8")
    output = tmp_path / "edition"
    with pytest.raises(ValueError, match="source_hash_mismatch:DOC-1"):
        materialize_source_edition(manifest, dd, decisions, output)
    assert not output.exists()


def test_existing_output_is_not_overwritten(tmp_path):
    manifest, dd, decisions = make_inputs(tmp_path)
    output = tmp_path / "edition"
    output.mkdir()
    with pytest.raises(FileExistsError):
        materialize_source_edition(manifest, dd, decisions, output)


def test_verified_binding_can_apply_all_expected_occurrences(tmp_path):
    manifest, dd, decisions = make_inputs(tmp_path)
    data = json.loads(manifest.read_text(encoding="utf-8"))
    path = Path(data["sources"][1]["draft_path"])
    path.write_text("typo and typo\n", encoding="utf-8")
    data["sources"][1]["draft_sha256"] = sha(path)
    manifest.write_text(json.dumps(data), encoding="utf-8")
    bindings = tmp_path / "bindings.json"
    bindings.write_text(json.dumps([{
        "doc_id": "DOC-1", "wrong_phrase": "typo", "corrected_phrase": "fixed",
        "expected_occurrences": 2, "evidence_verified": True,
        "reviewer": "Codex", "provenance": "saved TVPL comparison",
    }]), encoding="utf-8")
    report = materialize_source_edition(
        manifest, dd, decisions, tmp_path / "edition", lexical_bindings=bindings)
    assert report["lexical_bindings_applied"] == 1
    assert report["lexical_occurrences_applied"] == 2
    assert (tmp_path / "edition/documents/DOC-1.md").read_text(encoding="utf-8") == "fixed and fixed\n"


def test_verified_binding_count_mismatch_fails_closed(tmp_path):
    manifest, dd, decisions = make_inputs(tmp_path)
    bindings = tmp_path / "bindings.json"
    bindings.write_text(json.dumps([{
        "doc_id": "DOC-1", "wrong_phrase": "nguá»“n", "corrected_phrase": "source",
        "expected_occurrences": 2, "evidence_verified": True,
        "reviewer": "Codex", "provenance": "saved TVPL comparison",
    }]), encoding="utf-8")
    with pytest.raises(ValueError, match="lexical_binding_occurrence_mismatch"):
        materialize_source_edition(
            manifest, dd, decisions, tmp_path / "edition", lexical_bindings=bindings)
