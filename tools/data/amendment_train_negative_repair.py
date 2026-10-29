"""Deterministic TRAIN-family negative mining with explicit Codex review."""

from __future__ import annotations

import hashlib
import re
from collections import defaultdict
from typing import Any


SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


def sha_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def content_key(value: str) -> str:
    return " ".join(value.casefold().split())


def mine_candidates(
    queries: list[dict[str, Any]],
    pool: list[dict[str, Any]],
    split_by_chunk: dict[str, dict[str, Any]],
    anchors_by_topic: dict[str, list[str]],
) -> list[dict[str, Any]]:
    pool_by_id = {row.get("id"): row for row in pool}
    rows = []
    for query in queries:
        query_id = query.get("id")
        anchors = anchors_by_topic.get(query_id) or anchors_by_topic.get(query.get("topic")) or []
        if len(anchors) < 2:
            raise ValueError(f"fewer_than_two_anchors:{query_id}")
        seen_content: set[str] = set()
        for anchor_id in anchors:
            candidate = pool_by_id.get(anchor_id)
            if candidate is None:
                raise ValueError(f"anchor_missing:{query_id}:{anchor_id}")
            if anchor_id == query_id:
                raise ValueError(f"self_candidate:{query_id}")
            chunk_id = candidate.get("positive_chunk_id")
            split = split_by_chunk.get(chunk_id) or {}
            if split.get("split") != "train" or not split.get("canonical_family"):
                raise ValueError(f"candidate_not_train_family:{query_id}:{anchor_id}")
            passage = candidate.get("passage")
            key = content_key(passage if isinstance(passage, str) else "")
            if not key or key in seen_content:
                raise ValueError(f"candidate_content_not_distinct:{query_id}:{anchor_id}")
            seen_content.add(key)
            rows.append({
                "id": f"{query_id}::remine::{anchor_id}",
                "query_id": query_id,
                "candidate_source_query_id": anchor_id,
                "candidate_chunk_id": chunk_id,
                "candidate_family": split["canonical_family"],
                "candidate_split": "train",
                "candidate_passage": passage,
                "candidate_passage_sha256": sha_text(passage),
                "mining_kind": "deterministic_cross_topic_easy_negative",
                "train_admitted": False,
            })
    return rows


def build_review_packets(queries: list[dict[str, Any]], mined: list[dict[str, Any]], tokenizer: Any,
                         max_length: int = 384) -> list[dict[str, Any]]:
    query_by_id = {row.get("id"): row for row in queries}
    packets = []
    for candidate in mined:
        query = query_by_id[candidate["query_id"]]
        passage = candidate["candidate_passage"]
        tokenizer.no_padding()
        tokenizer.enable_truncation(max_length=max_length)
        encoded = tokenizer.encode(query["query"], passage)
        spans = [offset for sequence, offset in zip(encoded.sequence_ids, encoded.offsets)
                 if sequence == 1 and offset[1] > offset[0]]
        visible_end = max((end for _, end in spans), default=0)
        visible = passage[:visible_end]
        packets.append({
            **candidate,
            "query": query["query"],
            "required_facts": query.get("required_facts") or [],
            "fact_revision_sha256": query.get("fact_revision_sha256"),
            "pair_tokens": len(encoded.ids),
            "max_length": max_length,
            "pair_mode": "query_passage",
            "candidate_passage_visible": visible,
            "visible_char_end": visible_end,
            "visible_sha256": sha_text(visible),
        })
    return packets


def freeze_reviews(
    queries: list[dict[str, Any]],
    packets: list[dict[str, Any]],
    decisions: list[dict[str, Any]],
    *, tokenizer_sha256: str,
    expected_tokenizer_sha256: str,
) -> dict[str, Any]:
    issues: list[str] = []
    if not SHA256_RE.fullmatch(str(tokenizer_sha256)) or tokenizer_sha256 != expected_tokenizer_sha256:
        issues.append("tokenizer_hash_mismatch")
    decision_by_id = {row.get("id"): row for row in decisions}
    query_ids = {row.get("id") for row in queries}
    labels: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for packet in packets:
        decision = decision_by_id.get(packet["id"])
        if decision is None:
            issues.append(f"review_missing:{packet['id']}")
            continue
        if decision.get("reviewer") != "Codex":
            issues.append(f"reviewer_not_codex:{packet['id']}")
        if decision.get("reviewed_visible_sha256") != packet["visible_sha256"]:
            issues.append(f"reviewed_visible_hash_mismatch:{packet['id']}")
        label = decision.get("label")
        supported = decision.get("supported_fact_indices")
        if label not in {"negative", "partial", "unlabeled"}:
            issues.append(f"review_label_invalid:{packet['id']}")
            continue
        if not isinstance(supported, list) or any(not isinstance(value, int) for value in supported):
            issues.append(f"supported_fact_indices_invalid:{packet['id']}")
            continue
        if not isinstance(decision.get("reason"), str) or not decision["reason"].strip():
            issues.append(f"review_reason_missing:{packet['id']}")
        if label == "negative" and (supported or decision.get("uncertain") is not False):
            issues.append(f"negative_support_contract_invalid:{packet['id']}")
        if label == "partial" and not supported:
            issues.append(f"partial_support_missing:{packet['id']}")
        if label == "unlabeled" and decision.get("uncertain") is not True:
            issues.append(f"unlabeled_must_be_uncertain:{packet['id']}")
        labels[label].append({
            **packet,
            "label": label,
            "supported_fact_indices": supported,
            "uncertain": decision.get("uncertain"),
            "reason": decision.get("reason"),
            "verified_negative": label == "negative",
            "reviewer": "Codex",
            "review_provenance": "Codex review of exact pair384-visible passage",
            "train_admitted": False,
        })
    negative_by_query: dict[str, set[str]] = defaultdict(set)
    for row in labels["negative"]:
        negative_by_query[row["query_id"]].add(content_key(row["candidate_passage_visible"]))
    pending = sorted(query_id for query_id in query_ids if len(negative_by_query[query_id]) < 2)
    if set(decision_by_id) != {row["id"] for row in packets}:
        issues.append("decision_packet_id_set_mismatch")
    passed = not issues and not pending and bool(query_ids)
    return {
        "schema": "amendment-train-negative-repair-v1",
        "gate": "PASS_NEGATIVE_REPAIR" if passed else "STOP_NOT_MET_NEGATIVE_REPAIR",
        "passed": passed,
        "queries_total": len(query_ids),
        "queries_complete": len(query_ids) - len(pending),
        "pending_query_ids": pending,
        "negatives": labels["negative"],
        "partials": labels["partial"],
        "unlabeled": labels["unlabeled"],
        "issues": sorted(set(issues)),
        "tokenizer_sha256": tokenizer_sha256,
        "max_length": 384,
        "pair_mode": "query_passage",
        "train_admitted": 0,
    }
