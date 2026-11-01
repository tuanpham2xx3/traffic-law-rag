"""Mine source-safe lexical neighbors and verify Codex-reviewed hard negatives.

Lexical ranking is a local diagnostic, not production retrieval or a label.
"""
from __future__ import annotations

import argparse
from collections import Counter
import copy
import hashlib
import html
import json
import re
from pathlib import Path

from sklearn.feature_extraction.text import TfidfVectorizer
from tokenizers import Tokenizer

from tools.data.question_pilot50_gate import norm, source_contains, validate_batch
from tools.eval.verify_question_pilot50 import canonical_hash, digest, readjl, verify

PARENT = Path("reports/unified37-question-pilot50-v1")
OUT = Path("reports/unified37-question-pilot50-hardneg-v1")


def write_json(path, value):
    with path.open("x", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(value, ensure_ascii=False, indent=2) + "\n")


def write_jsonl(path, rows):
    with path.open("x", encoding="utf-8", newline="\n") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")


def parent_questions():
    return readjl(PARENT / "batch01/questions.jsonl") + readjl(PARENT / "batch02-v2/questions.jsonl")


def apply_source_overlays(pool, output):
    path = output / "source-overlays.json"
    if not path.exists():
        return pool
    overlay = json.loads(path.read_text(encoding="utf-8"))
    if overlay["parent_pool_sha256"] != digest(PARENT / "source-pool.json"):
        raise ValueError("source_overlay_parent_pool_drift")
    result = copy.deepcopy(pool)
    by_id = {s["chunk_id"]: s for s in result["candidate_units"]}
    for binding in overlay["bindings"]:
        source = by_id[binding["chunk_id"]]
        original = source["passage"]
        prefix, body = binding["context_prefix"], binding["body"]
        if hashlib.sha256(original.encode()).hexdigest() != binding["parent_passage_sha256"] or original != prefix + "\n\n" + body:
            raise ValueError("source_overlay_parent_passage_mismatch")
        mdpath = Path(binding["source_mdpath"])
        if digest(mdpath) != binding["source_mdhash"] or binding["source_mdhash"] != source["selected37_markdown_sha256"]:
            raise ValueError("source_overlay_edition_drift")
        raw = mdpath.read_text(encoding="utf-8")
        headings = list(re.finditer(r"(?m)^(?:#{1,6}\s*)?\u0110i\u1ec1u\s+(\d+)\.[^\n]*", raw))
        matches = [i for i, m in enumerate(headings) if int(m.group(1)) == binding["article_number"]]
        if len(matches) != 1:
            raise ValueError("source_overlay_article_not_unique")
        i = matches[0]
        start, end = headings[i].start(), headings[i + 1].start() if i + 1 < len(headings) else len(raw)
        prefix_pos, body_pos = raw.find(prefix, start, end), raw.find(body, start, end)
        if prefix_pos < start or body_pos <= prefix_pos + len(prefix) or raw.count(body, start, end) != 1:
            raise ValueError("source_overlay_context_not_same_article_order")
        next_paragraph = re.search(r"(?m)^" + str(binding["paragraph_number"] + 1) + r"\.\s", raw[prefix_pos + len(prefix):end])
        if next_paragraph and body_pos >= prefix_pos + len(prefix) + next_paragraph.start():
            raise ValueError("source_overlay_context_crosses_paragraph")
        markers = list(re.finditer(r"<!--\s*tc_page:\s*(\d+)[^>]*-->", raw[:body_pos]))
        if not markers or int(markers[-1].group(1)) != source["page_start"]:
            raise ValueError("source_overlay_page_identity_failed")
        if binding["character_offsets"] != {"article_start": start, "article_end": end, "prefix_start": prefix_pos, "body_start": body_pos}:
            raise ValueError("source_overlay_offset_witness_failed")
        source.update({"passage": body, "passage_sha256": hashlib.sha256(body.encode()).hexdigest(),
            "runtime_passage_proposed": original, "runtime_passage_proposed_sha256": hashlib.sha256(original.encode()).hexdigest(),
            "selected37_exact_text_match": True, "selected37_markdown_matches": [{"markdown_path": str(mdpath), "markdown_sha256": binding["source_mdhash"]}],
            "runtime_context_revision": "verified_parent_clause_plus_exact_child_body; original pool/source bytes unchanged"})
    return result


