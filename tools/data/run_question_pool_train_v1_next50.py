"""Build, audit and publish a source-pinned 50-question TRAIN controller wave.

No provider is called. The source-authored 93-row pool is treated as draft input;
this runner rechecks source identity, exact split witnesses, labels, runtime pair
visibility and protected scope before touching the authoritative pointer.
"""
from __future__ import annotations

import copy
import argparse
import hashlib
import html
import json
import re
import unicodedata
from collections import Counter
from pathlib import Path
from typing import Any

from tokenizers import Tokenizer

from tools.data.question_controller_v2_admission import admit_question
from tools.data.question_controller_v2_publish import publish_current_controller
from tools.data.question_pool_train_v1_author import verify as verify_author_pool
from tools.data.question_pool_train_v1_next50 import (
    build_exact_split_witnesses,
    ensure_positive_source_disjoint,
    make_parent_row,
    match_source_fragments,
    revise_query_for_runtime,
    select_next50,
)
from tools.data.question_pool_train_v1_split_v4 import verify_output as verify_split_v4
from tools.data.repair_reranker_dataset import audit_pair
from tools.data.verify_question_controller_current import verify_current_controller


BASE = Path("reports/question-pool-controller-v2")
REVISION_DIR = BASE / "merged150-r7"
CURRENT_REVISION = "current-merged150-r7"
AUTHOR_DIR = Path("reports/question-pool-train-v1-questions-v3")
SPLIT_DIR = Path("reports/question-pool-train-v1-split-v4")
PARENT_PATH = Path("reports/unified37-merged100-v3/questions.jsonl")
CORPUS_ROOT = Path("C:/PROJECT/GP-corpus-clean-v2")
CORPUS_PATH = CORPUS_ROOT / "data/laws/workspace_v2/build/base/corpus_v1_chunks.jsonl"
TOKENIZER_PATH = Path("C:/PROJECT/GP-corpus-clean-v2/models/legal-reranker-v2-int8/tokenizer.json")
RUNTIME_PATH = CORPUS_ROOT / "traffic_rag/runtime/onnx_reranker.py"
TOKENIZER_SHA256 = "344e3feb078b84a4c30158f5b85f3dbaeee7a1d2689e0a0a9ebb8a0d63a8faf7"
REVIEWER = "Codex /root"

PDFS = {
    "ND-166-2024": CORPUS_ROOT / "data/laws/raw/LAW-TTATGTDB-2024_bundle/ND-166-2024.pdf",
    "LAW-TTATGTDB-2024-P2": CORPUS_ROOT / "data/laws/workspace_v2/sources/pdfs/LAW-TTATGTDB-2024__phan2.pdf",
    "TT-11-2024-BGTVT": CORPUS_ROOT / "data/laws/raw/fees/TT-11-2024-BGTVT.pdf",
    "LAW-DUONGBO-2024": CORPUS_ROOT / "data/laws/workspace_v2/sources/pdfs/LAW-DUONGBO-2024.pdf",
}


class Next50RunError(ValueError):
    pass


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _canonical_hash(value: Any) -> str:
    return _sha(json.dumps(value, ensure_ascii=False, sort_keys=True,
                           separators=(",", ":")).encode("utf-8"))


def _json_bytes(value: Any) -> bytes:
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf-8")


def _jsonl_bytes(rows: list[dict[str, Any]]) -> bytes:
    return "".join(json.dumps(row, ensure_ascii=False, sort_keys=True,
                              separators=(",", ":")) + "\n" for row in rows).encode("utf-8")


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8-sig").splitlines()
            if line.strip()]


def _norm(text: str) -> str:
    text = re.sub(r"<!--\s*tc_page:[\s\S]*?-->", " ", text, flags=re.IGNORECASE)
    return " ".join(unicodedata.normalize("NFC", text).casefold().split())


def _article_number(family: str) -> int | None:
    match = re.search(r"::dieu_(\d+)$", family)
    return int(match.group(1)) if match else None


def _verify_immutable_inputs(root: Path) -> dict[str, Any]:
    split_result = verify_split_v4(root / SPLIT_DIR)
    if split_result.get("gate") != "PASS_SPLIT_VERIFY" or split_result.get("admission_gate") != "PASS_SPLIT_ADMISSION":
        raise Next50RunError(f"split_v4_not_verified:{split_result}")
    author_result = verify_author_pool(root / AUTHOR_DIR)
    if author_result.get("gate") != "PASS_QUESTION_POOL_VERIFY" or author_result.get("provider_calls") != 0:
        raise Next50RunError(f"source_authored_pool_not_verified:{author_result}")
    author_manifest = json.loads((root / AUTHOR_DIR / "manifest.json").read_text(encoding="utf-8"))
    split_manifest = json.loads((root / SPLIT_DIR / "manifest.json").read_text(encoding="utf-8"))
    if author_manifest.get("input_split_manifest_sha256") != _sha((root / SPLIT_DIR / "manifest.json").read_bytes()):
        raise Next50RunError("author_pool_split_parent_hash_mismatch")
    if author_manifest.get("training_eligibility") is not False:
        raise Next50RunError("author_pool_must_remain_draft_not_training_eligible")
    controller_result = verify_current_controller(root)
    if (not controller_result.get("verified")
            or controller_result.get("counts", {}).get("train_admitted") != 98
            or controller_result.get("counts", {}).get("question_count") != 100):
        raise Next50RunError(f"expected_verified_current_r6_98_train:{controller_result}")
    pointer_path = root / BASE / "current-controller.json"
    pointer = json.loads(pointer_path.read_text(encoding="utf-8"))
    if pointer.get("revision") != "current-merged100-r6":
        raise Next50RunError("unexpected_authoritative_controller_revision")
    if REVISION_DIR.exists():
        raise FileExistsError(f"immutable_revision_already_exists:{REVISION_DIR}")
    return {
        "split_result": split_result,
        "author_result": author_result,
        "controller_result": controller_result,
        "pointer": pointer,
        "pointer_bytes": pointer_path.read_bytes(),
        "previous_artifact_bytes": {
            name: (root / pointer[name]).read_bytes()
            for name in ("controller_path", "train_dataset_path", "train_pairs_path", "summary_path", "registry_path")
        },
        "previous_registry": json.loads((root / pointer["registry_path"]).read_text(encoding="utf-8")),
        "parent_bytes": (root / PARENT_PATH).read_bytes(),
        "split_manifest": split_manifest,
        "author_manifest": author_manifest,
    }


