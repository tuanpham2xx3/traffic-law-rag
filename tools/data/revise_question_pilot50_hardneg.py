"""Persist root's explicit semantic adjudications in a new, source-bound edition."""
from __future__ import annotations

import copy
import hashlib
import json
import re
from pathlib import Path

from tools.data.question_pilot50_hardneg import (
    OUT, actual_review_origin, canonical_hash, digest, first_reviews, freeze_mining,
    prepare_crosscheck, readjl, write_json, write_jsonl, candidate_from_source, apply_source_overlays, PARENT,
)

REVISION = Path("reports/unified37-question-pilot50-hardneg-v2")
CONTEXT_REVISION = Path("reports/unified37-question-pilot50-hardneg-v3")

# Manually adjudicated by Codex /root after reading the actual query, facts and
# visible passages. These are explicit decisions, not automatic semantic rules.
REPLACEMENTS = {
    "unified37-pilot-b01-005": [
        (2, "The public selection notice on national and ministry portals does not state the organization's own auction website type or connection-security requirement.",
         "Both concern online portals in selecting an auction organization, but a public notice portal is distinct from the operator website whose connection must be secure.", "portal_owner_and_function"),
        (10, "The ministry management system's hardware and network definition does not describe the auction organization's website or its required connection security.",
         "Both describe the connected auction IT architecture; ministry infrastructure is a different system from the operator website subject to the queried safeguards.", "connected_system_identity"),
    ],
    "unified37-pilot-b01-014": [
        (4, "This lists owner identity in vehicle-registration data, not driver identity, licence or health data. No equivalence of owner and driver is established.",
         "Almost identical personal-data fields occur in two different legal data schemas: vehicle owner versus person operating the vehicle.", "data_subject_role"),
    ],
    "unified37-pilot-b01-016": [
        (8, "Notice of an insurance payment for bodily injury or death does not supply accident counts, casualty counts, damaged property, accident classification or road-safety coefficient.",
         "Both concern information about accident consequences, but an insurer payment amount and notification duty differ from the statistical damage fields in the traffic database.", "damage_statistic_vs_insurance_payment"),
    ],
    "unified37-pilot-b01-018": [
        (9, "Assigning ministries responsibility for training and licence databases does not enumerate any of the queried personal, course, examination or licence fields.",
         "Both concern the same training, examination and licence databases; management responsibility is easily confused with the contents of those databases.", "database_custodian_vs_data_fields"),
    ],
    "unified37-pilot-b01-023": [
        (7, "The submission routes concern a Vietnam-Laos international transport permit, not reissuing a training certificate after its issuer closes, and identify no receiving Construction Department for that case.",
         "Both require one application submitted directly, online or by post; the authorization and receiving authority belong to different procedures.", "application_authorization_and_receiver"),
    ],
    "unified37-pilot50-043": [
        (16, "Adjusting premium by at most fifteen percent based on claim or accident history says neither which duplicate contract pays nor that other duplicate premiums are fully refunded.",
         "Both change money paid as insurance premium and use percentages; risk-based adjustment of up to fifteen percent differs from refunding one hundred percent for duplicate contracts.", "premium_adjustment_vs_duplicate_refund"),
    ],
    "unified37-pilot50-044": [
        (18, "Retention of referenced data at the Construction Department does not establish Police retention of a decision organizing a driving examination.",
         "The same compulsory archival act has a different public custodian and document object: Construction Department data versus Police examination decisions.", "archive_custodian_and_object"),
    ],
    "unified37-pilot50-045": [
        (9, "Auction registration truthfulness and responsibility do not establish the declaration appendix or responsibility for exchanging a licence to a lower class.",
         "Both impose responsibility for personal declarations, but online auction registration differs from a lower-class driving-licence exchange declaration.", "declaration_procedure"),
    ],
    "unified37-pilot50-049": [
        (2, "The appendix XII application is for exchanging a driving licence, not the circulation-permit application using appendices I and II.",
         "Both prescribe an application template for a vehicle-related permission; the document type and numbered form differ and cannot be substituted.", "permission_type_and_form"),
    ],
    "unified37-pilot50-050": [
        (7, "Paper and electronic delivery here concerns a road-law training certificate, not a vehicle circulation permit; it supplies no output rule for that permit.",
         "Both return an electronic result with a paper copy on request, but the training certificate and vehicle circulation permit are different legal documents and procedures.", "result_document_type"),
    ],
}


def origin(review_path, packet_path, reviewer):
    return {"source_review_path": review_path.as_posix(), "source_review_file_sha256": digest(review_path),
        "source_packet_path": packet_path.as_posix(), "source_packet_file_sha256": digest(packet_path),
        "reviewer": reviewer, "reuse_mode": "exact_same_query_facts_and_visible_passage"}


