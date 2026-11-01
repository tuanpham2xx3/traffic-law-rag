"""Structural/source gate for new pilot batches; semantic review stays explicit."""
from __future__ import annotations

import re
import hashlib
from pathlib import Path


def norm(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().casefold()


def source_contains(text: str, quote: str) -> bool:
    """Ignore whitespace and explicit pagination comments, preserving legal text."""
    body = re.sub(r"<!--\s*tc_page:\s*\d+(?:\s+method:[^>]*?)?\s*-->", " ", text)
    clean = lambda value: re.sub(r"\s+", " ", value).strip()
    return clean(quote) in clean(body)


def passage_matches_source(candidate: dict, source: dict) -> bool:
    if candidate.get("passage") in (source["passage"], source.get("runtime_passage_proposed")):
        return True
    context = candidate.get("runtime_context_binding")
    if not isinstance(context, dict):
        return False
    heading = context.get("heading_quote_exact")
    path = context.get("source_mdpath", context.get("source_markdown_path"))
    expected = context.get("source_mdhash", context.get("source_markdown_sha256"))
    if not heading or not path or not expected:
        return False
    if not any(Path(m["markdown_path"]).resolve() == Path(path).resolve() and m["markdown_sha256"] == expected for m in source.get("selected37_markdown_matches", [])):
        return False
    raw = Path(path).read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected or heading not in raw.decode("utf-8"):
        return False
    return candidate["passage"] == heading + "\n" + source["runtime_passage_proposed"]


def validate_batch(questions: list[dict], pool: dict[str, dict], *, protected_families: set[str], existing_queries: set[str]) -> dict:
    if not questions or len(questions) > 25:
        raise ValueError("batch_size_outside_1_25")
    seen_ids, seen_queries = set(), {norm(q) for q in existing_queries}
    pair_count = 0
    for question in questions:
        qid, query = question.get("id"), question.get("query", "")
        if not qid or qid in seen_ids or not query.strip() or norm(query) in seen_queries:
            raise ValueError("duplicate_or_missing_question_identity")
        seen_ids.add(qid)
        seen_queries.add(norm(query))
        if type(question.get("provider_calls")) is not int or question["provider_calls"] != 0 or "Codex" not in question.get("reviewer", ""):
            raise ValueError("reviewer_provenance_invalid")
        if question.get("train_admitted") is not False:
            raise ValueError("draft_cannot_self_promote_train")
        for name in ("intent", "topic", "style"):
            if not question.get(name):
                raise ValueError("missing_question_metadata:" + name)
        facts = question.get("required_facts", [])
        candidates = question.get("candidates", [])
        by_id = {c["chunk_id"]: c for c in candidates}
        if not facts or len(by_id) != len(candidates):
            raise ValueError("missing_facts_or_duplicate_candidates")
        negatives, positives = [], []
        for candidate in candidates:
            cid = candidate["chunk_id"]
            source = pool.get(cid)
            if source is None or not source.get("selected37_exact_text_match"):
                raise ValueError("candidate_missing_exact_current_source")
            admission = source["exact_split_admission"]
            split = admission.get("split", admission.get("proposed_split"))
            if admission.get("train_admitted") is not True or split != "train":
                raise ValueError("exact_train_admission_required")
            family = source["canonical_family"]
            if family in protected_families or set(source.get("component_families", [])) & protected_families:
                raise ValueError("protected_source_component")
            if candidate.get("canonical_family") != family or candidate.get("source_content_hash") != source["source_content_hash"]:
                raise ValueError("candidate_source_identity_mismatch")
            for field in ("doc_id", "page_start", "page_end", "split_witness"):
                if candidate.get(field) != source.get(field):
                    raise ValueError("candidate_provenance_mismatch:" + field)
            if candidate.get("source_group_id") != source.get("source_group"):
                raise ValueError("candidate_provenance_mismatch:source_group_id")
            if candidate.get("exact_split_admission") is not None and candidate["exact_split_admission"] != admission:
                raise ValueError("candidate_provenance_mismatch:exact_split_admission")
            if not passage_matches_source(candidate, source):
                raise ValueError("candidate_passage_drift")
            label = candidate.get("label")
            if label == "positive":
                positives.append(candidate)
            elif label == "negative":
                if candidate.get("supported_fact_indices") != [] or not candidate.get("review_reason"):
                    raise ValueError("negative_requires_zero_fact_review")
                negatives.append(candidate)
            elif label not in ("partial", "unlabeled"):
                raise ValueError("unknown_candidate_label")
        if not positives or len({norm(c["passage"]) for c in negatives}) < 2:
            raise ValueError("positive_and_two_distinct_negatives_required")
        for fact in facts:
            if not fact.get("text") or not fact.get("source_quote") or not fact.get("supported_by"):
                raise ValueError("fact_contract_incomplete")
            if not set(fact["supported_by"]) <= set(by_id):
                raise ValueError("fact_support_id_missing")
            witnesses = [by_id[cid] for cid in fact["supported_by"] if cid in by_id]
            if not witnesses or any(c["label"] != "positive" for c in witnesses) or not any(fact["source_quote"] in c["passage"] for c in witnesses):
                raise ValueError("required_fact_quote_not_in_positive")
            if any(fact["source_quote"] in c["passage"] for c in negatives):
                raise ValueError("negative_contains_required_fact_quote")
        pair_count += len(positives) + len(negatives)
    return {"gate": "PASS_PILOT_SOURCE_LABEL_STRUCTURE", "source_supported_questions": len(questions),
        "pairs": pair_count, "train_admitted": False, "semantic_review_required": True,
        "runtime_pair384_check_required": True, "provider_calls": 0}