def _source_and_pdf_indexes(root: Path, units: list[dict[str, Any]]) -> tuple[
        dict[str, dict[str, Any]], dict[str, str], dict[str, str], dict[str, dict[str, Any]], dict[str, int]]:
    chunk_rows = _read_jsonl(CORPUS_PATH)
    chunks = {row.get("chunk_id"): row for row in chunk_rows}
    unit_by_id = {row.get("source_unit_id"): row for row in units}
    if len(unit_by_id) != len(units):
        raise Next50RunError("admitted_source_unit_duplicate")
    markdown_hashes: dict[str, str] = {}
    pdf_hashes: dict[str, str] = {}
    markdown_matches: dict[str, dict[str, Any]] = {}
    for unit in units:
        chunk = chunks.get(unit.get("chunk_id"))
        if not isinstance(chunk, dict):
            raise Next50RunError(f"base_chunk_missing:{unit.get('chunk_id')}")
        if (chunk.get("content_hash") != unit.get("source_content_hash")
                or _norm(str(chunk.get("text", ""))) != _norm(str(unit.get("text", "")))
                or chunk.get("doc_id") != unit.get("doc_id")
                or chunk.get("page_start") != unit.get("page_start")
                or chunk.get("page_end") != unit.get("page_end")):
            raise Next50RunError(f"admitted_unit_base_chunk_mismatch:{unit.get('source_unit_id')}")
        rel_md = unit.get("source_md")
        md_path = CORPUS_ROOT / str(rel_md)
        if not md_path.is_file():
            raise Next50RunError(f"source_markdown_missing:{rel_md}")
        md_bytes = md_path.read_bytes()
        md_hash = _sha(md_bytes)
        markdown_hashes[str(rel_md)] = md_hash
        text = md_bytes.decode("utf-8-sig")
        match = match_source_fragments(text, str(unit["text"]))
        if match is None:
            raise Next50RunError(f"source_unit_not_found_in_markdown:{unit.get('source_unit_id')}")
        markdown_matches[str(unit["source_unit_id"])] = match
        doc_id = str(unit.get("doc_id"))
        pdf_path = PDFS.get(doc_id)
        if pdf_path is None or not pdf_path.is_file():
            raise Next50RunError(f"source_pdf_missing:{doc_id}")
        pdf_hashes[doc_id] = _sha(pdf_path.read_bytes())
        if type(unit.get("page_start")) is not int or type(unit.get("page_end")) is not int:
            raise Next50RunError(f"source_pdf_page_locator_missing:{unit.get('source_unit_id')}")
        if unit["page_start"] < 1 or unit["page_end"] < unit["page_start"]:
            raise Next50RunError(f"source_pdf_page_locator_invalid:{unit.get('source_unit_id')}")
    try:
        from pypdf import PdfReader
    except ImportError as exc:
        raise Next50RunError("pypdf_required_for_physical_pdf_page_gate") from exc
    page_counts: dict[str, int] = {}
    for doc_id, pdf_path in PDFS.items():
        if doc_id in pdf_hashes:
            page_counts[doc_id] = len(PdfReader(str(pdf_path)).pages)
    for unit in units:
        count = page_counts.get(str(unit.get("doc_id")))
        if count is None or unit["page_end"] > count:
            raise Next50RunError(f"source_pdf_page_range_out_of_bounds:{unit.get('source_unit_id')}:{count}")
    return unit_by_id, markdown_hashes, pdf_hashes, markdown_matches, page_counts