def prepare_revision():
    if REVISION.exists():
        raise FileExistsError("immutable_repair_revision_exists")
    packets, rankings, reviews = first_reviews(OUT)
    cross = {}
    part_by_id = {}
    for part in range(1, 4):
        for p in readjl(OUT / f"packets-part-{part:02}.jsonl"):
            part_by_id[p["question_id"]] = part
        for r in readjl(OUT / f"crosschecks-part-{part:02}.jsonl"):
            cross[r["question_id"]] = r
    failures = []
    for qid, row in cross.items():
        for r in row["candidate_reviews"]:
            if r["label"] != "negative" or not r["near_topic"]:
                failures.append({"question_id": qid, "chunk_id": r["chunk_id"], "label": r["label"], "near_topic": r["near_topic"], "reason": r["reason"], "hardness_reason": r["hardness_reason"]})
    if len(failures) != 11 or {f["question_id"] for f in failures} != set(REPLACEMENTS):
        raise ValueError("explicit_repair_cases_do_not_match_actual_failures")
    write_json(OUT / "selection-revision-required.json", {"gate": "REVISE_HARD_NEGATIVE_SELECTION",
        "failed_selected_pairs": len(failures), "affected_questions": len(REPLACEMENTS), "failures": failures,
        "provider_calls": 0, "train_admitted": False, "next_revision": REVISION.as_posix()})
    REVISION.mkdir(parents=True)
    copied = []
    for name in ("packets.jsonl", "rankings.jsonl", "packets-part-01.jsonl", "packets-part-02.jsonl", "packets-part-03.jsonl", "mining-summary.json", ".gitattributes"):
        src, dst = OUT / name, REVISION / name
        dst.write_bytes(src.read_bytes())
        copied.append({"source": src.as_posix(), "destination": dst.as_posix(), "sha256": digest(src)})
    freeze_mining(REVISION)
    changed = {}
    for qid, replacements in REPLACEMENTS.items():
        review = copy.deepcopy(reviews[qid])
        part = part_by_id[qid]
        review["parent_review_sha256"] = canonical_hash(reviews[qid])
        review["reviewer"] = "Codex /root"
        review["review_mode"] = "root_semantic_adjudication_with_exact_prior_pair_witnesses"
        review["candidate_review_origins"] = {r["chunk_id"]: origin(OUT / f"reviews-part-{part:02}.jsonl", OUT / f"packets-part-{part:02}.jsonl", reviews[qid]["reviewer"]) for r in review["candidate_reviews"]}
        old_by_id = {r["chunk_id"]: r for r in review["candidate_reviews"]}
        bad_ids = [f["chunk_id"] for f in failures if f["question_id"] == qid]
        for cid in bad_ids:
            verdict = next(r for r in cross[qid]["candidate_reviews"] if r["chunk_id"] == cid)
            old_by_id[cid] = copy.deepcopy(verdict)
            review["candidate_review_origins"][cid] = origin(OUT / f"crosschecks-part-{part:02}.jsonl", OUT / f"crosscheck-packets-part-{part:02}.jsonl", cross[qid]["reviewer"])
        if len(bad_ids) != len(replacements):
            raise ValueError("replacement_count_differs_from_failure_count")
        new_ids = []
        for bad_id, (rank, reason, hardness, dimension) in zip(bad_ids, replacements):
            candidate = next(c for c in rankings[qid]["candidates"] if c["mining"]["rank"] == rank)
            cid = candidate["chunk_id"]
            if cid in review["selected_negative_ids"]:
                raise ValueError("replacement_already_selected")
            old_by_id[cid] = {"chunk_id": cid, "passage_sha256": hashlib.sha256(candidate["passage"].encode()).hexdigest(),
                "label": "negative", "supported_fact_indices": [], "supported_quotes": [], "uncertain": False,
                "needs_external_context": False, "near_topic": True, "reason": reason,
                "hardness_reason": hardness, "confusable_dimension": dimension}
            review["candidate_review_origins"].pop(cid, None)
            review["selected_negative_ids"][review["selected_negative_ids"].index(bad_id)] = cid
            new_ids.append(cid)
        review["candidate_reviews"] = list(old_by_id.values())
        review["root_adjudication_note"] = "Known partial and weak-difficulty pairs remain in the ledger with corrected dispositions; replacements were read by root and require a new independent check."
        reviews[qid] = review
        changed[qid] = new_ids
    for part in range(1, 4):
        ids = [p["question_id"] for p in readjl(REVISION / f"packets-part-{part:02}.jsonl")]
        write_jsonl(REVISION / f"reviews-part-{part:02}.jsonl", [reviews[qid] for qid in ids])
    prepare_crosscheck(REVISION)
    for part in range(1, 4):
        jobs = [{"packet": p, "review_only_chunk_ids": changed[p["question_id"]]} for p in readjl(REVISION / f"crosscheck-packets-part-{part:02}.jsonl") if p["question_id"] in changed]
        write_jsonl(REVISION / f"delta-crosscheck-part-{part:02}.jsonl", jobs)
    write_json(REVISION / "revision-lineage.json", {"schema": "pilot50-hardneg-selection-repair-v2", "copied_immutable_inputs": copied,
        "prior_failed_selection": {"path": (OUT / "selection-revision-required.json").as_posix(), "sha256": digest(OUT / "selection-revision-required.json")},
        "changed_selected_pairs": changed, "replacement_count": 11, "unchanged_selected_pairs": 89,
        "query_fact_or_positive_changes": 0, "reviewer": "Codex /root", "provider_calls": 0})
    return {"revision": REVISION.as_posix(), "replaced_pairs": 11, "new_independent_checks_required": 11}


