"""Bind accepted lexical OCR proposals to exact source editions."""
from __future__ import annotations

import hashlib
import json
from collections import defaultdict
from pathlib import Path
from typing import Any


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _walk(value: Any, mapping: dict[str, set[str]], parent_doc: str | None = None) -> None:
    if isinstance(value, dict):
        doc = value.get("document") or value.get("target_doc") or parent_doc
        item_id = value.get("id") or value.get("edge_id")
        if isinstance(item_id, str) and isinstance(doc, str):
            mapping[item_id].add(doc)
        for child in value.values():
            _walk(child, mapping, doc)
    elif isinstance(value, list):
        for child in value:
            _walk(child, mapping, parent_doc)


def build_bindings(decisions_path: Path, review_items_path: Path,
                   source_edition: Path, output: Path) -> dict[str, Any]:
    if output.exists():
        raise FileExistsError(str(output))
    decisions = json.loads(decisions_path.read_text(encoding="utf-8"))
    review_items = json.loads(review_items_path.read_text(encoding="utf-8"))
    packet_docs: dict[str, set[str]] = defaultdict(set)
    _walk(review_items, packet_docs)
    groups: dict[tuple[str, str, str], dict[str, Any]] = {}
    lexical = [row for row in decisions if row.get("decision") == "agent_accepted_lexical_revision_proposal"]
    for row in lexical:
        packet_id = row.get("packet_id")
        docs = packet_docs.get(packet_id, set())
        if len(docs) != 1:
            raise ValueError(f"packet_document_not_unique:{packet_id}")
        doc = next(iter(docs))
        proposal = row.get("lexical_proposal") or {}
        wrong, corrected = proposal.get("wrong_phrase"), proposal.get("corrected_phrase")
        if not isinstance(wrong, str) or not isinstance(corrected, str):
            raise ValueError(f"proposal_invalid:{packet_id}")
        ocr_display = "".join((row.get("hunk") or {}).get("ocr_display") or [])
        tvpl_display = "".join((row.get("hunk") or {}).get("tvpl_display") or [])
        if wrong not in ocr_display or corrected not in tvpl_display:
            raise ValueError(f"display_evidence_mismatch:{packet_id}")
        key = (doc, wrong, corrected)
        group = groups.setdefault(key, {"doc_id": doc, "wrong_phrase": wrong,
            "corrected_phrase": corrected, "packet_ids": [], "evidence_verified": True,
            "reviewer": "Codex", "provenance": "Saved OCR–TVPL content-diff packets; user delegated basic lexical corrections."})
        group["packet_ids"].append(packet_id)
    for (doc, wrong, _), row in groups.items():
        candidates = list((source_edition / "documents").glob(f"{doc}*.md"))
        if len(candidates) != 1:
            raise ValueError(f"source_document_not_unique:{doc}")
        row["expected_occurrences"] = candidates[0].read_text(encoding="utf-8").count(wrong)
        if row["expected_occurrences"] < 1:
            raise ValueError(f"wrong_phrase_absent:{doc}:{wrong}")
        row["source_revision_path"] = str(candidates[0])
        row["source_revision_sha256"] = digest(candidates[0])
        row["packet_ids"] = sorted(set(row["packet_ids"]))
    rows = sorted(groups.values(), key=lambda item: (item["doc_id"], item["wrong_phrase"]))
    if {packet for row in rows for packet in row["packet_ids"]} != {row.get("packet_id") for row in lexical}:
        raise ValueError("lexical_packet_coverage_mismatch")
    output.mkdir(parents=True, exist_ok=False)
    (output / "bindings.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
    summary = {"gate": "PASS_LEXICAL_BINDINGS", "passed": True,
               "proposal_records": len(lexical),
               "proposal_packets": len({row.get("packet_id") for row in lexical}),
               "binding_groups": len(rows),
               "expected_occurrences": sum(row["expected_occurrences"] for row in rows),
               "inputs": {str(decisions_path): digest(decisions_path),
                          str(review_items_path): digest(review_items_path)},
               "train_admitted": False}
    (output / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    return summary