def load_verified_inputs(output=OUT):
    manifest = json.loads((PARENT / "manifest-v1.json").read_text(encoding="utf-8"))
    for pin in manifest["artifacts"]:
        if digest(Path(pin["path"])) != pin["sha256"]:
            raise ValueError("parent_artifact_hash_mismatch:" + pin["path"])
    baseline = verify()
    if baseline["gate"] != "PASS_PILOT50_SOURCE_LABEL_TOKEN_REVIEW":
        raise ValueError("parent_not_pass")
    pool = json.loads((PARENT / "source-pool.json").read_text(encoding="utf-8"))
    protected = set(pool["new_validation40_protected_families"])
    closure = json.loads(Path("reports/question-pool-train-v1-split-v4/source-relation-closure.json").read_text(encoding="utf-8"))
    protected.update(closure["protected_gold_families"])
    tokenizer = Tokenizer.from_file(pool["runtime_tokenizer_path"])
    tokenizer.no_padding()
    tokenizer.no_truncation()
    return apply_source_overlays(pool, output), protected, tokenizer


def candidate_from_source(source):
    return {"chunk_id": source["chunk_id"], "doc_id": source["doc_id"],
        "canonical_family": source["canonical_family"],
        "source_content_hash": source["source_content_hash"],
        "source_group_id": source["source_group"], "page_start": source["page_start"],
        "page_end": source["page_end"], "split_witness": source["split_witness"],
        "exact_split_admission": source["exact_split_admission"],
        "passage": source["passage"], "label": "unlabeled", "supported_fact_indices": []}