def integrate_delta():
    lineage = json.loads((REVISION / "revision-lineage.json").read_text(encoding="utf-8"))
    changed = lineage["changed_selected_pairs"]
    for part in range(1, 4):
        old_rows = {r["question_id"]: r for r in readjl(OUT / f"crosschecks-part-{part:02}.jsonl")}
        delta_path = REVISION / f"delta-reviews-part-{part:02}.jsonl"
        delta = {r["question_id"]: r for r in readjl(delta_path)}
        packets = readjl(REVISION / f"crosscheck-packets-part-{part:02}.jsonl")
        expected_delta_ids = {p["question_id"] for p in packets if p["question_id"] in changed}
        if set(delta) != expected_delta_ids:
            raise ValueError("delta_review_question_set_invalid")
        rows = []
        for p in packets:
            qid = p["question_id"]
            if qid not in changed:
                if old_rows[qid]["packet_sha256"] != p["packet_sha256"]:
                    raise ValueError("unchanged_crosscheck_packet_drift")
                rows.append(old_rows[qid])
                continue
            new = delta[qid]
            for key in ("question_id", "packet_sha256", "parent_question_sha256", "fact_revision_sha256"):
                if new.get(key) != p[key]:
                    raise ValueError("delta_review_binding_invalid")
            new_by_id = {r["chunk_id"]: r for r in new["candidate_reviews"]}
            if set(new_by_id) != set(changed[qid]) or len(new_by_id) != len(new["candidate_reviews"]):
                raise ValueError("delta_review_candidate_set_invalid")
            prior_by_id = {r["chunk_id"]: r for r in old_rows[qid]["candidate_reviews"]}
            candidate_reviews, origins = [], {}
            for c in p["candidates"]:
                cid = c["chunk_id"]
                if cid in new_by_id:
                    candidate_reviews.append(new_by_id[cid])
                    origins[cid] = origin(delta_path, REVISION / f"crosscheck-packets-part-{part:02}.jsonl", new["reviewer"])
                else:
                    verdict = prior_by_id[cid]
                    if verdict["label"] != "negative" or verdict["near_topic"] is not True:
                        raise ValueError("cannot_reuse_failed_pair_review")
                    candidate_reviews.append(verdict)
                    origins[cid] = origin(OUT / f"crosschecks-part-{part:02}.jsonl", OUT / f"crosscheck-packets-part-{part:02}.jsonl", old_rows[qid]["reviewer"])
            row = {key: p[key] for key in ("question_id", "packet_sha256", "parent_question_sha256", "fact_revision_sha256")}
            row.update({"schema": "pilot50-hardneg-crosscheck-derived-v2", "reviewer": "Codex /root", "provider_calls": 0,
                "review_mode": "integrated_source_bound_pair_reviews_not_new_model_calls", "candidate_reviews": candidate_reviews,
                "candidate_review_origins": origins})
            rows.append(row)
        write_jsonl(REVISION / f"crosschecks-part-{part:02}.jsonl", rows)
    return {"reused_exact_pair_reviews": 89, "new_pair_reviews": 11, "provider_calls": 0}


