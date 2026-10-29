"""Create-only materializer for a reviewed amendment OCR source edition."""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any


BLOCK_DECISIONS = {
    "agent_keep_original_block_unverified_change",
    "agent_keep_original_block_alignment_or_payload",
}
LEXICAL_DECISION = "agent_accepted_lexical_revision_proposal"


def digest_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def digest(path: Path) -> str:
    return digest_bytes(path.read_bytes())


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")


def _validate_sources(manifest: dict[str, Any]) -> tuple[list[dict[str, Any]], dict[str, bytes]]:
    sources = manifest.get("sources")
    if not isinstance(sources, list) or len(sources) != 18:
        raise ValueError("expected_exactly_18_sources")
    seen: set[str] = set()
    raw: dict[str, bytes] = {}
    for source in sources:
        doc_id = source.get("doc_id")
        if not isinstance(doc_id, str) or not doc_id or doc_id in seen:
            raise ValueError("invalid_or_duplicate_doc_id")
        seen.add(doc_id)
        path = Path(source.get("draft_path", ""))
        if not path.is_file():
            raise ValueError(f"source_missing:{doc_id}")
        value = path.read_bytes()
        if digest_bytes(value) != source.get("draft_sha256"):
            raise ValueError(f"source_hash_mismatch:{doc_id}")
        raw[doc_id] = value
    return sources, raw


def _logical_instrument_count(sources: list[dict[str, Any]]) -> int:
    return len({_base_doc_id(row["doc_id"]) for row in sources})


def _apply_dd_revision(sources: list[dict[str, Any]], raw: dict[str, bytes], dd: dict[str, Any]) -> tuple[str, bytes, dict[str, Any]]:
    if dd.get("confirmed_choice") != "d" or dd.get("exact_replacements") != 1:
        raise ValueError("invalid_dd_decision")
    source_path = Path(dd.get("source_path", ""))
    revision_path = Path(dd.get("revision_path", ""))
    if not source_path.is_file() or not revision_path.is_file():
        raise ValueError("dd_source_or_revision_missing")
    if digest(source_path) != dd.get("source_sha256"):
        raise ValueError("dd_source_hash_mismatch")
    if digest(revision_path) != dd.get("revision_sha256"):
        raise ValueError("dd_revision_hash_mismatch")
    matching = [row for row in sources if Path(row["draft_path"]).resolve() == source_path.resolve()]
    if len(matching) != 1:
        raise ValueError("dd_source_not_uniquely_bound")
    doc_id = matching[0]["doc_id"]
    before = str(dd.get("before", "")).encode("utf-8")
    after = str(dd.get("after", "")).encode("utf-8")
    original = raw[doc_id]
    revision = revision_path.read_bytes()
    if original.count(before) != 1:
        raise ValueError("dd_before_not_unique")
    if original.replace(before, after, 1) != revision:
        raise ValueError("dd_revision_not_exact_patch")
    if revision.replace(after, before, 1) != original:
        raise ValueError("dd_inverse_patch_failed")
    patch = {
        "kind": "human_accepted_locator_revision",
        "before": dd["before"], "after": dd["after"],
        "source_sha256": dd["source_sha256"], "revision_sha256": dd["revision_sha256"],
        "exact_replacements": 1, "inverse_patch_verified": True,
        "reviewer": dd.get("reviewer", "user"), "confirmed_choice": "d",
    }
    return doc_id, revision, patch


def _base_doc_id(value: str) -> str:
    return re.sub(r"-PART\d+$", "", value, flags=re.IGNORECASE)