def prepare(output=OUT):
    if output.exists():
        raise FileExistsError("immutable_mining_revision_exists")
    pool, protected, tokenizer = load_verified_inputs()
    questions = parent_questions()
    safe, rejected = [], []
    source_cache = {}
    seen_passages = set()
    for source in pool["candidate_units"]:
        admission = source["exact_split_admission"]
        reason = None
        if admission.get("train_admitted") is not True or admission.get("split", admission.get("proposed_split")) != "train":
            reason = "not_exact_train_admitted"
        elif source["canonical_family"] in protected or set(source.get("component_families", [])) & protected:
            reason = "protected_component"
        elif not source.get("selected37_exact_text_match") or len(source["passage"].strip()) < 70:
            reason = "missing_source_match_or_too_short"
        else:
            matched = False
            for pin in source["selected37_markdown_matches"]:
                path = Path(pin["markdown_path"])
                if str(path) not in source_cache:
                    if digest(path) != pin["markdown_sha256"]:
                        raise ValueError("selected_source_edition_drift")
                    source_cache[str(path)] = path.read_text(encoding="utf-8")
                matched |= source_contains(source_cache[str(path)], source["passage"])
            if not matched:
                reason = "source_body_not_contiguous"
        key = norm(source["passage"])
        if reason:
            rejected.append({"chunk_id": source["chunk_id"], "reason": reason})
        elif key not in seen_passages:
            safe.append(source)
            seen_passages.add(key)
    vectorizer = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True)
    matrix = vectorizer.fit_transform([s["passage"] for s in safe])
    packets, rankings = [], []
    for q in questions:
        positives = [c for c in q["candidates"] if c["label"] == "positive"]
        text = q["query"] + " " + " ".join(f["text"] for f in q["required_facts"])
        q_scores = (matrix @ vectorizer.transform([text]).T).toarray().ravel()
        p_scores = (matrix @ vectorizer.transform([" ".join(c["passage"] for c in positives)]).T).toarray().ravel()
        families = {c["canonical_family"] for c in positives}
        docs = {c["doc_id"] for c in positives}
        old_ids = {c["chunk_id"] for c in q["candidates"]}
        candidates = []
        for i, source in enumerate(safe):
            if source["chunk_id"] in old_ids:
                continue
            pair_tokens = len(tokenizer.encode(q["query"], source["passage"]).ids)
            if pair_tokens > 384:
                continue
            same_family = source["canonical_family"] in families
            same_doc = source["doc_id"] in docs
            score = 0.65 * float(q_scores[i]) + 0.35 * float(p_scores[i]) + 0.08 * same_family + 0.02 * same_doc
            c = candidate_from_source(source)
            c["mining"] = {"method": "local_tfidf_word12_query_fact_and_positive_similarity", "score": round(score, 8),
                "query_fact_similarity": round(float(q_scores[i]), 8), "positive_similarity": round(float(p_scores[i]), 8),
                "same_family": same_family, "same_document": same_doc, "pair_tokens": pair_tokens,
                "hardness_verified": False, "production_retrieval": False}
            candidates.append(c)
        candidates.sort(key=lambda c: (-c["mining"]["score"], c["chunk_id"]))
        for rank, c in enumerate(candidates, 1):
            c["mining"]["rank"] = rank
        packet = {"question_id": q["id"], "query": q["query"], "topic": q["topic"],
            "required_facts": q["required_facts"], "fact_revision_sha256": canonical_hash(q["required_facts"]),
            "parent_question_sha256": canonical_hash(q), "positive_passages": positives,
            "candidates": candidates[:6], "provider_calls": 0}
        packet["packet_sha256"] = canonical_hash(packet)
        packets.append(packet)
        rankings.append({"question_id": q["id"], "parent_question_sha256": canonical_hash(q), "candidates": candidates[:30]})
    output.mkdir(parents=True)
    (output / ".gitattributes").write_text("* -text whitespace=cr-at-eol\n**/* -text whitespace=cr-at-eol\n", encoding="ascii", newline="\n")
    write_jsonl(output / "packets.jsonl", packets)
    write_jsonl(output / "rankings.jsonl", rankings)
    for part, group in enumerate((packets[:17], packets[17:34], packets[34:]), 1):
        write_jsonl(output / f"packets-part-{part:02}.jsonl", group)
    write_json(output / "mining-summary.json", {"schema": "pilot50-hardneg-mining-v1", "questions": len(packets),
        "safe_source_bodies": len(safe), "rejected_sources": rejected, "review_candidates": sum(len(p["candidates"]) for p in packets),
        "parent_manifest_sha256": digest(PARENT / "manifest-v1.json"), "pool_sha256": digest(PARENT / "source-pool.json"),
        "tokenizer_sha256": digest(Path(pool["runtime_tokenizer_path"])), "provider_calls": 0,
        "method": "Local lexical diagnostic; all labels remain unlabeled until Codex semantic review.",
        "goals": {"negative_per_question": 4, "reviewed_near_topic_negative_per_question": 2}})
    freeze_mining(output)
    return {"questions": len(packets), "safe_sources": len(safe), "review_candidates": sum(len(p["candidates"]) for p in packets)}


def freeze_mining(output=OUT):
    paths = [output / name for name in ("packets.jsonl", "rankings.jsonl", "packets-part-01.jsonl",
        "packets-part-02.jsonl", "packets-part-03.jsonl", "mining-summary.json", ".gitattributes")]
    if (output / "source-overlays.json").exists():
        paths.append(output / "source-overlays.json")
    write_json(output / "mining-manifest.json", {"schema": "pilot50-hardneg-mining-manifest-v1",
        "artifacts": [{"path": p.as_posix(), "sha256": digest(p)} for p in paths],
        "parent_manifest_sha256": digest(PARENT / "manifest-v1.json"), "provider_calls": 0})