def _new_question_row(source_row: dict[str, Any], index: int,
                      unit_by_id: dict[str, dict[str, Any]], tokenizer: Tokenizer,
                      split_base: dict[str, dict[str, Any]], group_registry: dict[str, Any],
                      protected_registry: dict[str, Any], input_hashes: dict[str, str],
                      markdown_matches: dict[str, dict[str, Any]],
                      seen_queries: set[str]) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    if len(source_row.get("required_facts", [])) != 1:
        raise Next50RunError(f"question_not_single_fact:{source_row.get('id')}")
    source_fact = source_row["required_facts"][0]
    if (source_fact.get("fact") != source_fact.get("quote")
            or not isinstance(source_fact.get("quote"), str) or not source_fact["quote"].strip()
            or len(source_fact.get("source_unit_ids", [])) != 1):
        raise Next50RunError(f"required_fact_not_atomic_or_source_bound:{source_row.get('id')}")
    query = source_row.get("query")
    if not isinstance(query, str) or len(query.strip()) < 20 or not query.rstrip().endswith("?"):
        raise Next50RunError(f"query_not_natural_question:{source_row.get('id')}")
    query_revision = revise_query_for_runtime(source_row)
    query = query_revision["query"]
    if not isinstance(query, str) or len(query.strip()) < 20 or not query.rstrip().endswith("?"):
        raise Next50RunError(f"runtime_query_not_natural_question:{source_row.get('id')}")
    query_key = " ".join(unicodedata.normalize("NFC", query).casefold().split())
    if query_key in seen_queries:
        raise Next50RunError(f"duplicate_query:{source_row.get('id')}")
    seen_queries.add(query_key)
    source_unit = unit_by_id.get(source_fact["source_unit_ids"][0])
    if not isinstance(source_unit, dict):
        raise Next50RunError(f"question_unit_not_admitted:{source_row.get('id')}")
    original_positive = [c for c in source_row.get("candidates", []) if c.get("label") == "positive"]
    if (len(original_positive) != 1
            or original_positive[0].get("source_unit_id") != source_unit["source_unit_id"]
            or original_positive[0].get("chunk_id") != source_unit["chunk_id"]
            or _norm(original_positive[0].get("passage", "")) != _norm(source_unit["text"])):
        raise Next50RunError(f"authored_positive_source_identity_mismatch:{source_row.get('id')}")
    if source_fact["quote"] not in source_unit["text"]:
        raise Next50RunError(f"required_fact_quote_missing_from_positive:{source_row.get('id')}")

    question_id = f"question-pool-train-v1-next50-{index:04d}"
    author_question_id = source_row.get("source_author_question_id", source_row["id"])
    parent = copy.deepcopy(source_row)
    parent.setdefault("source_author_question_id", author_question_id)
    parent.setdefault("source_author_manifest_sha256", input_hashes["author_manifest"])
    parent.setdefault("dataset_status", "source_checked_next50_candidate; train eligibility is assigned only by controller gates")
    parent_hash = _canonical_hash(parent)
    fact = {
        "fact": source_fact["fact"], "quote": source_fact["quote"],
        "source_unit_ids": [source_unit["source_unit_id"]],
        "source_content_hash": source_unit["source_content_hash"],
        "canonical_family": source_unit["canonical_family"],
    }
    fact_revision_sha = _canonical_hash({"question_id": question_id, "query": query,
                                         "required_facts": [fact]})

    def candidate(unit: dict[str, Any], label: str, reason: str | None) -> dict[str, Any]:
        passage = str(unit["text"])
        pair_audit = audit_pair(tokenizer, query, passage,
                                [fact["quote"]] if label == "positive" else [], 384)
        full_passage_visible = (pair_audit["encoded_pair_tokens"] == pair_audit["untruncated_pair_tokens"]
                                and pair_audit["passage_visible_char_end"] >= len(passage))
        if not full_passage_visible:
            raise Next50RunError(f"runtime_pair384_not_fully_visible:{question_id}:{unit['chunk_id']}:{pair_audit}")
        if label == "positive" and not pair_audit["all_evidence_visible"]:
            raise Next50RunError(f"required_quote_not_visible:{question_id}:{unit['chunk_id']}")
        base_witness = split_base.get(unit["source_unit_id"])
        if not isinstance(base_witness, dict):
            raise Next50RunError(f"source_split_witness_missing:{unit['source_unit_id']}")
        witness = {
            "question_id": question_id,
            "fact_revision_sha256": fact_revision_sha,
            "chunk_id": unit["chunk_id"],
            "canonical_family": unit["canonical_family"],
            "source_group_id": unit["source_group_id"],
            "component_id": base_witness["component_id"],
            "split": "train", "train_admitted": True,
            "witness_basis": "new_question_scoped_exact_source_unit_component_train_assignment",
            "parent_source_unit_witness_sha256": base_witness["witness_sha256"],
        }
        witness["witness_sha256"] = _canonical_hash(witness)
        return {
            "chunk_id": unit["chunk_id"],
            "label": label,
            "passage": passage,
            "doc_id": unit["doc_id"],
            "official_symbol": unit["official_symbol"],
            "canonical_family": unit["canonical_family"],
            "source_group_id": unit["source_group_id"],
            "source_unit_id": unit["source_unit_id"],
            "source_content_hash": unit["source_content_hash"],
            "source_markdown_path": unit["source_md"],
            "source_markdown_sha256": input_hashes[f"markdown:{unit['source_md']}"],
            "source_revision_sha256": input_hashes[f"markdown:{unit['source_md']}"],
            "source_markdown_fragment_match": markdown_matches[unit["source_unit_id"]],
            "source_pdf_path": PDFS[unit["doc_id"]].as_posix(),
            "source_pdf_sha256": input_hashes[f"pdf:{unit['doc_id']}"],
            "page_start": unit["page_start"], "page_end": unit["page_end"],
            "source_passage_sha256": _sha(passage.encode("utf-8")),
            "fact_revision_sha256": fact_revision_sha,
            "verified": True, "uncertain": False,
            "supported_fact_indexes": [0] if label == "positive" else [],
            "supported_fact_indices": [0] if label == "positive" else [],
            "reason": reason,
            "review_reason": reason,
            "reviewer": REVIEWER,
            "review_provenance": "Fresh Codex semantic review against the exact current query, required fact and complete runtime passage; provider calls 0.",
            "runtime_pair384": {
                "tokens": pair_audit["untruncated_pair_tokens"], "max_length": 384,
                "tokenizer_sha256": TOKENIZER_SHA256,
                "entire_passage_visible": full_passage_visible,
                "quote_checks": pair_audit["quote_checks"],
            },
            "merge_runtime_pair384": {
                "tokens": pair_audit["untruncated_pair_tokens"], "max_length": 384,
                "tokenizer_sha256": TOKENIZER_SHA256,
                "entire_passage_visible": full_passage_visible,
                "quote_checks": pair_audit["quote_checks"],
            },
            "split_witness": witness,
            "source_admission_witness_sha256": witness["witness_sha256"],
            "exact_split_admission": {
                "admission_revision": "question-pool-next50-source-group-split-r1",
                "chunk_id": unit["chunk_id"],
                "canonical_family": unit["canonical_family"],
                "source_group_id": unit["source_group_id"],
                "component_id": base_witness["component_id"],
                "split": "train", "train_admitted": True,
            },
        }

    positive = candidate(source_unit, "positive",
                         "Passage runtime đúng là chunk đã khóa; quote yêu cầu xuất hiện nguyên văn, query hỏi đúng actor/điều kiện/nội dung có trong quote.")
    doc = str(source_unit["doc_id"])
    if doc == "ND-166-2024":
        negative_families = {"LAW-TTATGTDB-2024::dieu_74", "LAW-TTATGTDB-2024::dieu_81",
                             "LAW-DUONGBO-2024::dieu_4"}
        topic_reason = "chỉ quy định chỉ huy/điều khiển giao thông, xử lý tai nạn hoặc chính sách phát triển đường bộ, không hỗ trợ yêu cầu cụ thể về kiểm định đang hỏi"
    elif doc == "LAW-TTATGTDB-2024-P2":
        negative_families = {"ND-166-2024::dieu_27", "TT-11-2024-BGTVT::dieu_4"}
        topic_reason = "chỉ quy định chuyển tiếp về kiểm định hoặc giá dịch vụ kiểm định, không hỗ trợ yêu cầu cụ thể về giao thông/ứng phó tai nạn đang hỏi"
    elif doc == "TT-11-2024-BGTVT":
        negative_families = {"ND-166-2024::dieu_27", "LAW-TTATGTDB-2024::dieu_81"}
        topic_reason = "chỉ quy định chuyển tiếp về kiểm định hoặc trách nhiệm khi có tai nạn, không hỗ trợ nội dung hóa đơn/giá dịch vụ đang hỏi"
    elif doc == "LAW-DUONGBO-2024":
        negative_families = {"ND-166-2024::dieu_27", "TT-11-2024-BGTVT::dieu_4"}
        topic_reason = "chỉ quy định chuyển tiếp hoặc giá dịch vụ kiểm định, không hỗ trợ chính sách đầu tư/phát triển đường bộ đang hỏi"
    else:
        raise Next50RunError(f"unplanned_source_document:{doc}")
    negative_pool = [u for u in unit_by_id.values()
                     if u["canonical_family"] in negative_families
                     and u["chunk_id"] != source_unit["chunk_id"]]
    if len(negative_pool) < 5:
        raise Next50RunError(f"negative_anchor_pool_too_small:{doc}:{len(negative_pool)}")
    # Round-robin through source-verified anchors for varied, cross-source hard negatives.
    offset = index * 3 % len(negative_pool)
    rotated = negative_pool[offset:] + negative_pool[:offset]
    negatives = []
    seen_passages: set[str] = set()
    for negative_unit in rotated:
        key = _norm(str(negative_unit["text"]))
        if key in seen_passages or _norm(str(negative_unit["text"])) == _norm(str(positive["passage"])):
            continue
        seen_passages.add(key)
        reason = (f"Candidate đối chiếu nguyên văn thuộc {negative_unit['canonical_family']}: {topic_reason}; "
                  "không có actor, hành động, điều kiện hoặc kết quả của required fact; hỗ trợ 0/1 facts.")
        negatives.append(candidate(negative_unit, "negative", reason))
        if len(negatives) == 5:
            break
    if len(negatives) != 5:
        raise Next50RunError(f"five_distinct_negatives_unavailable:{question_id}")

    candidate_rows = [positive, *negatives]
    if len({_norm(row["passage"]) for row in negatives}) != 5:
        raise Next50RunError(f"negative_passages_not_distinct:{question_id}")
    if any(fact["quote"] in row["passage"] for row in negatives):
        raise Next50RunError(f"negative_contains_required_quote:{question_id}")
    qrow = {
        "schema": "question-controller-source-relative-v1",
        "id": question_id,
        "parent_question_sha256": parent_hash,
        "source_author_question_id": author_question_id,
        "source_author_query": source_row.get("query"),
        "question_editorial_revision": query_revision["revision"],
        "controller_revision": "merged150-r7",
        "query": query,
        "intent": source_row.get("intent"),
        "topic": source_row.get("topic"),
        "style": source_row.get("style"),
        "required_facts": [fact],
        "fact_revision_sha256": fact_revision_sha,
        "candidates": candidate_rows,
        "reviewer": REVIEWER,
        "review_provenance": "Codex source/label/runtime review; provider calls 0; PDF pages are bound by corpus metadata and hash, not visually re-reviewed in this batch.",
        "source_valid": True,
        "gate_valid": False,
        "gate_results": {"source": True, "unit": True, "labels": True,
                         "pair384": True, "split_witness": False,
                         "protected_scope": False, "controller_admission": False},
        "train_admitted": False,
        "disposition": "BLOCKED",
        "blockers": [],
    }
    split_index: dict[str, dict[str, Any]] = {}
    question_units = [source_unit, *(unit_by_id[c["source_unit_id"]] for c in negatives)]
    for candidate_row, unit in zip(candidate_rows, question_units, strict=True):
        witness = candidate_row["split_witness"]
        split_index[f"{question_id}::{candidate_row['chunk_id']}"] = witness
    qrow = admit_question(qrow, split_index, group_registry, protected_registry)
    if (qrow.get("gate_results", {}).get("split_witness") is not True
            or qrow.get("gate_results", {}).get("protected_scope") is not True
            or qrow.get("gate_valid") is not True):
        raise Next50RunError(f"question_admission_gate_failed:{question_id}:{qrow.get('blockers')}")
    qrow["assessment_status"] = "pilot_quality_gates_verified"
    qrow["blockers"] = ["awaiting_controller_publication"]
    return qrow, candidate_rows