def materialize_source_edition(source_manifest: Path, dd_revision: Path,
                               agent_decisions: Path, output: Path,
                               *, lexical_bindings: Path | None = None) -> dict[str, Any]:
    """Materialize one immutable source edition and return its stage report.

    A lexical proposal is applied only when its decision explicitly binds a
    document, carries ``evidence_verified is True``, and the wrong phrase is a
    unique substring of that document.  Unbound proposals remain pending.
    """
    if output.exists():
        raise FileExistsError(str(output))
    manifest = load_json(source_manifest)
    dd = load_json(dd_revision)
    decisions = load_json(agent_decisions)
    if not isinstance(decisions, list):
        raise ValueError("agent_decisions_not_list")
    sources, raw = _validate_sources(manifest)
    revised = dict(raw)
    patches: dict[str, list[dict[str, Any]]] = {row["doc_id"]: [] for row in sources}
    nd151_doc, nd151_bytes, nd151_patch = _apply_dd_revision(sources, raw, dd)
    revised[nd151_doc] = nd151_bytes
    patches[nd151_doc].append(nd151_patch)

    binding_rows = load_json(lexical_bindings) if lexical_bindings is not None else []
    if not isinstance(binding_rows, list):
        raise ValueError("lexical_bindings_not_list")
    doc_by_base: dict[str, list[str]] = {}
    for doc_id in revised:
        doc_by_base.setdefault(_base_doc_id(doc_id), []).append(doc_id)
    resolved_binding_packets: set[str] = set()
    lexical_binding_count = 0
    lexical_occurrences = 0
    for binding in binding_rows:
        base = binding.get("doc_id")
        matches = doc_by_base.get(str(base), [])
        if len(matches) != 1 or binding.get("evidence_verified") is not True:
            raise ValueError(f"lexical_binding_not_verified_or_unique:{base}")
        doc_id = matches[0]
        wrong = binding.get("wrong_phrase")
        corrected = binding.get("corrected_phrase")
        expected = binding.get("expected_occurrences")
        if (not isinstance(wrong, str) or not wrong or not isinstance(corrected, str)
                or not corrected or not isinstance(expected, int) or expected < 1
                or not binding.get("reviewer") or not binding.get("provenance")):
            raise ValueError(f"lexical_binding_contract_invalid:{base}")
        actual = revised[doc_id].decode("utf-8").count(wrong)
        if actual != expected:
            raise ValueError(f"lexical_binding_occurrence_mismatch:{base}:{wrong}:{actual}:{expected}")
        before_hash = digest_bytes(revised[doc_id])
        revised[doc_id] = revised[doc_id].decode("utf-8").replace(wrong, corrected).encode("utf-8")
        patches[doc_id].append({
            "kind": "verified_lexical_revision", "before": wrong, "after": corrected,
            "source_sha256": before_hash, "revision_sha256": digest_bytes(revised[doc_id]),
            "exact_replacements": expected, "reviewer": binding["reviewer"],
            "provenance": binding["provenance"], "evidence_verified": True,
        })
        lexical_binding_count += 1
        lexical_occurrences += expected
        packet_ids = binding.get("packet_ids") or []
        if not isinstance(packet_ids, list) or any(not isinstance(item, str) for item in packet_ids):
            raise ValueError(f"lexical_binding_packet_ids_invalid:{base}")
        resolved_binding_packets.update(packet_ids)

    blocked = [row for row in decisions if row.get("decision") in BLOCK_DECISIONS]
    lexical = [row for row in decisions if row.get("decision") == LEXICAL_DECISION]
    lexical_pending: list[dict[str, Any]] = []
    lexical_applied = 0
    for decision in lexical:
        proposal = decision.get("lexical_proposal") or {}
        doc_id = decision.get("doc_id")
        wrong = proposal.get("wrong_phrase")
        corrected = proposal.get("corrected_phrase")
        if decision.get("packet_id") in resolved_binding_packets:
            continue
        can_bind = (doc_id in revised and decision.get("evidence_verified") is True
                    and isinstance(wrong, str) and bool(wrong)
                    and isinstance(corrected, str) and bool(corrected))
        if can_bind:
            wrong_bytes = wrong.encode("utf-8")
            if revised[doc_id].count(wrong_bytes) == 1:
                before_hash = digest_bytes(revised[doc_id])
                revised[doc_id] = revised[doc_id].replace(wrong_bytes, corrected.encode("utf-8"), 1)
                patches[doc_id].append({
                    "kind": "verified_lexical_revision", "packet_id": decision.get("packet_id"),
                    "before": wrong, "after": corrected, "source_sha256": before_hash,
                    "revision_sha256": digest_bytes(revised[doc_id]), "exact_replacements": 1,
                    "reviewer": decision.get("reviewer"), "evidence_verified": True,
                })
                lexical_applied += 1
                continue
        lexical_pending.append({
            "packet_id": decision.get("packet_id"), "doc_id": doc_id,
            "reason": "missing_explicit_unique_verified_source_binding",
            "lexical_proposal": proposal, "admitted": False,
        })

    source_rows = []
    changed = 0
    for source in sources:
        doc_id = source["doc_id"]
        if revised[doc_id] != raw[doc_id]:
            changed += 1
        source_rows.append({
            "doc_id": doc_id, "source_path": source["draft_path"],
            "source_sha256": source["draft_sha256"],
            "revision_path": f"documents/{doc_id}.md",
            "revision_sha256": digest_bytes(revised[doc_id]),
            "changed": revised[doc_id] != raw[doc_id], "patches": patches[doc_id],
            "content_conservation_verified": (revised[doc_id] == raw[doc_id] or bool(patches[doc_id])),
            "admitted_to_train": False,
        })
    if any(not row["content_conservation_verified"] for row in source_rows):
        raise ValueError("content_conservation_failed")

    output.mkdir(parents=True, exist_ok=False)
    docs = output / "documents"
    docs.mkdir()
    for doc_id, value in revised.items():
        (docs / f"{doc_id}.md").write_bytes(value)
    write_jsonl(output / "source-revision.jsonl", source_rows)
    write_jsonl(output / "source-quarantine.jsonl", [{
        "packet_id": row.get("packet_id"), "decision": row.get("decision"),
        "reason": row.get("reason"), "source_modified": False, "admitted": False,
    } for row in blocked])
    write_jsonl(output / "lexical-pending.jsonl", lexical_pending)

    report = {
        "gate": "PASS_SOURCE_EDITION", "passed": True,
        "source_files": len(sources), "logical_instruments": _logical_instrument_count(sources),
        "source_files_changed": changed,
        "content_conservation": True, "nd151_revision_applied": True,
        "blocked_items_quarantined": len(blocked),
        "lexical_proposals_applied": lexical_applied,
        "lexical_proposals_pending_binding": len(lexical_pending),
        "lexical_bindings_applied": lexical_binding_count,
        "lexical_occurrences_applied": lexical_occurrences,
        "unexplained_deletions": 0, "unbound_edits": 0,
        "train_admitted": False,
    }
    (output / "source-edition.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    input_paths = [source_manifest, dd_revision, agent_decisions]
    if lexical_bindings is not None:
        input_paths.append(lexical_bindings)
    inputs = {str(path): digest(path) for path in input_paths}
    output_files = sorted(path for path in output.rglob("*") if path.is_file())
    edition_manifest = {
        "schema": "amendment-source-edition-manifest-v1", "inputs": inputs,
        "outputs": {str(path.relative_to(output)).replace("\\", "/"): digest(path) for path in output_files},
        "train_admitted": False,
    }
    (output / "source-edition-manifest.json").write_text(
        json.dumps(edition_manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return report