def prepare_context_revision():
    if CONTEXT_REVISION.exists():
        raise FileExistsError("immutable_context_revision_exists")
    qid = "unified37-pilot50-045"
    cid = "TT-12-2025-BCA-PART1::dieu_21::khoan_1::diem_b::0166"
    failed = next(r for r in readjl(REVISION / "crosschecks-part-03.jsonl") if r["question_id"] == qid)
    if sum(not r["near_topic"] for r in failed["candidate_reviews"]) != 1:
        raise ValueError("context_repair_requires_exact_known_disagreement")
    write_json(REVISION / "selection-revision-required.json", {"gate": "REVISE_ONE_WEAK_TOPIC_NEGATIVE", "question_id": qid,
        "failed_candidate": "ND-156-2024::dieu_14::khoan_1::diem_a::0059", "next_revision": CONTEXT_REVISION.as_posix(),
        "reason": "Independent reviewer rejects cross-domain declaration duty as too broad; recover a source-bound same-article exchange condition instead.", "provider_calls": 0})
    pool = json.loads((PARENT / "source-pool.json").read_text(encoding="utf-8"))
    source = next(s for s in pool["candidate_units"] if s["chunk_id"] == cid)
    prefix, body = source["passage"].split("\n\n", 1)
    mdpath = Path("data/laws/unified37/v1") / source["selected37_markdown_path"]
    raw = mdpath.read_text(encoding="utf-8")
    headings = list(re.finditer(r"(?m)^(?:#{1,6}\s*)?\u0110i\u1ec1u\s+(\d+)\.[^\n]*", raw))
    i = next(i for i, m in enumerate(headings) if int(m.group(1)) == 21)
    start, end = headings[i].start(), headings[i + 1].start()
    binding = {"chunk_id": cid, "parent_passage_sha256": hashlib.sha256(source["passage"].encode()).hexdigest(),
        "context_prefix": prefix, "body": body, "source_mdpath": str(mdpath), "source_mdhash": digest(mdpath),
        "article_number": 21, "paragraph_number": 1,
        "character_offsets": {"article_start": start, "article_end": end, "prefix_start": raw.find(prefix, start, end), "body_start": raw.find(body, start, end)}}
    CONTEXT_REVISION.mkdir(parents=True)
    for name in ("packets.jsonl", "packets-part-01.jsonl", "packets-part-02.jsonl", "packets-part-03.jsonl", ".gitattributes"):
        (CONTEXT_REVISION / name).write_bytes((REVISION / name).read_bytes())
    write_json(CONTEXT_REVISION / "source-overlays.json", {"schema": "pilot50-exact-parent-child-runtime-binding-v1",
        "parent_pool_sha256": digest(PARENT / "source-pool.json"), "bindings": [binding], "reviewer": "Codex /root", "provider_calls": 0,
        "scope": "Parser/runtime context correction, not OCR text correction or source-law amendment. Original chunk identity, split and raw source stay unchanged."})
    corrected = next(s for s in apply_source_overlays(pool, CONTEXT_REVISION)["candidate_units"] if s["chunk_id"] == cid)
    candidate = candidate_from_source(corrected)
    candidate["passage"] = corrected["runtime_passage_proposed"]
    candidate["mining"] = {"rank": 31, "method": "same_article_parent_child_source_binding_review", "hardness_verified": False,
        "production_retrieval": False, "same_family": True, "same_document": True}
    rankings = readjl(REVISION / "rankings.jsonl")
    next(r for r in rankings if r["question_id"] == qid)["candidates"].append(candidate)
    write_jsonl(CONTEXT_REVISION / "rankings.jsonl", rankings)
    summary = json.loads((REVISION / "mining-summary.json").read_text(encoding="utf-8"))
    summary.update({"safe_source_bodies": summary["safe_source_bodies"] + 1, "source_bound_context_additions": 1,
        "context_caution": "One inherited clause heading was noncontiguous with its child point. Ordered same-article/same-paragraph/page witnesses now verify the composed runtime passage."})
    write_json(CONTEXT_REVISION / "mining-summary.json", summary)
    freeze_mining(CONTEXT_REVISION)
    for part in range(1, 4):
        reviews = readjl(REVISION / f"reviews-part-{part:02}.jsonl")
        if part == 3:
            review = next(r for r in reviews if r["question_id"] == qid)
            review["parent_review_sha256"] = canonical_hash(review)
            old = "ND-156-2024::dieu_14::khoan_1::diem_a::0059"
            old_verdict = next(r for r in review["candidate_reviews"] if r["chunk_id"] == old)
            old_verdict["near_topic"] = False
            old_verdict["hardness_reason"] = "Independent check found only generic declaration duty across unrelated auction and licence regimes; retained as a negative but not a hard example."
            review["selected_negative_ids"][review["selected_negative_ids"].index(old)] = cid
            review["candidate_reviews"].append({"chunk_id": cid, "passage_sha256": hashlib.sha256(candidate["passage"].encode()).hexdigest(),
                "label": "negative", "supported_fact_indices": [], "supported_quotes": [], "uncertain": False,
                "needs_external_context": False, "near_topic": True,
                "reason": "A damaged and unusable driving licence is an eligibility ground for exchange; it does not state the appendix or declaration responsibility when exchanging to a lower class.",
                "hardness_reason": "Both rules govern exchanging the same driving licence in the same article, but damaged-document eligibility differs from the declaration required for a lower class.",
                "confusable_dimension": "licence_exchange_ground_vs_downgrade_declaration"})
            review["context_source_revision"] = digest(CONTEXT_REVISION / "source-overlays.json")
        write_jsonl(CONTEXT_REVISION / f"reviews-part-{part:02}.jsonl", reviews)
    prepare_crosscheck(CONTEXT_REVISION)
    packet = next(p for p in readjl(CONTEXT_REVISION / "crosscheck-packets-part-03.jsonl") if p["question_id"] == qid)
    write_jsonl(CONTEXT_REVISION / "context-crosscheck.jsonl", [{"packet": packet, "review_only_chunk_ids": [cid]}])
    write_json(CONTEXT_REVISION / "revision-lineage.json", {"schema": "pilot50-context-repair-lineage-v3", "parent_revision": REVISION.as_posix(),
        "parent_failed_selection_sha256": digest(REVISION / "selection-revision-required.json"), "changed_selected_pairs": 1,
        "retained_exact_pair_reviews": 99, "source_runtime_context_bindings_added": 1, "query_fact_or_positive_changes": 0,
        "reviewer": "Codex /root", "provider_calls": 0})
    return {"revision": str(CONTEXT_REVISION), "new_pair": cid, "remaining_independent_checks": 1}