def verified_mining(output=OUT):
    manifest = json.loads((output / "mining-manifest.json").read_text(encoding="utf-8"))
    if manifest["parent_manifest_sha256"] != digest(PARENT / "manifest-v1.json"):
        raise ValueError("parent_manifest_drift")
    for pin in manifest["artifacts"]:
        if digest(Path(pin["path"])) != pin["sha256"]:
            raise ValueError("mining_artifact_drift:" + pin["path"])
    packets = readjl(output / "packets.jsonl")
    rankings = {r["question_id"]: r for r in readjl(output / "rankings.jsonl")}
    for p in packets:
        without_hash = {k: v for k, v in p.items() if k != "packet_sha256"}
        if canonical_hash(without_hash) != p["packet_sha256"]:
            raise ValueError("packet_hash_mismatch")
    return packets, rankings


def validate_review(packet, review, available, *, require_selection=True):
    for key in ("question_id", "packet_sha256", "parent_question_sha256", "fact_revision_sha256"):
        if review.get(key) != packet.get(key):
            raise ValueError("review_binding_mismatch:" + key)
    reviewer = review.get("reviewer", "")
    if not (reviewer == "Codex /root" or reviewer.startswith("Codex /root/")) or type(review.get("provider_calls")) is not int or review["provider_calls"] != 0:
        raise ValueError("review_provenance_invalid")
    rows = review.get("candidate_reviews", [])
    by_id = {r["chunk_id"]: r for r in rows}
    if len(by_id) != len(rows) or not {c["chunk_id"] for c in packet["candidates"]} <= set(by_id):
        raise ValueError("review_candidate_set_incomplete_or_duplicated")
    for cid, r in by_id.items():
        if cid not in available or r.get("passage_sha256") != hashlib.sha256(available[cid]["passage"].encode("utf-8")).hexdigest():
            raise ValueError("review_passage_hash_mismatch")
        label, indices = r.get("label"), r.get("supported_fact_indices")
        if label not in {"positive", "partial", "negative", "unlabeled"}:
            raise ValueError("invalid_support_label")
        if not isinstance(indices, list) or any(type(i) is not int or not 0 <= i < len(packet["required_facts"]) for i in indices) or len(set(indices)) != len(indices):
            raise ValueError("invalid_support_indices")
        if any(type(r.get(k)) is not bool for k in ("uncertain", "needs_external_context", "near_topic")):
            raise ValueError("review_flags_not_boolean")
        if not isinstance(r.get("reason"), str) or len(r["reason"].strip()) < 40:
            raise ValueError("review_reason_missing")
        quotes = r.get("supported_quotes", [])
        if not isinstance(quotes, list):
            raise ValueError("support_quotes_invalid")
        for quote in quotes:
            if type(quote.get("fact_index")) is not int or quote["fact_index"] not in indices or not quote.get("quote") or quote["quote"] not in available[cid]["passage"]:
                raise ValueError("support_quote_not_visible")
        if label in {"positive", "partial"} and (not indices or not set(indices) <= {x["fact_index"] for x in quotes}):
            raise ValueError("support_label_requires_visible_quote")
        if label == "positive" and set(indices) != set(range(len(packet["required_facts"]))):
            raise ValueError("positive_requires_all_facts")
        if label == "negative" and (indices or quotes or r["uncertain"] or r["needs_external_context"]):
            raise ValueError("negative_must_have_zero_support_and_no_uncertainty")
    selected = review.get("selected_negative_ids", []) if require_selection else list(available)
    if require_selection and (len(selected) < 2 or len(set(selected)) != len(selected)):
        raise ValueError("two_distinct_hard_negatives_required")
    for cid in selected:
        r = by_id.get(cid, {})
        if r.get("label") != "negative" or r.get("near_topic") is not True or len(r.get("hardness_reason", "").strip()) < 40 or not r.get("confusable_dimension"):
            raise ValueError("selected_hard_negative_not_semantically_verified:" + cid)
    if len({norm(available[cid]["passage"]) for cid in selected}) != len(selected):
        raise ValueError("hard_negative_duplicate_content")
    return by_id


