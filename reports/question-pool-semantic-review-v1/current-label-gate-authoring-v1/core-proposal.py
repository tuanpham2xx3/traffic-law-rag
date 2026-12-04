"""
question_pool_current_label_gate.py

Strict current-label gate adapter. Preverified receipt proof required from orchestrator.
This module does NOT prove receipt integrity independently; proof_verified=True is trusted
from pre-verified orchestration input only.
"""

from question_pool_campaign import digest, sha
from semantic_review import capture, verify_packet_integrity
from negative_review import adjudicate_negative

GENERATION_REVIEWER = "router-sonnet-9"
MODULE_VERSION = "current_label_gate_v1"

_VERDICT_LABELS = {"aggregate", "none", "full", "partial"}
_SPLIT_ELIGIBLE = "eligible_pending_current_label_gate"
_SPLIT_QUARANTINE = "quarantined_source_relation"


def _get_passage(job):
    for k in ("candidate_passage_visible", "candidate_visible"):
        if k in job:
            return job[k]
    c = job.get("candidate")
    if isinstance(c, dict):
        return c.get("passage", "")
    return ""


def _get_source(job):
    if "candidate_source" in job:
        return job["candidate_source"]
    c = job.get("candidate")
    if isinstance(c, dict):
        return c.get("source", {})
    return {}


def _normalize_facts(rf):
    if not rf:
        raise ValueError("MALFORMED_REQUIRED_FACTS: required_facts empty")
    if isinstance(rf[0], str):
        return rf
    if isinstance(rf[0], dict):
        out = []
        for f in rf:
            v = f.get("fact") or f.get("text") or f.get("value")
            if not v:
                raise ValueError("MALFORMED_REQUIRED_FACTS: fact dict missing text key")
            out.append(v)
        return out
    raise ValueError("MALFORMED_REQUIRED_FACTS: unsupported fact type")


def _extract_verdict(review):
    v = review.get("verdict")
    if v is None:
        label = review.get("label")
        support = review.get("support")
        indices = review.get("indices")
        uncertain = review.get("uncertain")
        needs_ext = review.get("needs_external_context")
        if label is not None:
            return {"label": label, "support": support, "indices": indices,
                    "uncertain": uncertain, "needs_external_context": needs_ext}
        return None
    if isinstance(v, str):
        return {"label": v, "support": None, "indices": [], "uncertain": False,
                "needs_external_context": False}
    return v


def validate_current(positive, job, review, tokenizer):
    job_id = job.get("id")
    if not job_id:
        raise ValueError("MALFORMED_JOB: missing id")
    query_id = job.get("query_id")
    if not query_id:
        raise ValueError("MALFORMED_JOB: missing query_id")
    query = job.get("query")
    if not query:
        raise ValueError("MALFORMED_JOB: missing query")
    fact_rev = job.get("fact_revision_sha256")
    if not fact_rev:
        raise ValueError("MALFORMED_JOB: missing fact_revision_sha256")
    raw_facts = job.get("required_facts")
    fact_strings = _normalize_facts(raw_facts)
    passage = _get_passage(job)
    if not passage:
        raise ValueError("MALFORMED_JOB: missing candidate passage")
    source = _get_source(job)
    if not isinstance(source, dict):
        raise ValueError("MALFORMED_SOURCE: source must be dict")
    split = source.get("split")
    if split and split != "train":
        raise ValueError("MALFORMED_SOURCE: split must be train if present")
    if source.get("protected") is True:
        raise ValueError("MALFORMED_SOURCE: protected must be False if present")
    family = source.get("family", "")
    group = source.get("group", "")
    if source and (not family or not group):
        raise ValueError("MALFORMED_SOURCE: family and group must be nonempty")
    if not review.get("proof_verified") is True:
        raise ValueError("RECEIPT_PROOF_REQUIRED: proof_verified must be strict True")
    proof_sha = review.get("proof_sha256", "")
    if not proof_sha:
        raise ValueError("RECEIPT_PROOF_REQUIRED: proof_sha256 nonempty required")
    rev_id = review.get("id") or review.get("candidate_id")
    if not rev_id:
        raise ValueError("MALFORMED_REVIEW: missing id or candidate_id")
    rev_fact_rev = review.get("fact_revision_sha256")
    if rev_fact_rev and rev_fact_rev != fact_rev:
        raise ValueError("BIND_MISMATCH: fact_revision_sha256 mismatch")
    job_digest = digest(job)
    projected = job.get("projected_packet_sha256")
    if "packet_sha256" in job:
        pd = verify_packet_integrity(job)
        if pd != job.get("packet_sha256"):
            raise ValueError("PACKET_INTEGRITY_FAIL: job packet_sha256 mismatch")
    rev_packet = review.get("packet_sha256") or review.get("job_sha256")
    if rev_packet:
        if rev_packet != job_digest and rev_packet != projected:
            raise ValueError("BIND_MISMATCH: review packet binding does not match job digest")
    pos_facts = _normalize_facts(positive.get("required_facts", []))
    if pos_facts != fact_strings:
        raise ValueError("FACT_MISMATCH: review facts do not match current positive facts")
    pos_query = positive.get("query", "")
    if pos_query != query:
        raise ValueError("QUERY_MISMATCH: positive query does not match job query")
    pos_rev = positive.get("fact_revision_sha256", "")
    if pos_rev != fact_rev:
        raise ValueError("REV_MISMATCH: positive fact_revision_sha256 mismatch")
    cap = capture(query, passage)
    visible_sha = sha(query + passage)
    pair_tokens = len(tokenizer.encode(query + " " + passage))
    verify_packet_integrity(positive)
    verdict = _extract_verdict(review)
    if verdict is None:
        raise ValueError("MALFORMED_REVIEW: no verdict found")
    label = verdict.get("label")
    if label not in _VERDICT_LABELS and label != "negative":
        raise ValueError(f"MALFORMED_VERDICT: unsupported label {label!r}")
    indices = verdict.get("indices") or []
    uncertain = verdict.get("uncertain")
    needs_ext = verdict.get("needs_external_context")
    if not isinstance(uncertain, bool):
        raise ValueError("MALFORMED_VERDICT: uncertain must be strict bool")
    if not isinstance(needs_ext, bool):
        raise ValueError("MALFORMED_VERDICT: needs_external_context must be strict bool")
    reason = verdict.get("support") or verdict.get("reason") or ""
    if not reason:
        raise ValueError("MALFORMED_VERDICT: reason/support must be nonempty")
    if label == "negative":
        if not isinstance(indices, list) or indices:
            raise ValueError("MALFORMED_VERDICT: negative label requires empty indices")
        verified_neg = adjudicate_negative(verdict)
        label_out = "negative"
    else:
        for i in indices:
            if isinstance(i, bool) or not isinstance(i, int):
                raise ValueError("MALFORMED_VERDICT: indices must be int not bool")
        if len(indices) != len(set(indices)):
            raise ValueError("MALFORMED_VERDICT: duplicate indices")
        n = len(fact_strings)
        for i in indices:
            if i < 0 or i >= n:
                raise ValueError(f"MALFORMED_VERDICT: index {i} out of range")
        if label == "partial" and not indices:
            raise ValueError("MALFORMED_VERDICT: partial requires nonempty indices")
        if label == "none" and indices:
            raise ValueError("MALFORMED_VERDICT: none requires empty indices")
        if label == "full" and not indices:
            raise ValueError("MALFORMED_VERDICT: full requires nonempty indices")
        verified_neg = False
        label_out = label
    reviewer = review.get("independent_decision", GENERATION_REVIEWER)
    return {
        "id": rev_id, "query_id": query_id, "label": label_out,
        "verified_negative": verified_neg, "visible_sha256": visible_sha,
        "pair_tokens": pair_tokens, "fact_revision_sha256": fact_rev,
        "canonical_family": family, "source_group": group,
        "reviewer": reviewer, "proof_sha256": proof_sha,
    }