def integrate_context_review():
    qid = "unified37-pilot50-045"
    delta_path = CONTEXT_REVISION / "context-review.jsonl"
    delta = readjl(delta_path)
    if len(delta) != 1 or delta[0]["question_id"] != qid or len(delta[0]["candidate_reviews"]) != 1:
        raise ValueError("one_context_review_required")
    for part in range(1, 4):
        old = {r["question_id"]: r for r in readjl(REVISION / f"crosschecks-part-{part:02}.jsonl")}
        rows = []
        for p in readjl(CONTEXT_REVISION / f"crosscheck-packets-part-{part:02}.jsonl"):
            if p["question_id"] != qid:
                if old[p["question_id"]]["packet_sha256"] != p["packet_sha256"]:
                    raise ValueError("retained_context_packet_drift")
                rows.append(old[p["question_id"]])
                continue
            changed = delta[0]
            for key in ("packet_sha256", "parent_question_sha256", "fact_revision_sha256"):
                if changed[key] != p[key]:
                    raise ValueError("new_context_review_binding_failed")
            new_cid = changed["candidate_reviews"][0]["chunk_id"]
            verdicts, origins = [], {}
            original_cross = next(r for r in readjl(OUT / "crosschecks-part-03.jsonl") if r["question_id"] == qid)
            for c in p["candidates"]:
                cid = c["chunk_id"]
                if cid == new_cid:
                    verdicts.extend(changed["candidate_reviews"])
                    origins[cid] = origin(delta_path, CONTEXT_REVISION / "crosscheck-packets-part-03.jsonl", changed["reviewer"])
                else:
                    verdicts.append(next(r for r in original_cross["candidate_reviews"] if r["chunk_id"] == cid))
                    origins[cid] = origin(OUT / "crosschecks-part-03.jsonl", OUT / "crosscheck-packets-part-03.jsonl", original_cross["reviewer"])
            row = {k: p[k] for k in ("question_id", "packet_sha256", "parent_question_sha256", "fact_revision_sha256")}
            row.update({"reviewer": "Codex /root", "provider_calls": 0, "candidate_reviews": verdicts,
                "candidate_review_origins": origins, "review_mode": "exact_pair_provenance_integration"})
            rows.append(row)
        write_jsonl(CONTEXT_REVISION / f"crosschecks-part-{part:02}.jsonl", rows)
    return {"retained_pair_reviews": 99, "new_context_pair_reviews": 1}


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument("action", choices=["prepare", "integrate", "context-prepare", "context-integrate"])
    args = parser.parse_args()
    function = {"prepare": prepare_revision, "integrate": integrate_delta,
        "context-prepare": prepare_context_revision, "context-integrate": integrate_context_review}[args.action]
    print(json.dumps(function()))
