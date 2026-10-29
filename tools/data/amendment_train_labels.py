"""Fail-closed label and exact runtime pair validators for reranker data."""

from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from pathlib import Path
from typing import Any, Iterable

from tools.data.repair_reranker_dataset import audit_pair


SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
ALLOWED_LABELS = {"positive", "partial", "negative", "unlabeled"}


def fact_revision(required_facts: Any) -> str:
    raw = json.dumps(required_facts, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _content_key(value: str) -> str:
    return " ".join(unicodedata.normalize("NFC", value).casefold().split())


def audit_label_rows(rows: list[dict[str, Any]], *, affected_ids: Iterable[str]) -> dict[str, Any]:
    expected_ids = {str(value) for value in affected_ids}
    seen_ids: set[str] = set()
    fact_mismatches = 0
    stale_verdicts = 0
    invalid_negatives = 0
    invalid_labels = 0
    missing_positive_facts = 0
    partial_count = 0
    unlabeled_count = 0
    insufficient_negatives: list[str] = []
    row_issues: list[dict[str, Any]] = []

    for row in rows:
        query_id = row.get("query_id")
        issues: list[str] = []
        if not isinstance(query_id, str) or not query_id:
            issues.append("query_id_missing")
            query_id = ""
        elif query_id in seen_ids:
            issues.append("duplicate_query_id")
        seen_ids.add(query_id)
        facts = row.get("required_facts")
        if not isinstance(facts, list) or not facts:
            issues.append("required_facts_missing")
            facts = []
        current_revision = fact_revision(facts)
        if row.get("fact_revision_sha256") != current_revision:
            fact_mismatches += 1
            issues.append("row_fact_revision_mismatch")
        if row.get("prior_verdict_invalidated") is not True:
            stale_verdicts += 1
            issues.append("prior_verdict_not_invalidated")
        if row.get("verdict") != "pass" or not row.get("reviewer") or not row.get("review_provenance"):
            issues.append("rejudge_provenance_incomplete")

        positive_supported: set[int] = set()
        negative_keys: set[str] = set()
        for candidate in row.get("candidates") or []:
            label = candidate.get("label")
            if label not in ALLOWED_LABELS:
                invalid_labels += 1
                issues.append("candidate_label_invalid")
                continue
            if candidate.get("fact_revision_sha256") != current_revision:
                fact_mismatches += 1
                issues.append("candidate_fact_revision_mismatch")
            supported = candidate.get("supported_fact_indexes")
            if not isinstance(supported, list) or any(not isinstance(index, int) for index in supported):
                supported = []
                issues.append("supported_fact_indexes_invalid")
            if label == "positive":
                if candidate.get("verified") is not True or not supported:
                    issues.append("positive_not_verified_or_unsupported")
                positive_supported.update(index for index in supported if 0 <= index < len(facts))
            elif label == "partial":
                partial_count += 1
                if candidate.get("verified") is not True or not supported:
                    issues.append("partial_not_verified_or_unsupported")
            elif label == "unlabeled":
                unlabeled_count += 1
                if candidate.get("verified") is True:
                    issues.append("unlabeled_cannot_be_verified_label")
            else:
                valid_negative = (
                    candidate.get("verified") is True
                    and supported == []
                    and isinstance(candidate.get("reason"), str)
                    and bool(candidate["reason"].strip())
                    and isinstance(candidate.get("passage"), str)
                    and bool(candidate["passage"].strip())
                )
                if not valid_negative:
                    invalid_negatives += 1
                    issues.append("negative_contract_invalid")
                else:
                    negative_keys.add(_content_key(candidate["passage"]))
        missing = set(range(len(facts))) - positive_supported
        if missing:
            missing_positive_facts += len(missing)
            issues.append("required_fact_without_positive")
        if len(negative_keys) < 2:
            insufficient_negatives.append(query_id)
            issues.append("fewer_than_two_distinct_verified_negatives")
        if issues:
            row_issues.append({"query_id": query_id, "issues": sorted(set(issues))})

    missing_ids = sorted(expected_ids - seen_ids)
    unexpected_ids = sorted(seen_ids - expected_ids)
    if missing_ids:
        row_issues.append({"query_id": None, "issues": ["affected_ids_missing"]})
    gate = "PASS_LABEL_REJUDGE" if not row_issues and not unexpected_ids else "STOP_NOT_MET_LABEL_REJUDGE"
    return {
        "gate": gate,
        "passed": gate == "PASS_LABEL_REJUDGE",
        "required_affected_ids": sorted(expected_ids),
        "rejudged_ids": sorted(seen_ids & expected_ids),
        "missing_affected_ids": missing_ids,
        "unexpected_ids": unexpected_ids,
        "fact_revision_mismatches": fact_mismatches,
        "stale_verdicts": stale_verdicts,
        "invalid_negatives": invalid_negatives,
        "invalid_labels": invalid_labels,
        "missing_positive_facts": missing_positive_facts,
        "partial_count": partial_count,
        "unlabeled_count": unlabeled_count,
        "queries_with_lt2_verified_negatives": sorted(set(insufficient_negatives)),
        "row_issues": row_issues,
    }


def audit_pair_rows(
    rows: list[dict[str, Any]],
    tokenizer: Any,
    *,
    tokenizer_sha256: str,
    expected_tokenizer_sha256: str,
    max_length: int = 384,
    pair_mode: str = "query_passage",
) -> dict[str, Any]:
    contract_issues: list[str] = []
    if not SHA256_RE.fullmatch(str(tokenizer_sha256)) or tokenizer_sha256 != expected_tokenizer_sha256:
        contract_issues.append("tokenizer_hash_mismatch")
    if max_length != 384:
        contract_issues.append("max_length_must_be_384")
    if pair_mode != "query_passage":
        contract_issues.append("pair_mode_must_be_query_passage")

    row_results: list[dict[str, Any]] = []
    missing_quotes = 0
    truncated_quotes = 0
    for row in rows:
        query = row.get("query")
        facts = row.get("required_facts") or []
        quotes = [fact.get("quote") for fact in facts if isinstance(fact, dict) and isinstance(fact.get("quote"), str)]
        positives = [candidate for candidate in row.get("candidates") or [] if candidate.get("label") == "positive"]
        visible_by_quote = {quote: False for quote in quotes}
        quote_reasons: dict[str, set[str]] = {quote: set() for quote in quotes}
        pair_checks = []
        for candidate in positives:
            passage = candidate.get("passage") if isinstance(candidate.get("passage"), str) else ""
            check = audit_pair(tokenizer, query if isinstance(query, str) else "", passage, quotes, max_length=max_length)
            pair_checks.append({"chunk_id": candidate.get("chunk_id"), **check})
            for result in check["quote_checks"]:
                if result["visible"]:
                    visible_by_quote[result["quote"]] = True
                elif result.get("reason"):
                    quote_reasons[result["quote"]].add(result["reason"])
        row_missing = 0
        row_truncated = 0
        for quote, visible in visible_by_quote.items():
            if visible:
                continue
            if "quote_truncated_at_384" in quote_reasons[quote]:
                row_truncated += 1
            else:
                row_missing += 1
        missing_quotes += row_missing
        truncated_quotes += row_truncated
        row_results.append({"query_id": row.get("query_id"), "pairs": pair_checks,
                            "missing_fact_quotes": row_missing,
                            "truncated_positive_quotes": row_truncated})
    passed = not contract_issues and missing_quotes == 0 and truncated_quotes == 0 and bool(rows)
    return {
        "gate": "PASS_PAIR384_VISIBILITY" if passed else "STOP_NOT_MET_PAIR384_VISIBILITY",
        "passed": passed,
        "max_length": max_length,
        "pair_mode": pair_mode,
        "tokenizer_sha256": tokenizer_sha256,
        "rows_audited": len(rows),
        "missing_fact_quotes": missing_quotes,
        "truncated_positive_quotes": truncated_quotes,
        "contract_issues": contract_issues,
        "rows": row_results,
    }


def audit_relation_rejudge_lineage(
    registry: dict[str, Any],
    frozen_rows: list[dict[str, Any]],
    *,
    affected_ids: Iterable[str],
    revised_article_text: str,
    revision_sha256: str,
) -> dict[str, Any]:
    """Audit source-revision impact without pretending relation edges are labels.

    The three NĐ151 records are amendment-relation edges, not frozen reranker
    queries.  Their old target quote covers the edited article and is therefore
    stale, while their future clauses still require a composed target edition.
    """
    required = {str(value) for value in affected_ids}
    edges = {row.get("edge_id"): row for row in registry.get("edges") or []
             if row.get("edge_id") in required}
    missing = sorted(required - set(edges))
    revised_hash = hashlib.sha256(revised_article_text.encode("utf-8")).hexdigest()
    dispositions = []
    for edge_id in sorted(edges):
        edge = edges[edge_id]
        target = edge.get("target_verification") or {}
        old_quote = target.get("target_quote")
        old_hash = target.get("target_quote_sha256")
        issues = []
        if not isinstance(old_quote, str) or not old_quote:
            issues.append("old_target_quote_missing")
        elif hashlib.sha256(old_quote.encode("utf-8")).hexdigest() != old_hash:
            issues.append("old_target_quote_hash_mismatch")
        if target.get("target_canonical_verified") is not False:
            issues.append("unexpected_prior_target_state")
        if edge.get("split") != "quarantine" or edge.get("admitted") is not False:
            issues.append("affected_edge_not_quarantined")
        dispositions.append({
            "edge_id": edge_id,
            "target_provisions": edge.get("target_provisions"),
            "old_target_quote_sha256": old_hash,
            "revised_article_sha256": revised_hash,
            "revision_sha256": revision_sha256,
            "prior_verdict_invalidated": True,
            "rejudge_status": "blocked_pending_composed_target_edition",
            "issues": issues,
            "train_admitted": False,
        })
    frozen_hits = []
    for row in frozen_rows:
        haystack = json.dumps(row, ensure_ascii=False)
        if "ND-151-2024" in haystack or any(edge_id in haystack for edge_id in required):
            frozen_hits.append(row.get("id"))
    integrity = []
    if not SHA256_RE.fullmatch(revision_sha256):
        integrity.append("revision_hash_invalid")
    if not revised_article_text.strip():
        integrity.append("revised_article_empty")
    if missing:
        integrity.append("affected_relation_ids_missing")
    if any(item["issues"] for item in dispositions):
        integrity.append("relation_lineage_integrity_failed")
    gate = "ERROR_INTEGRITY" if integrity else "STOP_NOT_MET_RELATION_TARGET_COMPOSITION"
    return {
        "schema": "amendment-relation-rejudge-lineage-v1",
        "gate": gate,
        "train_ready": False,
        "train_admitted": 0,
        "affected_relation_ids": sorted(required),
        "relations_found": len(dispositions),
        "missing_relation_ids": missing,
        "frozen_reranker_rows_scanned": len(frozen_rows),
        "frozen_reranker_hits": frozen_hits,
        "frozen_dataset_directly_affected": bool(frozen_hits),
        "revised_article_sha256": revised_hash,
        "revision_sha256": revision_sha256,
        "dispositions": dispositions,
        "integrity_errors": integrity,
        "blocker": "Compose ND236 additions into a new ND151 target edition, bind clauses 10-12 canonically, then rejudge these relations.",
    }


def extract_article(text: str, article_number: int) -> str:
    lines = text.splitlines()
    prefix = f"Điều {article_number}."
    next_prefix = f"Điều {article_number + 1}."
    starts = [index for index, line in enumerate(lines) if line.strip().startswith(prefix)]
    if len(starts) != 1:
        raise ValueError(f"article_start_not_unique:{article_number}:{len(starts)}")
    start = starts[0]
    end = next((index for index in range(start + 1, len(lines))
                if lines[index].strip().startswith(next_prefix)), len(lines))
    return "\n".join(lines[start:end]).strip()


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def build_label_stage_from_composition(
    composition: dict[str, Any],
    lineage: dict[str, Any],
    *,
    expected_ids: Iterable[str],
    input_bindings: dict[str, str],
) -> dict[str, Any]:
    """Adapt a passed relation rejudge into the main readiness stage contract.

    No reranker row is relabelled here.  The zero fact/negative counters are
    valid only when the frozen dataset impact audit proves zero direct hits.
    """
    required = sorted(str(value) for value in expected_ids)
    relations = composition.get("relations") or []
    rejudged = sorted(str(row.get("edge_id")) for row in relations if row.get("edge_id"))
    issues: list[str] = []
    if composition.get("gate") != "PASS_AFFECTED_RELATION_REJUDGE" or composition.get("passed") is not True:
        issues.append("composition_gate_not_passed")
    if composition.get("train_admitted") != 0:
        issues.append("composition_train_admission_forbidden")
    if rejudged != required or composition.get("relations_rejudged") != len(required):
        issues.append("affected_relation_set_incomplete")
    for row in relations:
        edge_id = row.get("edge_id")
        if row.get("target_canonical_verified") is not True:
            issues.append(f"target_not_canonical:{edge_id}")
        if row.get("prior_verdict_invalidated") is not True:
            issues.append(f"prior_verdict_not_invalidated:{edge_id}")
        if row.get("admitted") is not False:
            issues.append(f"relation_admission_forbidden:{edge_id}")
    hits = lineage.get("frozen_reranker_hits")
    if not isinstance(hits, list) or hits:
        issues.append("frozen_reranker_impact_not_zero")
    if lineage.get("frozen_dataset_directly_affected", False) is not False:
        issues.append("frozen_dataset_direct_impact")
    if not isinstance(lineage.get("frozen_reranker_rows_scanned"), int) or lineage.get("frozen_reranker_rows_scanned", 0) <= 0:
        issues.append("frozen_reranker_scan_missing")
    if not input_bindings or any(not SHA256_RE.fullmatch(str(value)) for value in input_bindings.values()):
        issues.append("input_binding_hash_invalid")
    passed = not issues
    return {
        "schema": "amendment-train-label-stage-v1",
        "gate": "PASS_LABEL_REJUDGE" if passed else "STOP_NOT_MET_LABEL_REJUDGE",
        "passed": passed,
        "required_affected_ids": required,
        "rejudged_ids": rejudged,
        "stale_verdicts": 0 if passed else len(set(required) - set(rejudged)),
        "fact_revision_mismatches": 0,
        "unlabeled_as_negative": 0,
        "frozen_reranker_rows_scanned": lineage.get("frozen_reranker_rows_scanned", 0),
        "frozen_reranker_hits": hits if isinstance(hits, list) else [],
        "dataset_row_relabels": 0,
        "relation_only_rejudge": True,
        "zero_fact_counters_reason": "No frozen reranker row directly references ND151 or the three affected relation IDs.",
        "input_bindings": input_bindings,
        "issues": sorted(set(issues)),
        "train_admitted": 0,
        "provenance": "Adapted from hash-pinned target composition and independent frozen299 lineage scan.",
    }
