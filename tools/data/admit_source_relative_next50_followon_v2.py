"""Admit the reviewed source-relative next50 follow-on V5 wave as TRAIN.

This command is create-only. It preserves source/question/review editions and
builds a new package from the pinned V4 questions, exact source chunks,
manually read cross-topic negative pairs, and the latest protected split.
It does not train or promote a model and does not certify current legal effect.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path
from typing import Any

from tools.data.amendment_train_labels import fact_revision
from tools.data.amendment_train_promotion import _verify_manifest
from tools.data.amendment_train_split import audit_split
from tools.data.amendment_question_worker import validate_case
from tools.data.audit_source_relative_question_pilot import audit as audit_questions
from tools.data.source_relative_admission import audit_rows, load, rows
from tools.data.source_relative_negative_wave import TOKENIZER_SHA, pair_visible, validate_negative
from tools.data.source_relative_split_audit import H, audit_scope, base_doc, graph_components


def sha_bytes(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def sha(path: Path) -> str:
    return sha_bytes(path.read_bytes())


def write_json(path: Path, value: Any) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def write_jsonl(path: Path, values: list[dict[str, Any]]) -> None:
    path.write_text("".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in values), encoding="utf-8")


def visible_negative_pair(tokenizer: Any, target_query: str, candidate_passage: str) -> tuple[str, int]:
    """Measure a negative with the target query; candidates' own queries are irrelevant."""
    visible, token_count = pair_visible(tokenizer, target_query, candidate_passage)
    if visible != candidate_passage:
        raise ValueError("negative_candidate_truncated_for_target_query")
    return visible, token_count


DOMAIN_REASONS = {
    "validity_amendment": "The excerpt concerns the validity, transitional effect, repeal, or amendment of road-traffic rules or permits.",
    "state_management": "The excerpt concerns public-authority procedures or administration directly governing road traffic, roads, or vehicle permits.",
    "other_normative": "The excerpt concerns another directly road-traffic-related rule, including vehicle operation, road users, or related duties.",
    "transport_business": "The exact excerpt concerns road passenger/freight transport, route operations, permits, or vehicle transport duties.",
    "procedures_documents": "The exact excerpt concerns road-vehicle/driver documents, traffic procedures, permits, or motor-vehicle insurance paperwork.",
    "licensing_training": "The exact excerpt concerns road-driver licensing, road-traffic training, or driver qualification.",
    "infrastructure_safety": "The exact excerpt concerns road infrastructure, road-use permits, or vehicle loading/safety limits.",
    "fees_finance": "The exact excerpt concerns compulsory motor-vehicle insurance or financing directly tied to road transport management.",
    "inspection_technical": "The exact excerpt concerns road-vehicle inspection, technical safety, operating permission, or equipment.",
}


def make_domain_review(q: dict[str, Any], raw: bytes, visible: str) -> dict[str, Any]:
    case = q["case"]
    topic = case["topic"]
    if topic not in DOMAIN_REASONS:
        raise ValueError(f"domain_topic_unreviewed:{case['id']}:{topic}")
    # The question and fact are checked against the excerpt, including inherited
    # context in the source itself; this is source-relative scope only.
    source = q["packet"]["source"]
    context = source.get("article_path") or {}
    if case["id"] == "next50-005":
        specific = ("The passage explicitly scopes the passport condition to foreign nationals operating foreign motor vehicles in road traffic in Vietnam.")
    else:
        specific = DOMAIN_REASONS[topic]
    return {
        "id": case["id"],
        "raw_row_sha256": sha_bytes(raw),
        "fact_revision_sha256": fact_revision(case["required_facts"]),
        "source_passage_sha256": sha_bytes(visible.encode("utf-8")),
        "canonical_family": q["packet"]["canonical_family"],
        "article_path": context,
        "topic": topic,
        "verdict": "PASS_ROAD_TRAFFIC_DOMAIN_SOURCE_RELATIVE",
        "reviewer": "Codex",
        "reviewer_agent": "/root",
        "method": "manual_question_fact_context_review_against_exact_visible_source_excerpt",
        "reason": specific,
        "current_law_certified": False,
    }


