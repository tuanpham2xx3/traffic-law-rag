"""Build a hash-pinned exact-split/protected-scope derivative for pilot5."""
from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path
from typing import Any

from tools.data.question_controller_v2_admission import admit_question


SPLIT_PATH = "reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1/source-relative-wave24-train-admission-v2/split-decisions.json"
PROTECTED_PATH = "reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1/source-relative-wave24-train-admission-v2/protected-scope-audit.json"
COMPONENT_PATH = "reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1/source-relative-wave24-train-admission-v2/component-registry.json"
GOLD_PATH = "reports/question-pool-train-v1-relation-map-v2/gold-family-mappings.json"
BLOCK_PATH = "reports/question-pool-source-coverage-risk-closure-v1/source-block-ledger.jsonl"
SPLIT_SHA256 = "b298cc29624f44037b55321c46cf6da58b17a1ad4f3926de6d324351ddcda93c"
PROTECTED_SHA256 = "fe02effdea99d381f8c96bf55cdf5685c1d93a545c16d10a43020ab5fa871bd4"
COMPONENT_SHA256 = "2d284900213124f2a63deb0ba9dcf3ca9a3042d190f75ca821bd0b3edd909cd2"
GOLD_SHA256 = "a6ff0110ac2f8a64276d6d793df08a8b99d6e9398bc65fd815ce73ebc1a58d9f"
BLOCK_SHA256 = "11c3ab6fc02d6430942daeca0d806423be22c28c527212e4c3f5f9cdea2fb06a"
APPENDIX_CORPUS_SHA256 = "f85a43c0f73c5dbedc91e76a0392362131fa9dacc24fc95351ba7b18ddf7b07d"


class PilotAdmissionError(ValueError):
    pass


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _canonical_hash(value: dict[str, Any]) -> str:
    return _sha(json.dumps(value, ensure_ascii=False, sort_keys=True,
                           separators=(",", ":")).encode("utf-8"))


def _identity_hits(node: Any, document_id: str) -> list[str]:
    identity_keys = {"doc_id", "document_id", "canonical_family", "family",
                     "source_group_id", "component_id", "source_doc_id",
                     "source_document_id", "documents", "families", "source_documents"}
    hits: list[str] = []
    if isinstance(node, dict):
        for key, value in node.items():
            if key in identity_keys:
                values = value if isinstance(value, list) else [value]
                for item in values:
                    if isinstance(item, str) and (item == document_id or item.startswith(document_id + "::")):
                        hits.append(f"{key}:{item}")
            hits.extend(_identity_hits(value, document_id))
    elif isinstance(node, list):
        for item in node:
            hits.extend(_identity_hits(item, document_id))
    return sorted(set(hits))


