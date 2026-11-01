"""Derive exact chunk witnesses for corrected appendix-family candidates."""
from __future__ import annotations

import hashlib
import json
import re
from typing import Any


def _canonical_hash(value: dict[str, Any]) -> str:
    raw = json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def derive_appendix_witness(*, chunk_id: str, question_id: str,
                            fact_revision_sha256: str,
                            appendix_rows: list[dict[str, Any]],
                            source_split_rows: list[dict[str, Any]],
                            parent_split_sha256: str,
                            appendix_corpus_sha256: str,
                            source_markdown_sha256: str,
                            source_pdf_sha256: str,
                            reviewer: str) -> tuple[dict[str, Any], dict[str, Any]]:
    """Bind an appendix candidate to its source page and uniformly admitted source group.

    This only creates the exact structural/split witness. Gold and source-block
    protection remain separate gates and must be checked by the caller.
    """
    match = re.fullmatch(r"(?P<doc>[^:]+)::(?P<family>phu_luc_[a-z0-9_]+)::(?P<tail>.+)", chunk_id)
    if not match:
        raise ValueError("appendix_chunk_identity_invalid")
    parsed = next((row for row in appendix_rows if row.get("chunk_id") == chunk_id), None)
    if not parsed or parsed.get("doc_id") != match.group("doc"):
        raise ValueError("appendix_candidate_missing_or_document_mismatch")
    page_start, page_end = parsed.get("page_start"), parsed.get("page_end")
    if (type(page_start) is not int or type(page_end) is not int or page_start < 1
            or page_end < page_start):
        raise ValueError("appendix_candidate_page_invalid")
    heading_chain = parsed.get("heading_chain")
    appendix_heading = next((item.strip() for item in (heading_chain or [])
                             if isinstance(item, str)
                             and item.casefold().startswith("phụ lục ")), None)
    if appendix_heading is None:
        raise ValueError("appendix_heading_identity_missing")

    doc_id = match.group("doc")
    family_name = appendix_heading.casefold().replace(" ", "_")
    family = f"{doc_id}::{family_name}"
    source_group_id = f"source-doc-group::{doc_id}"
    siblings = [row for row in source_split_rows
                if row.get("source_group_id") == source_group_id]
    if (not siblings or any(row.get("split") != "train"
                            or row.get("train_admitted") is not True for row in siblings)):
        raise ValueError("appendix_source_group_split_not_uniform_train")
    if not all(re.fullmatch(r"[0-9a-f]{64}", value or "") for value in (
            fact_revision_sha256, parent_split_sha256, appendix_corpus_sha256,
            source_markdown_sha256, source_pdf_sha256)):
        raise ValueError("appendix_witness_hash_invalid")
    if not isinstance(reviewer, str) or not reviewer.strip():
        raise ValueError("appendix_witness_reviewer_missing")

    component_id = f"new::{family}"
    witness = {
        "question_id": question_id,
        "fact_revision_sha256": fact_revision_sha256,
        "chunk_id": chunk_id,
        "canonical_family": family,
        "source_group_id": source_group_id,
        "component_id": component_id,
        "split": "train",
        "train_admitted": True,
        "witness_basis": "corrected_appendix_chunk_bound_to_uniform_train_source_group",
        "parent_split_sha256": parent_split_sha256,
        "source_markdown_sha256": source_markdown_sha256,
        "source_pdf_sha256": source_pdf_sha256,
        "appendix_candidate_corpus_sha256": appendix_corpus_sha256,
        "physical_page": page_start,
        "reviewer": reviewer,
    }
    witness["witness_sha256"] = _canonical_hash(witness)
    relation = {"component_id": component_id, "source_group_id": source_group_id,
                "split": "train", "revision": "corrected-appendix-source-group-r1"}
    return witness, relation