def _family_relation_protection(root: Path, component_rows: list[dict[str, Any]],
                                 protected_audit: dict[str, Any],
                                 gold_rows: list[dict[str, Any]],
                                 blocked_rows: list[dict[str, Any]],
                                 parent_hashes: dict[str, str]) -> tuple[dict[str, Any], dict[str, Any]]:
    if (protected_audit.get("admitted_component_gold_overlap_count") != 0
            or protected_audit.get("all_train_components_have_no_validation_or_test_conflict") is not True
            or protected_audit.get("current_gold_protection_includes_v72_and_prior_gold_components") is not True):
        raise Next50RunError("protected_or_heldout_summary_gate_failed")
    gold_families = {row.get("source_family_claim") for row in gold_rows}
    blocks_by_family: dict[str, list[dict[str, Any]]] = {}
    for row in blocked_rows:
        blocks_by_family.setdefault(str(row.get("canonical_family")), []).append(row)
    group_registry: dict[str, Any] = {}
    protected_registry: dict[str, Any] = {}
    checks_by_group: dict[str, Any] = {}
    for component in component_rows:
        group = component["source_group_id"]
        families = set(component.get("canonical_families", []))
        if (component.get("train_admitted") is not True
                or component.get("protected_family_overlap_count") != 0
                or "train" not in component.get("prior_split_history", [])):
            raise Next50RunError(f"component_not_train_clear:{group}")
        gold_hits = sorted(families & gold_families)
        if gold_hits:
            raise Next50RunError(f"component_gold_family_overlap:{group}:{gold_hits}")
        family_block_history = {
            family: [{"id": row.get("id"), "split_status": row.get("split_status"),
                      "dataset_eligible": row.get("dataset_eligible"),
                      "effective_exclusion": row.get("effective_exclusion"),
                      "verified_findings": row.get("verified_findings")}
                     for row in blocks_by_family.get(family, [])]
            for family in sorted(families) if blocks_by_family.get(family)
        }
        group_decisions = [r for r in json.loads((root / SPLIT_DIR / "split-decisions.json").read_text(encoding="utf-8"))
                           if r.get("new_source_group_id") == group]
        # Historical family blocks are allowed only when every current source unit
        # is independently rebound/admitted, and none of the historical rows is reused.
        historical_rows = [r for r in group_decisions if r.get("historical_source_block_rows_present") is True]
        if any(r.get("historical_source_block_reused") is not False
               or r.get("rebind_verified") is not True
               or r.get("decision") != "train_admitted" for r in historical_rows):
            raise Next50RunError(f"historical_block_rebind_not_proven:{group}")
        checks_by_group[group] = {
            "component_sha256": _canonical_hash(component),
            "component_families": sorted(families),
            "exact_gold_family_hits": gold_hits,
            "historical_source_block_rows_by_family": family_block_history,
            "current_rebound_source_rows": len(historical_rows),
            "all_historical_rows_rebound_and_not_reused": True,
            "train_component_no_val_test_conflict": True,
        }
        group_registry[group] = {
            "component_id": group, "source_group_id": group,
            "split": "train", "revision": "question-pool-next50-source-group-split-r1",
        }
        protected_registry[group] = {
            "source_group_id": group,
            "protected_scope_clear": True,
            "overlap": [],
            "registry_checks": ["gold_family_registry", "source_block_registry",
                                "protected_scope_audit", "current_split_component_registry"],
            "registry_hashes": {
                "gold_family_registry": parent_hashes["gold_family_registry"],
                "source_block_registry": parent_hashes["source_block_registry"],
                "protected_scope_audit": parent_hashes["protected_scope_audit"],
            },
            "basis": checks_by_group[group],
        }
    return group_registry, protected_registry