def first_reviews(output=OUT):
    packets, rankings = verified_mining(output)
    rows = []
    for part in range(1, 4):
        rows.extend(readjl(output / f"reviews-part-{part:02}.jsonl"))
    review_by_id = {r["question_id"]: r for r in rows}
    if len(rows) != 50 or len(review_by_id) != 50 or set(review_by_id) != {p["question_id"] for p in packets}:
        raise ValueError("review_question_set_not_exactly50")
    for p in packets:
        available = {c["chunk_id"]: c for c in rankings[p["question_id"]]["candidates"]}
        validate_review(p, review_by_id[p["question_id"]], available)
    return packets, rankings, review_by_id


def prepare_crosscheck(output=OUT):
    packets, rankings, reviews = first_reviews(output)
    cross = []
    for p in packets:
        review = reviews[p["question_id"]]
        available = {c["chunk_id"]: c for c in rankings[p["question_id"]]["candidates"]}
        row = {"question_id": p["question_id"], "query": p["query"], "required_facts": p["required_facts"],
            "parent_question_sha256": p["parent_question_sha256"], "fact_revision_sha256": p["fact_revision_sha256"],
            "candidates": [available[cid] for cid in review["selected_negative_ids"][:2]],
            "first_review_sha256": canonical_hash(review), "blind_second_review": True, "provider_calls": 0}
        row["packet_sha256"] = canonical_hash(row)
        cross.append(row)
    for part, group in enumerate((cross[:17], cross[17:34], cross[34:]), 1):
        write_jsonl(output / f"crosscheck-packets-part-{part:02}.jsonl", group)
    write_json(output / "crosscheck-manifest.json", {"schema": "pilot50-hardneg-crosscheck-manifest-v1",
        "artifacts": [{"path": (output / name).as_posix(), "sha256": digest(output / name)} for name in
            [f"reviews-part-{p:02}.jsonl" for p in range(1, 4)] + [f"crosscheck-packets-part-{p:02}.jsonl" for p in range(1, 4)]],
        "first_review_questions": 50, "second_review_pairs": 100, "provider_calls": 0})
    return {"crosscheck_questions": len(cross), "pairs": sum(len(p["candidates"]) for p in cross)}


def actual_review_origin(review, cid, packet, available):
    """Rebind an unchanged pair only with exact old query/facts/passage evidence."""
    origin = review.get("candidate_review_origins", {}).get(cid)
    if not origin:
        return review["reviewer"]
    path = Path(origin["source_review_path"])
    packet_path = Path(origin["source_packet_path"])
    if digest(path) != origin["source_review_file_sha256"] or digest(packet_path) != origin["source_packet_file_sha256"]:
        raise ValueError("reused_review_source_hash_mismatch")
    old_review = next(r for r in readjl(path) if r["question_id"] == packet["question_id"])
    old_packet = next(r for r in readjl(packet_path) if r["question_id"] == packet["question_id"])
    if old_review["packet_sha256"] != old_packet["packet_sha256"]:
        raise ValueError("reused_review_old_packet_binding_failed")
    if old_packet["query"] != packet["query"] or old_packet["required_facts"] != packet["required_facts"]:
        raise ValueError("reused_review_query_or_facts_changed")
    old_candidate = next(c for c in old_packet["candidates"] if c["chunk_id"] == cid)
    if old_candidate["passage"] != available[cid]["passage"]:
        raise ValueError("reused_review_visible_passage_changed")
    old_verdict = next(r for r in old_review["candidate_reviews"] if r["chunk_id"] == cid)
    current = next(r for r in review["candidate_reviews"] if r["chunk_id"] == cid)
    if canonical_hash(old_verdict) != canonical_hash(current) or origin["reviewer"] != old_review["reviewer"]:
        raise ValueError("reused_review_verdict_or_reviewer_changed")
    if type(old_review.get("provider_calls")) is not int or old_review["provider_calls"] != 0:
        raise ValueError("reused_review_provider_provenance_invalid")
    return origin["reviewer"]