def build_admission_derivative(root: Path, rows: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    paths = {name: root / rel for name, rel in {
        "split": SPLIT_PATH, "protected": PROTECTED_PATH, "component": COMPONENT_PATH,
        "gold": GOLD_PATH, "block": BLOCK_PATH,
    }.items()}
    expected = {"split": SPLIT_SHA256, "protected": PROTECTED_SHA256,
                "component": COMPONENT_SHA256, "gold": GOLD_SHA256, "block": BLOCK_SHA256}
    raw = {name: path.read_bytes() for name, path in paths.items()}
    for name in raw:
        if _sha(raw[name]) != expected[name]:
            raise PilotAdmissionError(f"parent_registry_hash_mismatch:{name}")
    appendix_path = root / "reports/unified37-nd156-appendix-family-v1/candidate-corpus.jsonl"
    if _sha(appendix_path.read_bytes()) != APPENDIX_CORPUS_SHA256:
        raise PilotAdmissionError("appendix_candidate_hash_mismatch")
    source_split_rows = json.loads(raw["split"].decode("utf-8"))
    split_by_chunk = {row["chunk_id"]: row for row in source_split_rows}
    protected_audit = json.loads(raw["protected"].decode("utf-8"))
    component_docs = json.loads(raw["component"].decode("utf-8"))
    gold_mapping = json.loads(raw["gold"].decode("utf-8"))
    block_rows = [json.loads(line) for line in raw["block"].decode("utf-8").splitlines() if line.strip()]
    appendix_rows = [json.loads(line) for line in appendix_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    appendix = {row["chunk_id"]: row for row in appendix_rows}

    # Relation components are reconstructed from current exact split rows.
    relation_registry: dict[str, dict[str, Any]] = {}
    candidate_chunk_ids = {candidate.get("chunk_id") for question in rows
                           for candidate in question.get("candidates", [])}
    for split_row in source_split_rows:
        if split_row.get("chunk_id") not in candidate_chunk_ids:
            continue
        component_id = split_row.get("component_id")
        if not component_id:
            continue
        value = {"component_id": component_id,
                 "source_group_id": split_row.get("source_group_id"),
                 "split": split_row.get("split"), "revision": "pinned-split-parent-v2"}
        previous = relation_registry.get(component_id)
        if previous and (previous["source_group_id"], previous["split"]) != (value["source_group_id"], value["split"]):
            raise PilotAdmissionError(f"component_split_conflict:{component_id}")
        relation_registry[component_id] = value

    gold_text_identity = gold_mapping
    block_text_identity = block_rows
    groups_to_check = sorted({candidate.get("source_group_id", "")
                              for row in rows for candidate in row.get("candidates", [])})
    protected_registry: dict[str, dict[str, Any]] = {}
    audit_rows = protected_audit.get("per_question", [])
    for group in groups_to_check:
        if not group:
            continue
        group_audit = [row for row in audit_rows if row.get("component_id") == group]
        checks: list[str]
        basis: dict[str, Any]
        if group_audit:
            clear = all(row.get("protected_scope_clear") is True
                        and not row.get("direct_protected_family_overlap")
                        and not row.get("exact_core_body_matches")
                        for row in group_audit)
            checks = ["protected_scope_audit", "gold_family_registry", "source_block_registry"]
            basis = {"protected_audit_rows": len(group_audit),
                     "all_audit_rows_clear": clear,
                     "gold_identity_hits": _identity_hits(gold_text_identity, group.rsplit("::", 1)[-1]),
                     "source_block_identity_hits": _identity_hits(block_text_identity, group.rsplit("::", 1)[-1])}
            # The pinned protected audit is the adjudication of connected components;
            # the identity registries are still hash-pinned and checked here.
            scope_clear = clear and not basis["gold_identity_hits"] and not basis["source_block_identity_hits"]
        elif group.startswith("source-doc-group::"):
            doc_id = group.removeprefix("source-doc-group::")
            gold_hits = _identity_hits(gold_text_identity, doc_id)
            block_hits = _identity_hits(block_text_identity, doc_id)
            checks = ["gold_family_registry", "source_block_registry"]
            basis = {"source_document_id": doc_id, "gold_identity_hits": gold_hits,
                     "source_block_identity_hits": block_hits,
                     "protected_audit_exact_component_rows": 0,
                     "source_group_train_rows": sum(r.get("source_group_id") == group
                                                     and r.get("split") == "train"
                                                     and r.get("train_admitted") is True
                                                     for r in source_split_rows)}
            scope_clear = not gold_hits and not block_hits and basis["source_group_train_rows"] > 0
        else:
            checks = []
            basis = {"reason": "no_exact_protected_component_or_source_document_identity"}
            scope_clear = False
        protected_registry[group] = {
            "source_group_id": group,
            "protected_scope_clear": bool(scope_clear),
            "overlap": [] if scope_clear else basis,
            "registry_checks": checks,
            "registry_hashes": {"gold_family_registry": expected["gold"],
                                "source_block_registry": expected["block"],
                                "protected_scope_audit": expected["protected"]},
            "basis": basis,
        }

    split_index: dict[str, dict[str, Any]] = {}
    derived_witnesses: list[dict[str, Any]] = []
    for question in rows:
        for candidate in question.get("candidates", []):
            chunk_id = candidate["chunk_id"]
            witness_key = f"{question['id']}::{chunk_id}"
            source = split_by_chunk.get(chunk_id)
            if source is not None:
                witness = {"question_id": question["id"],
                           "fact_revision_sha256": question["fact_revision_sha256"],
                           "chunk_id": source["chunk_id"],
                           "canonical_family": source["canonical_family"],
                           "source_group_id": source.get("source_group_id"),
                           "component_id": source.get("component_id"),
                           "split": source.get("split"),
                           "train_admitted": source.get("train_admitted"),
                           "witness_basis": "exact_current_parent_split_row",
                           "parent_split_row_sha256": _canonical_hash(source)}
                witness["witness_sha256"] = _canonical_hash(witness)
                split_index[witness_key] = witness
                continue
            if chunk_id not in {"ND-156-2024::phu_luc_i::0135", "ND-156-2024::phu_luc_iv::0194"}:
                raise PilotAdmissionError(f"exact_split_witness_missing:{question['id']}:{chunk_id}")
            parsed = appendix[chunk_id]
            family = f"ND-156-2024::{parsed['article_path']['appendix'].casefold().replace(' ', '_')}"
            group = "source-doc-group::ND-156-2024"
            siblings = [r for r in source_split_rows if r.get("source_group_id") == group]
            if not siblings or any(r.get("split") != "train" or r.get("train_admitted") is not True for r in siblings):
                raise PilotAdmissionError("appendix_source_group_split_not_uniform_train")
            parent = {"chunk_id": chunk_id, "canonical_family": family,
                      "source_group_id": group, "component_id": f"new::{family}",
                      "split": "train", "train_admitted": True}
            witness = {"question_id": question["id"],
                       "fact_revision_sha256": question["fact_revision_sha256"],
                       **parent,
                       "witness_basis": "new_exact_chunk_bound_to_uniform_train_source_group",
                       "parent_split_sha256": expected["split"],
                       "source_markdown_sha256": "449502bfaa28031464b94c8ead26b5b9485237919a4b337ec1a761629e2524a2",
                       "source_pdf_sha256": "377af2a5f5b5adad92b782c0246fbb8beae0476afe0662c1e5083ef7ab5e49b6",
                       "parser_candidate_sha256": _sha(appendix_path.read_bytes()),
                       "physical_page": parsed["page_start"],
                       "reviewer": "Codex /root"}
            witness["witness_sha256"] = _canonical_hash(witness)
            split_index[witness_key] = witness
            relation_registry[parent["component_id"]] = {
                "component_id": parent["component_id"], "source_group_id": group,
                "split": "train", "revision": "pilot5-appendix-split-r1"}
            derived_witnesses.append(witness)

    result_rows = [admit_question(row, split_index, relation_registry, protected_registry) for row in rows]
    for row in result_rows:
        if row["gate_results"]["split_witness"] is False:
            row["blockers"] = [b for b in row["blockers"] if b != "awaiting_controller_publication"]
            row["blockers"].append("exact_split_witness_missing_or_mismatch")
        if row["gate_results"]["protected_scope"] is False:
            row["blockers"] = [b for b in row["blockers"] if b != "awaiting_controller_publication"]
            row["blockers"].append("protected_scope_unverified")
        row["blockers"] = sorted(set(row["blockers"]))
    report = {
        "schema": "question-controller-pilot5-admission-v1",
        "rows": len(result_rows),
        "exact_split_rows": len(split_index),
        "derived_appendix_witnesses": derived_witnesses,
        "protected_group_count": len(protected_registry),
        "protected_clear_group_count": sum(v["protected_scope_clear"] for v in protected_registry.values()),
        "source_registry_hashes": expected,
        "provider_calls": 0,
        "gold_test_text_opened": False,
        "train_admitted": 0,
        "status": "PILOT_PRECONTROLLER_GATE_COMPLETE",
        "limitations": ["This is a five-row pilot derivative, not a published authoritative controller.",
                        "The source Markdown editions remain unapproved; only the cited PDF pages were visually checked."]
    }
    return result_rows, {"report": report, "split_index": split_index,
                         "relation_registry": relation_registry,
                         "protected_registry": protected_registry}