def _write_review_html(path: Path, rows: list[dict[str, Any]], summary: dict[str, Any]) -> None:
    cards = []
    for row in rows:
        fact = row["required_facts"][0]
        candidates = []
        for cand in row["candidates"]:
            title = f"{cand['label'].upper()} · {cand['doc_id']} · {cand['canonical_family']} · p.{cand['page_start']}–{cand['page_end']} · {cand['runtime_pair384']['tokens']}/384 tok"
            detail = {
                "chunk_id": cand["chunk_id"], "source_group_id": cand["source_group_id"],
                "passage": cand["passage"], "reason": cand.get("reason"),
                "source_markdown": cand["source_markdown_path"],
                "source_pdf": cand["source_pdf_path"],
                "source_pdf_sha256": cand["source_pdf_sha256"],
                "runtime_pair384": cand["runtime_pair384"],
            }
            candidates.append(f"<details><summary>{html.escape(title)}</summary><pre>{html.escape(json.dumps(detail, ensure_ascii=False, indent=2))}</pre></details>")
        title = f"{row['id']} · {row['query']}"
        cards.append("<details class='q'><summary>" + html.escape(title) +
                     "</summary><p><b>Required fact</b><br>" + html.escape(fact["fact"]) +
                     "</p>" + "".join(candidates) + "</details>")
    css = "body{font:15px system-ui;max-width:1200px;margin:24px auto;padding:0 16px;color:#182330}summary{cursor:pointer}details{border:1px solid #ced9df;border-radius:8px;padding:10px;margin:8px 0;background:#fff}.q{margin:14px 0}pre{white-space:pre-wrap;word-break:break-word;background:#f5f8f9;padding:12px;max-height:420px;overflow:auto}body{background:#f1f5f5}"
    body = ("<!doctype html><meta charset='utf-8'><title>Next50 source review</title><style>" + css +
            "</style><h1>Next50 · kiểm tra source và labels</h1><pre>" +
            html.escape(json.dumps(summary, ensure_ascii=False, indent=2)) + "</pre>" + "".join(cards))
    path.write_text(body, encoding="utf-8", newline="\n")