def finalize(output=OUT):
    if (output / "verification.json").exists():
        raise FileExistsError("immutable_final_revision_exists")
    pool, protected, tokenizer = load_verified_inputs(output)
    packets, rankings, reviews = first_reviews(output)
    cross_manifest = json.loads((output / "crosscheck-manifest.json").read_text(encoding="utf-8"))
    for pin in cross_manifest["artifacts"]:
        if digest(Path(pin["path"])) != pin["sha256"]:
            raise ValueError("crosscheck_input_drift")
    cross_packets, cross_reviews = [], []
    for part in range(1, 4):
        cross_packets.extend(readjl(output / f"crosscheck-packets-part-{part:02}.jsonl"))
        cross_reviews.extend(readjl(output / f"crosschecks-part-{part:02}.jsonl"))
    by_cross = {r["question_id"]: r for r in cross_reviews}
    if len(cross_reviews) != 50 or len(by_cross) != 50 or set(by_cross) != {p["question_id"] for p in packets}:
        raise ValueError("crosscheck_question_set_not_exactly50")
    cross_by_id = {}
    for p in cross_packets:
        if canonical_hash({k: v for k, v in p.items() if k != "packet_sha256"}) != p["packet_sha256"]:
            raise ValueError("crosscheck_packet_hash_invalid")
        first = reviews[p["question_id"]]
        if p["first_review_sha256"] != canonical_hash(first):
            raise ValueError("crosscheck_stale_first_review")
        ranked = {c["chunk_id"]: c for c in rankings[p["question_id"]]["candidates"]}
        expected_candidates = [ranked[cid] for cid in first["selected_negative_ids"][:2]]
        if p["candidates"] != expected_candidates:
            raise ValueError("crosscheck_candidates_not_current_selection")
        available = {c["chunk_id"]: c for c in p["candidates"]}
        cross_by_id[p["question_id"]] = validate_review(p, by_cross[p["question_id"]], available, require_selection=False)
        for cid in available:
            a = actual_review_origin(first, cid, p, available)
            b = actual_review_origin(by_cross[p["question_id"]], cid, p, available)
            if a == b:
                raise ValueError("crosscheck_requires_different_reviewer")
    sources = {s["chunk_id"]: s for s in pool["candidate_units"]}
    final_questions, pair_rows, ledger = [], [], []
    parents = {q["id"]: q for q in parent_questions()}
    review_counts = Counter()
    dimensions = Counter()
    for packet in packets:
        qid = packet["question_id"]
        original = parents[qid]
        if canonical_hash(original) != packet["parent_question_sha256"] or canonical_hash(original["required_facts"]) != packet["fact_revision_sha256"]:
            raise ValueError("question_or_facts_drift")
        review = reviews[qid]
        available = {c["chunk_id"]: c for c in rankings[qid]["candidates"]}
        review_by_id = validate_review(packet, review, available)
        question = copy.deepcopy(original)
        question.update({"schema": "unified37-pilot50-hardneg-question-v1", "parent_question_sha256": canonical_hash(original),
            "fact_revision_sha256": canonical_hash(original["required_facts"]), "reviewer": "Codex /root",
            "review_status": "source_label_token_and_two_independent_hard_negative_reviews_pass", "train_admitted": False})
        for cid in review["selected_negative_ids"][:2]:
            reviewed = review_by_id[cid]
            c = copy.deepcopy(available[cid])
            c.update({"label": "negative", "supported_fact_indices": [], "review_reason": reviewed["reason"],
                "negative_difficulty": "near_topic_semantically_reviewed", "hardness_reason": reviewed["hardness_reason"],
                "confusable_dimension": reviewed["confusable_dimension"], "semantic_reviewers": [
                    actual_review_origin(review, cid, packet, available),
                    actual_review_origin(by_cross[qid], cid, packet, available)],
                "semantic_review_sha256": [canonical_hash(reviewed), canonical_hash(cross_by_id[qid][cid])]})
            question["candidates"].append(c)
            dimensions[reviewed["confusable_dimension"]] += 1
        if question["query"] != original["query"] or question["required_facts"] != original["required_facts"]:
            raise ValueError("original_question_changed")
        if [c for c in question["candidates"] if c["label"] == "positive"] != [c for c in original["candidates"] if c["label"] == "positive"]:
            raise ValueError("original_positive_changed")
        negatives = [c for c in question["candidates"] if c["label"] == "negative"]
        if len(negatives) < 4 or len({norm(c["passage"]) for c in negatives}) != len(negatives):
            raise ValueError("four_distinct_negatives_required")
        for c in question["candidates"]:
            source = sources[c["chunk_id"]]
            for pin in source["selected37_markdown_matches"]:
                if digest(Path(pin["markdown_path"])) != pin["markdown_sha256"]:
                    raise ValueError("final_source_edition_drift")
            if not any(source_contains(Path(pin["markdown_path"]).read_text(encoding="utf-8"), source["passage"]) for pin in source["selected37_markdown_matches"]):
                raise ValueError("final_candidate_source_fidelity_failed")
            tokens = len(tokenizer.encode(question["query"], c["passage"]).ids)
            if tokens > 384:
                raise ValueError("final_pair384_failed")
            pair_rows.append({"question_id": qid, "query": question["query"], "required_facts": question["required_facts"],
                "fact_revision_sha256": question["fact_revision_sha256"], "chunk_id": c["chunk_id"], "passage": c["passage"],
                "label": c["label"], "pair_tokens": tokens, "canonical_family": c["canonical_family"],
                "source_group_id": c["source_group_id"], "source_content_hash": c["source_content_hash"],
                "passage_sha256": hashlib.sha256(c["passage"].encode("utf-8")).hexdigest(), "train_admitted": False})
        for r in review["candidate_reviews"]:
            ledger.append({"question_id": qid, "query": question["query"], "fact_revision_sha256": packet["fact_revision_sha256"],
                "reviewer": review["reviewer"], "review": r, "candidate": available[r["chunk_id"]],
                "selected_new_negative": r["chunk_id"] in review["selected_negative_ids"][:2]})
            review_counts[r["label"]] += 1
        final_questions.append(question)
    batch_reports = []
    for start in (0, 25):
        batch_reports.append(validate_batch(final_questions[start:start + 25], sources, protected_families=protected,
            existing_queries={q["query"] for q in final_questions[:start]}))
    negatives = [p for p in pair_rows if p["label"] == "negative"]
    reused = Counter(p["passage_sha256"] for p in negatives)
    summary = {"schema": "pilot50-hardneg-verification-v1", "gate": "PASS_PILOT50_REVIEWED_NEAR_TOPIC_NEGATIVES",
        "questions": len(final_questions), "positive_pairs": sum(p["label"] == "positive" for p in pair_rows),
        "negative_pairs": len(negatives), "new_near_topic_negative_pairs": 100, "independent_new_negative_review_passes": 200,
        "pair_count": len(pair_rows), "max_pair_tokens": max(p["pair_tokens"] for p in pair_rows),
        "negative_per_question_min": min(sum(c["label"] == "negative" for c in q["candidates"]) for q in final_questions),
        "unique_negative_passages": len(reused), "max_negative_passage_reuse": max(reused.values()),
        "first_review_label_counts": dict(review_counts), "hard_negative_dimensions": dict(dimensions),
        "batch_gate_reports": batch_reports, "provider_calls": 0, "test_question_contents_opened": False,
        "train_admitted": False, "train_model_started": False, "whole_top50_relevance_certified": False,
        "limitations": ["Hardness is semantic near-topic/confusable-case review, not measured production rank or training improvement.",
            "This is a reviewed draft extension; global dataset admission and heldout evaluation remain required.",
            "Source-relative facts do not certify current-law validity."]}
    if len(final_questions) != 50 or len(pair_rows) != 250:
        raise ValueError("final_pilot_pair_count_unexpected")
    write_jsonl(output / "questions.jsonl", final_questions)
    write_jsonl(output / "draft-pairs.jsonl", pair_rows)
    write_jsonl(output / "candidate-review-ledger.jsonl", ledger)
    write_json(output / "verification.json", summary)
    render_review(output / "review.html", final_questions, summary)
    manifest_paths = [p for p in output.iterdir() if p.is_file() and p.name != "manifest.json"]
    write_json(output / "manifest.json", {"schema": "pilot50-hardneg-final-manifest-v1", "gate": summary["gate"],
        "artifacts": [{"path": p.as_posix(), "sha256": digest(p)} for p in sorted(manifest_paths)],
        "code": {str(Path(__file__).relative_to(Path.cwd())): digest(Path(__file__))},
        "parent_manifest_sha256": digest(PARENT / "manifest-v1.json"), "provider_calls": 0})
    return summary