def aggregate(positives, splitproofs, candidates, independent_pending, independent_failures):
    pos_map = {k: v for k, v in positives.items()}
    proof_map = {k: v for k, v in splitproofs.items()}
    if set(pos_map.keys()) != set(proof_map.keys()):
        raise ValueError("BIJECTION_ERROR: positives and splitproofs keys must match exactly")
    for pid, pos in pos_map.items():
        ph = sha(str(pos))
        pr = proof_map[pid]
        if pr.get("row_hash") and pr["row_hash"] != ph:
            raise ValueError(f"ROW_HASH_MISMATCH: positive {pid}")
    seen_candidate_ids = set()
    query_negatives = {}
    eligible = []
    quarantined = []
    deficit_ids = []
    per_question = {}
    candidate_query_ids = set(c.get("query_id") for c in candidates if c.get("query_id"))
    for c in candidates:
        cid = c.get("id")
        if not cid:
            raise ValueError("UNKNOWN_CANDIDATE: missing id")
        if cid in seen_candidate_ids:
            raise ValueError(f"DUPLICATE_CANDIDATE_ID: {cid}")
        seen_candidate_ids.add(cid)
        qid = c.get("query_id")
        if qid not in pos_map and qid not in candidate_query_ids:
            raise ValueError(f"UNKNOWN_CANDIDATE_QUERY: {qid}")
        disp = proof_map.get(cid, {}).get("disposition", _SPLIT_ELIGIBLE)
        row = dict(c)
        row["disposition"] = disp
        if disp == _SPLIT_QUARANTINE:
            quarantined.append(row)
        else:
            eligible.append(row)
        if c.get("label") == "negative" or c.get("verified_negative"):
            vsha = c.get("visible_sha256", "")
            if qid not in query_negatives:
                query_negatives[qid] = {}
            if vsha not in query_negatives[qid]:
                query_negatives[qid][vsha] = []
            query_negatives[qid][vsha].append(cid)
    for qid in pos_map:
        negs = query_negatives.get(qid, {})
        deduped = list(negs.keys())
        neg_ids = [ids[0] for ids in negs.values()]
        not_recert = [cid for sha_k, ids in negs.items() for cid in ids[1:]]
        per_question[qid] = {
            "distinct_negative_count": len(deduped),
            "negative_ids": neg_ids,
            "source_runtime_not_recertified_warning": not_recert,
        }
        elig_for_q = [r for r in eligible if r.get("query_id") == qid]
        if len(elig_for_q) < 2:
            deficit_ids.append(qid)
    status = "PASS_LABEL_TOKEN_SPLIT_PREPARATION_ONLY"
    if independent_failures:
        status = "STOP_INDEPENDENT_FAILURE_AUDIT_REQUIRED"
    elif independent_pending:
        status = "CONTINUE_INDEPENDENT_REVIEW"
    elif deficit_ids:
        status = "STOP_LABEL_DEFICITS"
    return {
        "status": status,
        "summary": {
            "total": len(candidates),
            "eligible": len(eligible),
            "quarantine": len(quarantined),
            "prepared": len(eligible),
            "deficit_ids": deficit_ids,
            "pending_count": len(independent_pending),
            "failure_count": len(independent_failures),
            "train_admitted": False,
            "label_stage_passed": status == "PASS_LABEL_TOKEN_SPLIT_PREPARATION_ONLY",
        },
        "per_question": per_question,
        "eligible": eligible,
        "quarantined": quarantined,
    }