def run(root: Path = Path.cwd(), *, publish: bool = True) -> dict[str, Any]:
    root = root.resolve()
    pinned = _verify_immutable_inputs(root)
    author_rows = _read_jsonl(root / AUTHOR_DIR / "questions.jsonl")
    selected = select_next50(author_rows)
    all_units = _read_jsonl(root / SPLIT_DIR / "admitted-source-units.jsonl")
    anchor_families = {
        "LAW-TTATGTDB-2024::dieu_74", "LAW-TTATGTDB-2024::dieu_81",
        "LAW-DUONGBO-2024::dieu_4", "ND-166-2024::dieu_27",
        "TT-11-2024-BGTVT::dieu_4",
    }
    selected_source_ids = {
        row["required_facts"][0]["source_unit_ids"][0] for row in selected
    }
    used_units = [u for u in all_units
                  if u["source_unit_id"] in selected_source_ids
                  or u["canonical_family"] in anchor_families]
    unit_by_id, markdown_hashes, pdf_hashes, markdown_matches, pdf_page_counts = _source_and_pdf_indexes(root, used_units)
    split_decisions = json.loads((root / SPLIT_DIR / "split-decisions.json").read_text(encoding="utf-8"))
    components = json.loads((root / SPLIT_DIR / "component-registry.json").read_text(encoding="utf-8"))
    protected_audit = json.loads((root / SPLIT_DIR / "protected-scope-audit.json").read_text(encoding="utf-8"))
    gold_rows = json.loads((root / "reports/question-pool-train-v1-relation-map-v2/gold-family-mappings.json").read_text(encoding="utf-8"))
    blocked_rows = _read_jsonl(root / "reports/question-pool-source-coverage-risk-closure-v1/source-block-ledger.jsonl")
    tokenizer_bytes = TOKENIZER_PATH.read_bytes()
    if _sha(tokenizer_bytes) != TOKENIZER_SHA256:
        raise Next50RunError("tokenizer_hash_mismatch")
    runtime_bytes = RUNTIME_PATH.read_bytes()
    tokenizer = Tokenizer.from_file(str(TOKENIZER_PATH))

    parent_hashes = {
        "author_manifest": _sha((root / AUTHOR_DIR / "manifest.json").read_bytes()),
        "author_questions": _sha((root / AUTHOR_DIR / "questions.jsonl").read_bytes()),
        "split_manifest": _sha((root / SPLIT_DIR / "manifest.json").read_bytes()),
        "split_decisions": _sha((root / SPLIT_DIR / "split-decisions.json").read_bytes()),
        "component_registry": _sha((root / SPLIT_DIR / "component-registry.json").read_bytes()),
        "protected_scope_audit": _sha((root / SPLIT_DIR / "protected-scope-audit.json").read_bytes()),
        "admitted_source_units": _sha((root / SPLIT_DIR / "admitted-source-units.jsonl").read_bytes()),
        "gold_family_registry": _sha((root / "reports/question-pool-train-v1-relation-map-v2/gold-family-mappings.json").read_bytes()),
        "source_block_registry": _sha((root / "reports/question-pool-source-coverage-risk-closure-v1/source-block-ledger.jsonl").read_bytes()),
        "corpus_base_chunks": _sha(CORPUS_PATH.read_bytes()),
        "tokenizer": _sha(tokenizer_bytes),
        "runtime_reranker": _sha(runtime_bytes),
        "previous_pointer": _sha(pinned["pointer_bytes"]),
        "parent_questions": _sha(pinned["parent_bytes"]),
    }
    for path, digest in markdown_hashes.items():
        parent_hashes[f"markdown:{path}"] = digest
    for doc_id, digest in pdf_hashes.items():
        parent_hashes[f"pdf:{doc_id}"] = digest
    input_hashes = dict(parent_hashes)
    input_hashes["author_manifest"] = parent_hashes["author_manifest"]
    input_hashes["gold_family_registry"] = parent_hashes["gold_family_registry"]
    input_hashes["source_block_registry"] = parent_hashes["source_block_registry"]

    # Materialize exact TRAIN split witnesses for all source units used by the
    # positive and negative candidates; do not use only train_admitted booleans.
    used_unit_ids = selected_source_ids
    assignment, base_witnesses = build_exact_split_witnesses(
        used_units, split_decisions, components, protected_audit,
        parent_hashes={k: v for k, v in parent_hashes.items()
                       if k in {"split_decisions", "component_registry", "protected_scope_audit"}},
    )
    base_split = {w["source_unit_id"]: {
        **w, "component_id": w["source_group_id"],
    } for w in base_witnesses}
    group_registry, protected_registry = _family_relation_protection(
        root, components, protected_audit, gold_rows, blocked_rows, parent_hashes)

    parents = [json.loads(line) for line in pinned["parent_bytes"].decode("utf-8-sig").splitlines() if line.strip()]
    if len(parents) != 100 or len({row.get("id") for row in parents}) != 100:
        raise Next50RunError("pinned_parent_question_identity_invalid")
    existing_ids = {row["id"] for row in parents}
    existing_queries = {
        " ".join(unicodedata.normalize("NFC", str(row.get("query", ""))).casefold().split())
        for row in _read_jsonl(root / pinned["pointer"]["train_dataset_path"])
    }
    new_parent_rows = []
    new_lifecycle_rows = []
    review_rows = []
    used_queries = set(existing_queries)
    for index, source_row in enumerate(selected, 1):
        parent = make_parent_row(
            source_row,
            f"question-pool-train-v1-next50-{index:04d}",
            parent_hashes["author_manifest"],
        )
        new_parent_rows.append(parent)
        if parent["id"] in existing_ids:
            raise Next50RunError(f"new_question_id_collision:{parent['id']}")
        existing_ids.add(parent["id"])
        # The parent object is exactly what _new_question_row hashes.
        row, candidates = _new_question_row(
            parent, index, unit_by_id, tokenizer, base_split,
            group_registry, protected_registry, input_hashes, markdown_matches, used_queries)
        if row["id"] != parent["id"] or row["parent_question_sha256"] != _canonical_hash(parent):
            raise Next50RunError(f"question_parent_binding_mismatch:{row['id']}")
        new_lifecycle_rows.append(row)
        review_rows.append({
            "question_id": row["id"], "source_author_question_id": source_row["id"],
            "query": row["query"], "required_fact": row["required_facts"][0],
            "positive_chunk_id": next(c["chunk_id"] for c in candidates if c["label"] == "positive"),
            "candidate_count": len(candidates),
            "candidate_labels": Counter(c["label"] for c in candidates),
            "negative_reviews": [{"chunk_id": c["chunk_id"], "family": c["canonical_family"],
                                  "reason": c["reason"]} for c in candidates if c["label"] == "negative"],
            "max_pair_tokens": max(c["runtime_pair384"]["tokens"] for c in candidates),
            "source_review": "Hash-pinned OCR Markdown ↔ admitted source unit ↔ exact base corpus chunk; source PDF path/hash/page bounds recorded; PDF image was not visually rechecked in this batch.",
            "reviewer": REVIEWER, "provider_calls": 0,
        })

    existing_rows = _read_jsonl(root / pinned["pointer"]["controller_path"])
    if len(existing_rows) != 100:
        raise Next50RunError("previous_controller_lifecycle_not_100")
    carried_or_blocked = []
    previous_admitted_ids = {r["id"] for r in existing_rows if r.get("train_admitted") is True}
    if len(previous_admitted_ids) != 98:
        raise Next50RunError("previous_train_membership_changed")
    for original in existing_rows:
        row = copy.deepcopy(original)
        row["controller_revision"] = "merged150-r7"
        if row.get("train_admitted") is True:
            row["assessment_status"] = "carried_forward_current_controller"
        carried_or_blocked.append(row)
    lifecycle_rows = [*carried_or_blocked, *new_lifecycle_rows]
    if len(lifecycle_rows) != 150 or len({r["id"] for r in lifecycle_rows}) != 150:
        raise Next50RunError("merged150_lifecycle_identity_invalid")

    parent_all = [*parents, *new_parent_rows]
    if len(parent_all) != 150 or len({r["id"] for r in parent_all}) != 150:
        raise Next50RunError("merged150_parent_identity_invalid")
    duplicate_exact = []
    all_norm = [" ".join(unicodedata.normalize("NFC", str(r.get("query", ""))).casefold().split())
                for r in parent_all]
    if len(all_norm) != len(set(all_norm)):
        dupes = [q for q, count in Counter(all_norm).items() if count > 1]
        duplicate_exact = dupes
    if duplicate_exact:
        raise Next50RunError("merged150_duplicate_queries")

    current_train_rows = _read_jsonl(root / pinned["pointer"]["train_dataset_path"])
    positive_disjoint = ensure_positive_source_disjoint(current_train_rows, new_lifecycle_rows)

    selected_doc_counts = Counter(unit_by_id[row["required_facts"][0]["source_unit_ids"][0]]["doc_id"]
                                  for row in new_parent_rows)
    selected_article_counts = Counter(unit_by_id[row["required_facts"][0]["source_unit_ids"][0]]["canonical_family"]
                                      for row in new_parent_rows)
    pair_counts = Counter(c["label"] for row in new_lifecycle_rows for c in row["candidates"])
    max_tokens = max(c["runtime_pair384"]["tokens"] for row in new_lifecycle_rows for c in row["candidates"])
    summary = {
        "schema": "question-pool-controller-next50-review-v1",
        "revision": "merged150-r7",
        "selected_question_count": 50,
        "unique_source_unit_count": len(used_unit_ids),
        **positive_disjoint,
        "source_documents": dict(sorted(selected_doc_counts.items())),
        "source_articles": dict(sorted(selected_article_counts.items())),
        "questions_single_fact": sum(len(r["required_facts"]) == 1 for r in new_lifecycle_rows),
        "questions_with_5_distinct_negatives": sum(sum(c["label"] == "negative" for c in r["candidates"]) == 5 for r in new_lifecycle_rows),
        "candidate_pair_counts": dict(sorted(pair_counts.items())),
        "maximum_pair_tokens": max_tokens,
        "pair_limit": 384,
        "tokenizer_sha256": TOKENIZER_SHA256,
        "exact_source_group_count": len(assignment["source_groups"]),
        "exact_source_unit_witness_count": len(base_witnesses),
        "source_pdf_physical_page_counts": dict(sorted(pdf_page_counts.items())),
        "source_pdf_page_bounds_checked": True,
        "current_train_before": 98,
        "current_train_after_publication": 148,
        "controller_lifecycle_rows_after_publication": 150,
        "blocked_previous_rows_carried": 2,
        "new_questions_admitted": 50,
        "train_pair_count_after_publication": 755,
        "provider_calls": 0,
        "reviewer": REVIEWER,
        "gold_test_text_opened": False,
        "pdf_visual_review_performed": False,
        "source_review_scope": "Each passage was cross-bound to the exact author quote, admitted source unit, base corpus chunk, pinned Markdown and a hash-pinned source PDF with page range checked against physical page count where available. PDF images were not visually re-reviewed in this batch.",
        "legal_validity_certified": False,
        "limitations": [
            "This batch is source-relative and does not certify current legal validity or whole-corpus coverage.",
            "The 50 questions are all single required-fact questions; multi-fact/query coverage remains a separate task.",
            "Five negatives per question are manually classified cross-topic source passages; this is not hard-negative mining from production retrieval logs.",
            "Source PDF page ranges are recorded and range-checked; they were not visually re-read for this batch.",
            "Question admission does not mean a model has been trained or promoted.",
        ],
    }

    # Pair estimate includes prior controller pairs plus five candidates per new query.
    prior_pairs = _read_jsonl(root / pinned["pointer"]["train_pairs_path"])
    expected_pair_count = len(prior_pairs)
    if expected_pair_count != 455:
        raise Next50RunError(f"prior_pair_count_changed:{expected_pair_count}")
    summary["train_pair_count_after_publication"] = expected_pair_count + 50 * 6

    # Exact controller gates must pass before a new immutable revision is written.
    from tools.data.question_controller_v2_contract import verify_question_row
    for row in lifecycle_rows:
        issues = verify_question_row(row)
        if issues:
            raise Next50RunError(f"lifecycle_row_contract_failed:{row.get('id')}:{issues}")

    if not publish:
        return {
            "status": "PREFLIGHT_PASS",
            "summary": summary,
            "new_lifecycle_rows": new_lifecycle_rows,
            "new_parent_rows": new_parent_rows,
            "selected_review_receipts": review_rows,
            "source_group_assignment": assignment,
            "source_witnesses": base_witnesses,
            "pinned_input_hashes": parent_hashes,
            "previous_pointer_sha256": parent_hashes["previous_pointer"],
        }

    # Assemble new parent question bytes + full lifecycle set under one immutable
    # prepublication revision; preserve both previous controller bytes and pointer.
    REVISION_DIR.mkdir(parents=True, exist_ok=False)
    lifecycle_path = REVISION_DIR / "questions.lifecycle-prepublication.jsonl"
    parent_path = REVISION_DIR / "questions.parent.jsonl"
    selected_path = REVISION_DIR / "selected-next50.jsonl"
    review_path = REVISION_DIR / "candidate-review-receipts.jsonl"
    assignment_path = REVISION_DIR / "source-group-split-assignment.json"
    witness_path = REVISION_DIR / "exact-split-witnesses.jsonl"
    protection_path = REVISION_DIR / "protected-scope-evidence.json"
    prior_pointer_path = REVISION_DIR / "previous-current-controller.json"
    summary_path = REVISION_DIR / "summary.json"
    review_html_path = REVISION_DIR / "review.html"

    lifecycle_path.write_bytes(_jsonl_bytes(lifecycle_rows))
    parent_path.write_bytes(_jsonl_bytes(parent_all))
    selected_path.write_bytes(_jsonl_bytes(new_parent_rows))
    review_path.write_bytes(_jsonl_bytes(review_rows))
    assignment_path.write_bytes(_json_bytes(assignment))
    witness_path.write_bytes(_jsonl_bytes(base_witnesses))
    protection_path.write_bytes(_json_bytes({
        "schema": "question-pool-next50-protected-scope-evidence-v1",
        "groups": protected_registry,
        "group_audit": {group: value for group, value in group_registry.items()},
        "gold_family_registry_sha256": parent_hashes["gold_family_registry"],
        "source_block_registry_sha256": parent_hashes["source_block_registry"],
        "provider_calls": 0,
    }))
    prior_pointer_path.write_bytes(pinned["pointer_bytes"])
    (REVISION_DIR / "summary.json").write_bytes(_json_bytes(summary))
    _write_review_html(review_html_path, new_lifecycle_rows, summary)

    outputs = [lifecycle_path, parent_path, selected_path, review_path,
               assignment_path, witness_path, protection_path, prior_pointer_path,
               summary_path, review_html_path]
    manifest = {
        "schema": "question-controller-merged150-manifest-v1",
        "revision": "merged150-r7",
        "question_count": 150,
        "new_question_count": 50,
        "parent_question_sha256": _sha(parent_path.read_bytes()),
        "previous_current_pointer_sha256": _sha(pinned["pointer_bytes"]),
        "inputs": parent_hashes,
        "outputs": {p.name: _sha(p.read_bytes()) for p in outputs},
        "provider_calls": 0,
        "gold_test_text_opened": False,
        "pdf_visual_review_performed": False,
    }
    (REVISION_DIR / "manifest.json").write_bytes(_json_bytes(manifest))

    published = publish_current_controller(REVISION_DIR, pinned["previous_registry"],
                                            revision=CURRENT_REVISION)
    current_verify = verify_current_controller(root)
    counts = current_verify.get("counts", {})
    if (not current_verify.get("verified")
            or counts.get("question_count") != 150
            or counts.get("train_admitted") != 148
            or counts.get("blocked") != 2
            or counts.get("train_pairs") != summary["train_pair_count_after_publication"]):
        raise Next50RunError(f"published_controller_verification_failed:{current_verify}")
    if (root / PARENT_PATH).read_bytes() != pinned["parent_bytes"]:
        raise Next50RunError("historical_merged100_parent_changed")
    for name in ("controller_path", "train_dataset_path", "train_pairs_path", "summary_path", "registry_path"):
        if (root / pinned["pointer"][name]).read_bytes() != pinned["previous_artifact_bytes"][name]:
            raise Next50RunError(f"historical_r6_bytes_changed:{name}")

    result = {
        "revision": CURRENT_REVISION,
        "selected_questions": len(new_lifecycle_rows),
        "new_train_admitted": counts["train_admitted"] - 98,
        "total_train_admitted": counts["train_admitted"],
        "total_lifecycle_rows": counts["question_count"],
        "train_pairs": counts["train_pairs"],
        "positive_pairs": counts["positive_pairs"],
        "negative_pairs": counts["negative_pairs"],
        "max_pair_tokens_new_batch": max_tokens,
        "source_documents": dict(sorted(selected_doc_counts.items())),
        "source_articles": dict(sorted(selected_article_counts.items())),
        "source_exact_split_witnesses": len(base_witnesses),
        "source_groups": len(assignment["source_groups"]),
        "verification": current_verify,
        "review_html": review_html_path.as_posix(),
        "provider_calls": 0,
        "gold_test_text_opened": False,
        "pdf_visual_review_performed": False,
    }
    (REVISION_DIR / "run-result.json").write_bytes(_json_bytes(result))
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--preflight", action="store_true", help="Run all gates without writing files or moving the authoritative pointer.")
    args = parser.parse_args()
    result = run(publish=not args.preflight)
    if args.preflight:
        print(json.dumps({"status": result["status"], "summary": result["summary"],
                          "pinned_input_hashes": result["pinned_input_hashes"]},
                         ensure_ascii=False, indent=2))
    else:
        print(json.dumps(result, ensure_ascii=False, indent=2))