def render_review(path, questions, summary):
    articles = []
    for q in questions:
        passages = []
        for c in q["candidates"]:
            label = c["label"] + (" / near-topic" if c.get("negative_difficulty") else "")
            passage = c["passage"].replace("\r\n", "\n").replace("\r", "\n")
            passages.append(f'<details><summary>{html.escape(label)} | {html.escape(c["chunk_id"])} | PDF {c["page_start"]}</summary><pre>{html.escape(passage)}</pre><p>{html.escape(c.get("review_reason", ""))}</p><p>{html.escape(c.get("hardness_reason", ""))}</p></details>')
        facts = "".join("<li>" + html.escape(f["text"]) + "</li>" for f in q["required_facts"])
        articles.append(f'<article><small>{html.escape(q["id"])}</small><h2>{html.escape(q["query"])}</h2><ul>{facts}</ul>{"".join(passages)}</article>')
    body = '<!doctype html><html lang="vi"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Pilot 50 - reviewed negatives</title><style>body{font:17px system-ui;max-width:1100px;margin:auto;padding:20px;background:#f3f7fa;color:#173047}article{background:white;border:1px solid #ccd7df;border-radius:12px;padding:24px;margin:20px 0}h2{font-size:20px}pre{font:15px system-ui;white-space:pre-wrap;overflow-wrap:anywhere;line-height:1.7}summary{padding:10px;cursor:pointer}input{padding:12px;width:90%}</style><h1>Pilot 50: 2 reviewed near-topic negatives added per question</h1><p>50 questions | 50 positive + 200 negative | 250 pairs | Source-relative draft; final TRAIN admission pending.</p><input placeholder="Filter questions or passages" aria-label="Filter" oninput="for(const a of document.querySelectorAll(\'article\'))a.hidden=!a.textContent.toLocaleLowerCase().includes(this.value.toLocaleLowerCase())">' + "".join(articles) + '</html>'
    with path.open("x", encoding="utf-8", newline="\n") as f:
        f.write(body)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument("action", choices=["prepare", "crosscheck", "finalize"])
    parser.add_argument("--output", type=Path, default=OUT)
    args = parser.parse_args()
    function = {"prepare": prepare, "crosscheck": prepare_crosscheck, "finalize": finalize}[args.action]
    print(json.dumps(function(args.output), ensure_ascii=True))