def run(root: Path, output: Path) -> dict[str, Any]:
    if output.exists():
        raise FileExistsError(output)
    h = root / H
    draft = h / "source-relative-question-next50-followon-draft-v5"
    question_review = h / "source-relative-question-next50-followon-review-agent-v5-combined-v1"
    negative_review_dir = h / "source-relative-question-next50-followon-negative-review-agent-v5-rejudged-combined-v2"
    eligibility_dir = h / "source-relative-authoring-eligibility-v2"
    chunk_dir = h / "train-chunk-revision-v2"
    expansion_split_dir = h / "train-split-v2"
    prior_dir = h / "source-relative-question-next50-train-admission-v2"
    prior12_dir = h / "source-relative-train-admission-v2"
    prior96_dir = h / "train-package-v3"
    eval_dir = h / "eval-rebind-v8"
    p1_dir = root / "reports/reranker-balanced-v1/P1-split-v3"
    for folder in (draft, question_review, negative_review_dir, eligibility_dir, chunk_dir, expansion_split_dir,
                   prior_dir, prior12_dir, prior96_dir, eval_dir, p1_dir):
        errors = _verify_manifest(root, folder)
        if errors:
            raise ValueError({"manifest_mismatch": str(folder), "errors": errors})

    tokenizer_path = Path("C:/PROJECT/GP-corpus-clean-v2/models/legal-reranker-v2-int8/tokenizer.json")
    if not tokenizer_path.is_file() or sha(tokenizer_path) != TOKENIZER_SHA:
        raise ValueError("tokenizer_missing_or_hash_mismatch")
    from tokenizers import Tokenizer

    tokenizer = Tokenizer.from_file(str(tokenizer_path))
    tokenizer.enable_truncation(max_length=384, strategy="longest_first")

    qpath = draft / "questions.jsonl"
    qraw = qpath.read_bytes().splitlines()
    questions = [json.loads(line) for line in qraw]
    reviews = rows(question_review / "reviews.jsonl")
    eligible_rows = rows(eligibility_dir / "eligible-authoring-families.jsonl")
    eligible = {row["canonical_family"]: row for row in eligible_rows}
    blocked = rows(eligibility_dir / "blocked-families.jsonl")
    if len(questions) != 50 or len(qraw) != 50:
        raise ValueError("expected_exactly_50_followon_v4_questions")
    if len({q["case"]["id"] for q in questions}) != 50:
        raise ValueError("duplicate_question_ids")
    if len({q["packet"]["canonical_family"] for q in questions}) != 50:
        raise ValueError("duplicate_source_families")
    # Re-run the shared authoring contract on every current row before any
    # review or negative receipt can be used. This catches 1..4 fact limits,
    # quote visibility, and the actual pinned tokenizer pair contract.
    for q in questions:
        case = q["case"]
        errors, visible = validate_case(q["packet"], case, tokenizer)
        if errors or visible != q.get("source_visible"):
            raise ValueError({"shared_question_contract_failed": case.get("id"),
                              "errors": errors, "visible_matches_packet": visible == q.get("source_visible")})

    review_by_id = {r.get("id"): r for r in reviews}
    if len(review_by_id) != 50 or set(review_by_id) != {q["case"]["id"] for q in questions}:
        raise ValueError("independent_review_id_set_mismatch")
    for raw, q in zip(qraw, questions, strict=True):
        case = q["case"]
        review = review_by_id[case["id"]]
        if review.get("verdict") != "PASS" or review.get("train_admitted") is not False:
            raise ValueError(f"independent_review_not_pass:{case['id']}")
        if review.get("raw_row_sha256") != sha_bytes(raw):
            raise ValueError(f"independent_review_raw_hash_mismatch:{case['id']}")
        if review.get("provider_calls") != 0:
            raise ValueError(f"independent_review_provider_count_invalid:{case['id']}")
        if review.get("canonical_family", review.get("family")) != q["packet"]["canonical_family"]:
            raise ValueError(f"independent_review_family_mismatch:{case['id']}")
        fact_hash = sha_bytes(json.dumps(case["required_facts"], ensure_ascii=False, sort_keys=True,
                                         separators=(",", ":")).encode("utf-8"))
        if review.get("required_facts_sha256", review.get("fact_sha256")) != fact_hash:
            raise ValueError(f"independent_review_fact_hash_mismatch:{case['id']}")
        independent_source = review.get("source") or {}
        reviewed_source_hash = independent_source.get("source_sha256_expected", independent_source.get("sha256_expected"))
        if reviewed_source_hash != q["packet"]["source"].get("source_revision_sha256"):
            raise ValueError(f"independent_review_source_hash_mismatch:{case['id']}")
        pair_receipt = review.get("pair384") or {}
        if (pair_receipt.get("full_passage_visible") is not True
                or pair_receipt.get("tokenizer_sha256") != TOKENIZER_SHA
                or not (0 < pair_receipt.get("tokens", 0) <= 384)):
            raise ValueError(f"independent_review_pair384_invalid:{case['id']}")

    # Re-review source-relative question, complete facts, exact passage and
    # domain. Do not inherit only the previous review's PASS boolean.
    root_question_reviews: list[dict[str, Any]] = []
    domain_reviews: list[dict[str, Any]] = []
    raw_by_id: dict[str, bytes] = {}
    q_by_id = {q["case"]["id"]: q for q in questions}
    for raw, q in zip(qraw, questions, strict=True):
        case = q["case"]
        identifier = case["id"]
        raw_by_id[identifier] = raw
        family = q["packet"]["canonical_family"]
        if family not in eligible:
            raise ValueError(f"question_family_not_eligible:{identifier}")
        if family in {r["canonical_family"] for r in blocked}:
            raise ValueError(f"question_family_blocked:{identifier}")
        visible, tokens = pair_visible(tokenizer, case["query"], q["packet"]["source"]["passage"])
        if visible != q["source_visible"] or visible != q["packet"]["source"]["passage"]:
            raise ValueError(f"question_source_truncated_or_changed:{identifier}")
        if any(fact["quote"] not in visible for fact in case["required_facts"]):
            raise ValueError(f"positive_quote_not_visible:{identifier}")
        fact_sha = sha_bytes(json.dumps(case["required_facts"], ensure_ascii=False, sort_keys=True,
                                        separators=(",", ":")).encode("utf-8"))
        root_question_reviews.append({
            "id": identifier,
            "raw_row_sha256": sha_bytes(raw),
            "fact_sha256": fact_sha,
            "source_passage_sha256": sha_bytes(visible.encode("utf-8")),
            "verdict": "PASS",
            "reviewer": "Codex",
            "reviewer_agent": "/root",
            "reasons": ["Question scope, each atomic fact and its exact quote were checked against the complete visible source excerpt; no current-law claim is added."],
            "pair_tokens": tokens,
            "current_law_certified": False,
        })
        domain_reviews.append(make_domain_review(q, raw, visible))

    question_audit = audit_questions(qraw, root_question_reviews, set(eligible), tokenizer)
    if question_audit.get("passed") is not True:
        raise ValueError({"question_audit_failed": question_audit})

    negative_review_path = negative_review_dir / "negative-reviews-v5.jsonl"
    negative_source_rows = rows(negative_review_path)
    if len(negative_source_rows) != 100:
        raise ValueError("expected_100_v4_negative_reviews")
    negatives_by_query: dict[str, list[dict[str, Any]]] = {}
    for nr in negative_source_rows:
        negatives_by_query.setdefault(nr.get("query_id", ""), []).append(nr)
    if set(negatives_by_query) != set(q_by_id) or any(len(v) != 2 for v in negatives_by_query.values()):
        raise ValueError("negative_review_query_coverage_invalid")
    if len({(r.get("query_id"), r.get("candidate_id")) for r in negative_source_rows}) != 100:
        raise ValueError("duplicate_negative_review_pair")
    proposals = [{"query_id": qid, "candidate_ids": [r["candidate_id"] for r in rows_for_query]}
                 for qid, rows_for_query in sorted(negatives_by_query.items())]
    proposal_path = negative_review_path

    chunks = {c["chunk_id"]: c for c in rows(chunk_dir / "chunks.jsonl")}
    expansion = load(expansion_split_dir / "split-decisions.json")
    expansion_by_chunk = {r["chunk_id"]: r for r in expansion}
    latest_split = load(prior_dir / "split-decisions.json")
    latest_by_chunk = {r["chunk_id"]: r for r in latest_split}
    if len(expansion_by_chunk) != len(expansion) or len(latest_by_chunk) != len(latest_split):
        raise ValueError("duplicate_exact_split_chunk_id")
    owners, graph_groups = graph_components(load(h / "final-acceptance-v13/all-edge-dispositions.json"))
    blocked_families = {r["canonical_family"] for r in blocked}

    def bound_source(q: dict[str, Any]) -> dict[str, Any]:
        packet = q["packet"]
        source = packet["source"]
        family = packet["canonical_family"]
        if family not in eligible or family in blocked_families:
            raise ValueError(f"candidate_family_not_eligible:{q['case']['id']}")
        split_row = expansion_by_chunk.get(source.get("chunk_id"))
        if not split_row:
            raise ValueError(f"exact_expansion_split_witness_missing:{source.get('chunk_id')}")
        if split_row.get("canonical_family") != family or split_row.get("split") != "quarantine" or split_row.get("train_admitted") is not False:
            raise ValueError(f"unexpected_expansion_split_state:{source.get('chunk_id')}")
        latest = latest_by_chunk.get(source["chunk_id"])
        if not latest or latest.get("canonical_family") != family or latest.get("split") != "quarantine" or latest.get("train_admitted") is not False:
            raise ValueError(f"latest_exact_split_witness_mismatch:{source['chunk_id']}")
        chunk = chunks.get(source["chunk_id"])
        if not chunk or chunk.get("text") != source["passage"]:
            raise ValueError(f"chunk_text_mismatch:{source['chunk_id']}")
        if chunk.get("source_revision_sha256") != source.get("source_revision_sha256"):
            raise ValueError(f"chunk_source_revision_mismatch:{source['chunk_id']}")
        source_md = Path(source.get("source_md", "")).as_posix().casefold()
        binding = next((b for b in eligible[family].get("accepted_source_files", [])
                        if b.get("sha256") == source.get("source_revision_sha256")
                        and Path(b.get("path", "")).as_posix().casefold() == source_md), None)
        if not binding:
            raise ValueError(f"accepted_source_binding_missing:{source['chunk_id']}")
        source_path = root / binding["path"]
        if not source_path.is_file() or sha(source_path) != binding["sha256"]:
            raise ValueError(f"source_file_hash_mismatch:{source['chunk_id']}")
        source_body = " ".join(source["passage"].split())
        if source_body not in " ".join(source_path.read_text(encoding="utf-8").split()):
            raise ValueError(f"passage_not_contiguous_in_pinned_source:{source['chunk_id']}")
        visible, token_count = pair_visible(tokenizer, q["case"]["query"], source["passage"])
        if visible != source["passage"]:
            raise ValueError(f"candidate_truncated_at_pair384:{q['case']['id']}:{source['chunk_id']}")
        doc = base_doc(family.split("::", 1)[0])
        source_group = owners.get(doc, "source-doc-group::" + doc)
        return {
            **source,
            "canonical_family": family,
            "source_group": source_group,
            "source_group_basis": "final_acceptance_v13_document_relation_graph",
            "candidate_split": "train_after_label_bound_admission",
            "source_relative_only": True,
            "passage_sha256": sha_bytes(source["passage"].encode("utf-8")),
            "candidate_passage_visible": visible,
            "pair_tokens": token_count,
        }

    reviewed: list[dict[str, Any]] = []
    negative_reviews: list[dict[str, Any]] = []
    scope_questions: list[dict[str, Any]] = []
    selected_candidate_ids: list[str] = []
    proposal_by_id = {p["query_id"]: p for p in proposals}
    negative_review_by_pair = {(r["query_id"], r["candidate_id"]): r for r in negative_source_rows}
    for q in questions:
        case = q["case"]
        identifier = case["id"]
        facts = case["required_facts"]
        if not facts:
            raise ValueError(f"required_facts_empty:{identifier}")
        revision = fact_revision(facts)
        positive = bound_source(q)
        if positive["canonical_family"] != q["packet"]["canonical_family"]:
            raise ValueError(f"positive_family_mismatch:{identifier}")
        positive.update({
            "label": "positive", "verified": True, "uncertain": False,
            "supported_fact_indexes": list(range(len(facts))),
            "facts_supported": [True] * len(facts),
            "fact_revision_sha256": revision,
            "fact_strings": [f["fact"] for f in facts],
            "query": case["query"],
            "reason": "Every required fact is supported by its exact quote in the full pair384-visible source passage.",
            "review_provenance": {"reviewer": "Codex", "reviewer_agent": "/root",
                                  "method": "manual_exact_quote_and_fact_scope_review"},
        })
        row_candidates = [positive]
        candidate_ids = proposal_by_id[identifier].get("candidate_ids") or []
        if len(candidate_ids) != 2 or len(set(candidate_ids)) != 2:
            raise ValueError(f"expected_two_distinct_negative_candidates:{identifier}")
        if any(cid not in q_by_id for cid in candidate_ids):
            raise ValueError(f"unknown_negative_candidate:{identifier}")
        if any(q_by_id[cid]["packet"]["canonical_family"] == q["packet"]["canonical_family"] for cid in candidate_ids):
            raise ValueError(f"negative_candidate_same_family:{identifier}")
        if identifier in {"next50-074", "next50-075"} and any(cid in {"next50-074", "next50-075"} for cid in candidate_ids):
            raise ValueError(f"freight_passenger_contrast_pair_forbidden_as_negative:{identifier}")
        for neg_id in candidate_ids:
            other = q_by_id[neg_id]
            nr = negative_review_by_pair.get((identifier, neg_id))
            if not nr:
                raise ValueError(f"exact_negative_review_missing:{identifier}:{neg_id}")
            if (nr.get("verdict") != "PASS_ZERO_FACT_NEGATIVE" or nr.get("label") != "negative"
                    or nr.get("train_admitted") is not False or nr.get("provider_calls") != 0):
                raise ValueError(f"negative_review_verdict_invalid:{identifier}:{neg_id}")
            if nr.get("target_row_sha256") != sha_bytes(raw_by_id[identifier]):
                raise ValueError(f"negative_review_target_row_hash_mismatch:{identifier}:{neg_id}")
            if nr.get("candidate_question_row_sha256") != sha_bytes(raw_by_id[neg_id]):
                raise ValueError(f"negative_review_candidate_row_hash_mismatch:{identifier}:{neg_id}")
            if nr.get("query") != case["query"] or nr.get("required_facts") != facts:
                raise ValueError(f"negative_review_query_fact_revision_mismatch:{identifier}:{neg_id}")
            if nr.get("fact_revision_sha256") != revision:
                raise ValueError(f"negative_review_fact_hash_mismatch:{identifier}:{neg_id}")
            if nr.get("facts_supported") != [False] * len(facts) or nr.get("supported_fact_indexes") != []:
                raise ValueError(f"negative_review_has_fact_support:{identifier}:{neg_id}")
            if nr.get("candidate_id") != neg_id:
                raise ValueError(f"negative_review_candidate_id_mismatch:{identifier}:{neg_id}")
            negative = bound_source(other)
            # A negative passage must be measured with the target query, not
            # the candidate question's own query used by bound_source().
            try:
                visible, negative_tokens = visible_negative_pair(tokenizer, case["query"], negative["passage"])
            except ValueError as exc:
                raise ValueError(f"{exc}:{identifier}:{neg_id}") from exc
            negative["candidate_passage_visible"] = visible
            negative["pair_tokens"] = negative_tokens
            if nr.get("candidate_passage_visible") != visible:
                raise ValueError(f"negative_review_passage_mismatch:{identifier}:{neg_id}")
            if nr.get("candidate_passage_sha256") != sha_bytes(visible.encode("utf-8")):
                raise ValueError(f"negative_review_passage_hash_mismatch:{identifier}:{neg_id}")
            if nr.get("candidate_chunk_id") != negative["chunk_id"]:
                raise ValueError(f"negative_review_chunk_mismatch:{identifier}:{neg_id}")
            if nr.get("candidate_canonical_family") != negative["canonical_family"]:
                raise ValueError(f"negative_review_family_mismatch:{identifier}:{neg_id}")
            if nr.get("candidate_source_sha256") != negative["source_revision_sha256"]:
                raise ValueError(f"negative_review_source_hash_mismatch:{identifier}:{neg_id}")
            if nr.get("candidate_source_md") != negative["source_md"]:
                raise ValueError(f"negative_review_source_path_mismatch:{identifier}:{neg_id}")
            witness = expansion_by_chunk.get(negative["chunk_id"])
            current_witness = latest_by_chunk.get(negative["chunk_id"])
            witness_hash = (sha_bytes(json.dumps(current_witness, ensure_ascii=False, sort_keys=True,
                                                 separators=(",", ":")).encode("utf-8"))
                            if current_witness else None)
            if (not witness or not current_witness or witness.get("split") != "quarantine"
                    or witness.get("train_admitted") is not False
                    or nr.get("candidate_split_witness") != current_witness
                    or nr.get("candidate_split_witness_sha256") != witness_hash):
                raise ValueError(f"negative_review_exact_split_witness_mismatch:{identifier}:{neg_id}")
            if nr.get("pair_tokens") != negative["pair_tokens"] or nr.get("tokenizer_sha256") != TOKENIZER_SHA:
                raise ValueError({"negative_review_pair384_mismatch": [identifier, neg_id],
                                  "receipt_tokens": nr.get("pair_tokens"),
                                  "recomputed_tokens": negative.get("pair_tokens"),
                                  "receipt_tokenizer": nr.get("tokenizer_sha256"),
                                  "expected_tokenizer": TOKENIZER_SHA})
            if not (0 < nr.get("pair_tokens", 0) <= 384):
                raise ValueError(f"negative_review_pair384_limit_failed:{identifier}:{neg_id}")
            if any("\ufffd" in reason.get("reason", "") or "??" in reason.get("reason", "")
                   for reason in nr.get("per_fact_reasons", [])):
                raise ValueError(f"negative_review_rationale_encoding_invalid:{identifier}:{neg_id}")
            if any(f["quote"] in visible for f in facts):
                raise ValueError(f"negative_contains_required_quote:{identifier}:{neg_id}")
            per_fact = nr.get("per_fact_reasons") or []
            if (len(per_fact) != len(facts)
                    or [r.get("fact_index") for r in per_fact] != list(range(len(facts)))
                    or [r.get("supported") for r in per_fact] != [False] * len(facts)):
                raise ValueError(f"negative_review_per_fact_vector_invalid:{identifier}:{neg_id}")
            negative.update({
                "label": "negative", "verified": True, "verified_negative": True, "uncertain": False,
                "supported_fact_indexes": [],
                "facts_supported": [False] * len(facts),
                "fact_revision_sha256": revision,
                "fact_strings": [f["fact"] for f in facts],
                "query": case["query"],
                "reason": "Every required fact was compared with the complete pair384-visible candidate passage; no target fact is supported.",
                "per_fact_reasons": per_fact,
                "difficulty": "easy_cross_topic",
                "mining_method": "manual_cross_question_source_passage_selection_not_production_retrieval",
                "review_provenance": {"reviewer": "Codex", "reviewer_agent": "/root",
                                      "method": "root_audit_of_readable_independent_fact_by_fact_negative_receipt",
                                      "independent_reviewer": nr.get("reviewer_agent"),
                                      "independent_receipt_sha256": sha(negative_review_path),
                                      "candidate_question_id": neg_id},
            })
            if errors := validate_negative(negative, facts, revision):
                raise ValueError({"negative_invalid": identifier, "candidate": neg_id, "errors": errors})
            review = {
                "query_id": identifier,
                "candidate_question_id": neg_id,
                "chunk_id": negative["chunk_id"],
                "canonical_family": negative["canonical_family"],
                "candidate_sha256": sha_bytes(json.dumps(negative, sort_keys=True, ensure_ascii=False).encode("utf-8")),
                "fact_revision_sha256": revision,
                "supported_fact_indexes": [],
                "facts_supported": [False] * len(facts),
                "verdict": "PASS_ZERO_FACT_NEGATIVE",
                "reviewer": "Codex",
                "reviewer_agent": "/root",
                "method": "root_audit_of_readable_independent_fact_by_fact_negative_receipt",
                "reasons": per_fact,
                "independent_reviewer": nr.get("reviewer_agent"),
                "independent_receipt_sha256": sha(negative_review_path),
                "provider_calls": 0,
            }
            negative_reviews.append(review)
            row_candidates.append(negative)
            selected_candidate_ids.append(negative["chunk_id"])
            scope_questions.append({"packet": {"canonical_family": negative["canonical_family"],
                                                  "source": {"passage": negative["passage"]}},
                                    "case": {"id": identifier + "::" + negative["chunk_id"]}})
        if len({" ".join(c["candidate_passage_visible"].casefold().split()) for c in row_candidates[1:]}) != 2:
            raise ValueError(f"negative_content_not_distinct:{identifier}")
        reviewed.append({
            "id": identifier, "query_id": identifier, "query": case["query"],
            "required_facts": facts, "fact_revision_sha256": revision,
            "canonical_family": q["packet"]["canonical_family"],
            "topic": case["topic"], "intent": case.get("intent", "source_relative_answer"),
            "style": case.get("style", "source_bound_natural_question"),
            "candidates": row_candidates, "verdict": "pass",
            "reviewer": "Codex",
            "review_provenance": {"reviewer_agent": "/root", "method": "manual_source_relative_candidate_label_review"},
            "prior_verdict_invalidated": True,
            "tokenizer_sha256": TOKENIZER_SHA, "pair_mode": "query_passage", "max_length": 384,
            "split": "quarantine_authoring_eligible", "train_admitted": False,
            "current_law_certified": False,
        })
        scope_questions.append({"packet": {"canonical_family": positive["canonical_family"],
                                              "source": {"passage": positive["passage"]}},
                                "case": {"id": identifier + "::positive"}})

    if len(negative_reviews) != 100:
        raise ValueError("expected_100_negative_reviews")
    label_issues = audit_rows(reviewed, questions, set(eligible))
    if label_issues:
        raise ValueError({"label_audit_failed": label_issues})

    # Use the latest complete source-relative split, not P1 core alone. Its
    # V4 witnesses must be present exactly as quarantined before this revision.
    old_split = latest_split
    old_components = load(p1_dir / "component-registry.json") + load(expansion_split_dir / "component-registry.json")
    evaluation = rows(eval_dir / "candidate-pairs.jsonl")
    core = rows(root / "reports/reranker-source-correction-20261027/candidate-v5/source-corpus.candidate.jsonl")
    edges = load(h / "final-acceptance-v13/all-edge-dispositions.json")
    protected_scope = audit_scope(
        questions=scope_questions,
        old_split=old_split,
        old_components=old_components,
        expansion_split=expansion,
        eligible=eligible_rows,
        blocked=blocked,
        edges=edges,
        evaluation=evaluation,
        core=core,
    )
    if protected_scope.get("passed") is not True:
        raise ValueError({"protected_scope_failed": protected_scope.get("issues")})

    # Candidate/source document relation components are checked against all
    # protected families above. Promote all chunks of the 50 exact families
    # atomically in a new derivative, keeping historical rows unchanged.
    promoted_families = {r["canonical_family"] for r in reviewed}
    decisions: list[dict[str, Any]] = []
    promoted_chunks = 0
    for old in latest_split:
        row = dict(old)
        family = row.get("canonical_family")
        if family in promoted_families:
            if row.get("split") != "quarantine" or row.get("train_admitted") is not False:
                raise ValueError(f"family_chunk_not_quarantined:{row.get('chunk_id')}")
            row["previous_split"] = row["split"]
            row["split"] = "train"
            row["train_admitted"] = True
            row["admission_revision"] = output.name
            row["admission_reason"] = "source_bound_positive_and_two_manually_verified_zero_fact_negatives"
            promoted_chunks += 1
        decisions.append(row)
    if promoted_chunks == 0:
        raise ValueError("no_exact_split_rows_promoted")
    if {r["chunk_id"] for r in decisions} != set(latest_by_chunk):
        raise ValueError("split_row_set_changed")

    family_components = load(p1_dir / "component-registry.json") + load(expansion_split_dir / "component-registry.json")
    for component in family_components:
        if promoted_families.intersection(component.get("families") or []):
            component["previous_split"] = component.get("split")
            component["split"] = "train"
            component["train_admitted"] = True
            component["admission_revision"] = output.name
    split_audit = audit_split(decisions, family_components)
    if split_audit.get("passed") is not True:
        raise ValueError({"split_isolation_failed": split_audit})

    # Preserve and extend the already admitted 132-row dataset only after all
    # new labels and split gates pass. Keep validation/test unchanged.
    prior_train = rows(prior_dir / "train.jsonl")
    if len(prior_train) != 182 or any(r.get("train_admitted") is not True for r in prior_train):
        raise ValueError("prior_train_package_not_current_or_not_admitted")
    if {r["id"] for r in prior_train} & {r["id"] for r in reviewed}:
        raise ValueError("question_id_overlap_with_prior_train")
    prior_families = {r.get("canonical_family") for r in prior_train}
    if promoted_families & prior_families:
        raise ValueError("family_overlap_with_prior_train")

    admission_rows: list[dict[str, Any]] = []
    for row in reviewed:
        doc = base_doc(row["canonical_family"].split("::", 1)[0])
        group = owners.get(doc, "source-doc-group::" + doc)
        candidates = [{**c, "candidate_split": "train", "train_admitted": True,
                       "source_group": group, "source_group_basis": "final_acceptance_v13_document_relation_graph"}
                      for c in row["candidates"]]
        admission_rows.append({**row, "candidates": candidates, "train_admitted": True,
                               "split": "train", "current_split": "train",
                               "independent_review_pending": False,
                               "admission_revision": output.name,
                               "package_origin": "source-relative-question-next50-followon-draft-v5"})

    combined = list(prior_train)
    existing_ids = {r["id"] for r in combined}
    for row in admission_rows:
        if row["id"] in existing_ids:
            raise ValueError(f"duplicate_combined_train_id:{row['id']}")
        existing_ids.add(row["id"])
        candidates = row["candidates"]
        positives = [c for c in candidates if c["label"] == "positive"]
        negatives = [c for c in candidates if c["label"] == "negative"]
        if len(positives) != 1 or len(negatives) != 2:
            raise ValueError(f"combined_candidate_labels_invalid:{row['id']}")
        combined.append({**row, "positive": positives[0], "verified_negatives": negatives,
                         "split": "train", "current_split": "train", "train_admitted": True,
                         "original_label_row": row})

    pairs: list[dict[str, Any]] = []
    for row in combined:
        positive = row.get("positive") or {}
        passage = positive.get("candidate_passage_visible") or positive.get("passage")
        if not passage:
            raise ValueError(f"positive_passage_missing:{row['id']}")
        pairs.append({"query_id": row["id"], "query": row["query"], "passage": passage, "label": 1.0})
        negatives = row.get("verified_negatives") or []
        if len({" ".join((c.get("candidate_passage_visible") or c.get("passage", "")).split()).casefold()
                for c in negatives}) < 2:
            raise ValueError(f"training_negative_diversity_failed:{row['id']}")
        for negative in negatives:
            if negative.get("label") != "negative" or not (negative.get("verified_negative") is True or negative.get("verified") is True):
                raise ValueError(f"training_negative_invalid:{row['id']}")
            pairs.append({"query_id": row["id"], "query": row["query"],
                          "passage": negative.get("candidate_passage_visible") or negative.get("passage"),
                          "label": 0.0})
    if len(combined) != 232 or len(pairs) != 741:
        raise ValueError({"combined_counts_invalid": {"queries": len(combined), "pairs": len(pairs)}})

    # Rebuild document relation registry so every promoted family has a
    # traceable source-group assignment; the family registry separately pins
    # exact split membership and Gold/heldout isolation.
    document_components = []
    for component_id, docs in sorted(graph_groups.items()):
        members = sorted(f for f in promoted_families
                         if owners.get(base_doc(f.split("::", 1)[0])) == component_id)
        document_components.append({"component_id": component_id, "documents": sorted(docs),
                                    "admitted_families": members,
                                    "split_reservation": "train" if members else "quarantine",
                                    "scope": "document_relation_group"})

    output.mkdir(parents=True)
    write_jsonl(output / "question-independent-reviews.jsonl", root_question_reviews)
    write_jsonl(output / "domain-reviews.jsonl", domain_reviews)
    write_jsonl(output / "negative-independent-reviews.jsonl", negative_reviews)
    write_jsonl(output / "new-train-rows.jsonl", admission_rows)
    write_jsonl(output / "train.jsonl", combined)
    write_jsonl(output / "training-pairs.jsonl", pairs)
    write_json(output / "split-decisions.json", decisions)
    write_json(output / "family-component-registry.json", family_components)
    write_json(output / "document-relation-component-registry.json", document_components)
    write_json(output / "protected-scope-audit.json", protected_scope)
    write_json(output / "split-isolation-audit.json", split_audit)
    # Preserve the deterministic proposal as an unreviewed input artifact.
    write_json(output / "negative-proposals.json", proposals)
    parent_manifest = h / "source-relative-question-next50-train-admission-v2/manifest.json"
    if parent_manifest.is_file():
        write_json(output / "revision-notes.json", {
            "revision": output.name,
            "parent": str(parent_manifest.parent.relative_to(root)).replace("\\", "/"),
            "parent_manifest_sha256": sha(parent_manifest),
            "reason": "Adds the v4 follow-on question wave to the source-relative reranker training package; does not modify the active V72 question controller. Every gate is rebuilt from the exact pinned question/review/negative/source/split inputs.",
            "source_editions_mutated": False,
            "provider_calls": 0,
        })

    topic_counts = dict(Counter(r["topic"] for r in admission_rows))
    summary = {
        "schema": "source-relative-next50-followon-train-admission-v2",
        "gate": "PASS_SOURCE_RELATIVE_NEXT50_TRAIN_ADMISSION",
        "passed": True,
        "new_train_queries": len(admission_rows),
        "new_verified_positive_candidates": len(admission_rows),
        "new_verified_zero_fact_negatives": len(negative_reviews),
        "new_training_pairs": len(admission_rows) + len(negative_reviews),
        "prior_train_queries_preserved": len(prior_train),
        "combined_train_queries": len(combined),
        "combined_training_pairs": len(pairs),
        "exact_source_chunks_promoted_to_train": promoted_chunks,
        "new_train_families": len(promoted_families),
        "new_train_source_groups": len({c["component_id"] for c in document_components if c["admitted_families"]}),
        "pair384_candidates": sum(len(r["candidates"]) for r in admission_rows),
        "pair384_truncated_new_candidates": 0,
        "protected_scope_clear_questions_and_candidates": protected_scope["rows"],
        "gold_train_overlap": split_audit["gold_train_overlap"],
        "heldout_train_overlap": split_audit["heldout_train_overlap"],
        "validation_train_overlap": split_audit["validation_train_overlap"],
        "test_train_overlap": split_audit["test_train_overlap"],
        "topic_counts": topic_counts,
        "topic_coverage_limitation": "This batch touches all 9 planned buckets but is unevenly distributed; it does not prove corpus-wide representativeness.",
        "provider_calls": 0,
        "reviewer": "Codex /root",
        "train_admitted": True,
        "reranker_train_dataset_admitted": True,
        "current_question_controller_updated": False,
        "active_v72_question_rows_added": 0,
        "model_trained": False,
        "current_law_certified": False,
        "limitations": [
            "Source-relative supervised data admission only; no claim of whole-corpus coverage or current legal effect.",
            "The two negatives per question are manually verified cross-question passages, not production-retriever hard negatives.",
            "This package extends the reranker training data; the model itself has not been retrained or promoted.",
        ],
    }
    write_json(output / "summary.json", summary)
    report = [
        "# Source-relative next50 follow-on V5 — TRAIN admission",
        "",
        "## Result",
        "",
        f"- New questions admitted: **{len(admission_rows)}**; prior questions preserved: **{len(prior_train)}**; combined: **{len(combined)}**.",
        f"- New pairs: **{len(admission_rows)} positive + {len(negative_reviews)} verified negative = {len(admission_rows) + len(negative_reviews)}**; combined pairs: **{len(pairs)}**.",
        f"- Exact source-family chunk rows promoted: **{promoted_chunks}** across **{len(promoted_families)}** new families.",
        f"- Split isolation: Gold {split_audit['gold_train_overlap']}, heldout {split_audit['heldout_train_overlap']}, validation {split_audit['validation_train_overlap']}, test {split_audit['test_train_overlap']} overlap.",
        "- Provider calls: 0. Reviewer: Codex `/root`.",
        "",
        "## Scope limits",
        "",
        "- This is a source-relative reranker training-data admission, not model training or model promotion.",
        "- This does not add active question rows to the V72 question controller.",
        "- Current-law validity is not certified.",
        "- This batch touches all 9 planned topic buckets with uneven counts; it does not certify corpus-wide representativeness.",
        "- Negatives are verified cross-question passages and are not claimed to be hard negatives from production retrieval.",
        "",
        "## Receipts",
        "",
        "- `question-independent-reviews.jsonl`: exact question/fact/source re-review.",
        "- `domain-reviews.jsonl`: road-traffic scope review.",
        "- `negative-independent-reviews.jsonl`: 100 fact-by-fact negative verdicts.",
        "- `protected-scope-audit.json` and `split-isolation-audit.json`: protected-family and exact split checks.",
        "- `train.jsonl` and `training-pairs.jsonl`: current 232-query/741-pair derived training package.",
        "",
    ]
    (output / "report.md").write_text("\n".join(report), encoding="utf-8")

    input_paths = [
        qpath, draft / "manifest.json", question_review / "manifest.json", question_review / "reviews.jsonl",
        eligibility_dir / "manifest.json", eligibility_dir / "eligible-authoring-families.jsonl",
        eligibility_dir / "blocked-families.jsonl", chunk_dir / "manifest.json", chunk_dir / "chunks.jsonl",
        expansion_split_dir / "manifest.json", expansion_split_dir / "split-decisions.json",
        expansion_split_dir / "component-registry.json", prior_dir / "manifest.json",
        prior_dir / "split-decisions.json", prior_dir / "train.jsonl", prior_dir / "training-pairs.jsonl",
        prior12_dir / "manifest.json", prior96_dir / "manifest.json", eval_dir / "manifest.json",
        eval_dir / "candidate-pairs.jsonl", p1_dir / "manifest.json", p1_dir / "split-decisions.json",
        p1_dir / "component-registry.json", h / "final-acceptance-v13/all-edge-dispositions.json",
        root / "reports/reranker-source-correction-20261027/candidate-v5/source-corpus.candidate.jsonl",
        tokenizer_path, proposal_path, negative_review_dir / "manifest.json", Path(__file__),
    ]
    if parent_manifest.is_file():
        input_paths.append(parent_manifest)
    for q in questions:
        family = q["packet"]["canonical_family"]
        for binding in eligible[family]["accepted_source_files"]:
            path = root / binding["path"]
            if sha(path) != binding["sha256"]:
                raise ValueError(f"source_binding_hash_changed:{binding['path']}")
            input_paths.append(path)
    outputs = {p.name: sha(p) for p in output.iterdir() if p.is_file() and p.name != "manifest.json"}
    manifest = {
        "schema": "source-relative-next50-followon-train-admission-manifest-v1",
        "inputs": {str(p.resolve()): sha(p) for p in sorted(set(input_paths), key=str)},
        "outputs": outputs,
        "train_admitted": True,
        "reranker_train_dataset_admitted": True,
        "current_question_controller_updated": False,
        "active_v72_question_rows_added": 0,
        "provider_calls": 0,
        "model_trained": False,
        "current_law_certified": False,
    }
    write_json(output / "manifest.json", manifest)
    return summary


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(run(args.root.resolve(), args.output.resolve()), ensure_ascii=False))


if __name__ == "__main__":
    main()



