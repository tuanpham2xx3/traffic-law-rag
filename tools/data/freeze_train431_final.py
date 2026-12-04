"""Freeze TRAIN431 with four independently reviewed scope repairs and 11 mined negatives."""
from __future__ import annotations

import hashlib
import json
from collections import Counter
from pathlib import Path

from tokenizers import Tokenizer

from tools.data.all33_answer_units import ROOT, load_jsonl, write_stage

V3 = ROOT / "reports/train432-pretrain-v3"
HANDOFF = ROOT / "reports/train432-pretrain-v1/07-audited-stop-handoff"
SAFE_V1 = V3 / "06-safe-training-data-v1"
ORIGINAL_TRAIN = ROOT / "reports/train432-missing12-source-relative-v1/train.jsonl"
PROPOSAL = V3 / "02-semantic-repair-proposal-v2"
REVIEWED = V3 / "03-reviewed-training-data/train.jsonl"
TOKENIZER = ROOT / "reports/train332-colab-v2/tokenizer/tokenizer.json"
REVIEWS = ROOT / "reports/train432-pretrain-v1/reviews"
OUT = V3 / "06-safe-training-data-v3"


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def objsha(value: object) -> str:
    return sha(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8"))


def verify_stage(directory: Path) -> dict:
    manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
    for item in manifest["files"]:
        if sha((directory / item["path"]).read_bytes()) != item["sha256"]:
            raise ValueError(f"stage_hash_mismatch:{directory}:{item['path']}")
    return manifest


def negative_receipts() -> dict[tuple[str, str], list[str]]:
    result: dict[tuple[str, str], list[str]] = {}
    for path in sorted(REVIEWS.glob("reviewer-*.jsonl")) + [REVIEWS / "repair-review.jsonl"]:
        for row in load_jsonl(path):
            for item in row.get("negative_reviews", []):
                result.setdefault((row["query_id"], item.get("visible_sha256", "")), []).append(item.get("verdict", ""))
    return result


def build() -> dict:
    verify_stage(SAFE_V1)
    verify_stage(PROPOSAL)
    verify_stage(V3 / "03-reviewed-training-data")
    rows = load_jsonl(SAFE_V1 / "questions.jsonl")
    original_train = load_jsonl(ORIGINAL_TRAIN)
    pairs = load_jsonl(SAFE_V1 / "train-pairs.jsonl")
    proposals = load_jsonl(PROPOSAL / "proposals.jsonl")
    reviews = load_jsonl(PROPOSAL / "independent-review.jsonl")
    if len(rows) != 431 or len(pairs) != 1338:
        raise ValueError("safe_v1_count_mismatch")
    q_by_id = {q["id"]: q for q in rows}
    original_by_id = {q["id"]: q for q in original_train}
    proposal_by_id = {p["query_id"]: p for p in proposals}
    expected_targets = {"wave6-train-040", "wave6-train-041", "wave6-train-049", "wave8b-035"}
    if set(proposal_by_id) != expected_targets:
        raise ValueError("semantic_repair_target_set_mismatch")

    review_by_pair = {}
    review_by_context = {}
    for r in reviews:
        key = (r["query_id"], r["candidate_kind"], r["passage_sha256"])
        if key in review_by_pair:
            raise ValueError(f"duplicate_scope_repair_review:{key}")
        review_by_pair[key] = r
        if r.get("source_context_sha256"):
            review_by_context[(r["query_id"], r["candidate_kind"], r["source_context_sha256"])] = r
    tok = Tokenizer.from_file(str(TOKENIZER))
    tok.no_truncation()
    tok.no_padding()
    input_neg = negative_receipts()
    mined_rows = []
    mined_src = {r["id"]: r for r in load_jsonl(REVIEWED)}
    for q in mined_src.values():
        for c in q.get("candidates", []):
            if c.get("mining_kind") == "runtime_bm25_bounded_train_pool_reviewed_zero_fact":
                if q["id"] not in q_by_id or q["id"] in expected_targets:
                    raise ValueError(f"mined_query_not_in_safe_handoff_or_scope_changed:{q['id']}")
                base = q_by_id[q["id"]]
                if q["query"] != base["query"] or q["required_facts"] != base["required_facts"]:
                    raise ValueError(f"mined_query_fact_mismatch:{q['id']}")
                receipt = c.get("review_receipt") or {}
                if receipt.get("verdict") != "PASS_ZERO_FACT" or receipt.get("supported_fact_indices") != []:
                    raise ValueError(f"mined_negative_receipt_invalid:{q['id']}")
                if c.get("split") != "train" or c.get("label") != 0.0:
                    raise ValueError(f"mined_candidate_not_train_negative:{q['id']}")
                mined_rows.append((q, c))
    if len(mined_rows) != 11 or len({q["id"] for q, _ in mined_rows}) != 11:
        raise ValueError("expected_11_unique_train_only_mined_negatives")

    # Apply only the four source-bound repairs whose independent receipt passed.
    repaired_questions = []
    split_normalized = 0
    for q in rows:
        qid = q["id"]
        out = dict(q)
        admitted = original_by_id.get(qid)
        if not admitted or admitted.get("train_admitted") is not True:
            raise ValueError(f"missing_admitted_train_lineage:{qid}")
        existing_split = out.get("split") or out.get("current_split") or out.get("target_split")
        admitted_split = admitted.get("current_split") or admitted.get("target_split") or "train"
        if existing_split not in (None, "train") or admitted_split != "train":
            raise ValueError(f"handoff_question_not_train:{qid}:{existing_split}:{admitted_split}")
        if existing_split is None:
            split_normalized += 1
        out["split"] = "train"
        out["split_assignment_provenance"] = "audited_train_handoff; original admitted train record is present in pinned train.jsonl and train_admitted=true"
        if qid not in expected_targets:
            repaired_questions.append(out)
            continue
        p = proposal_by_id[qid]
        passage_hash = p["proposed_source_context_sha256"]
        positive_review = review_by_context.get((qid, "positive", passage_hash))
        if not positive_review or positive_review.get("verdict") != "SUPPORTS_ALL":
            raise ValueError(f"scope_positive_not_independently_approved:{qid}")
        if positive_review.get("source_file_sha256") != p["source_file_sha256"] or positive_review.get("source_context_sha256") != passage_hash:
            raise ValueError(f"scope_positive_review_source_binding_mismatch:{qid}")
        out["query"] = p["proposed_query"]
        out["required_facts"] = p["proposed_required_facts"]
        out["positive_passage"] = p["proposed_source_context"]
        out["scope_repair"] = {
            "proposal_sha256": objsha(p), "independent_receipt_sha256": objsha(positive_review),
            "source_id": p["source_id"], "source_file_sha256": p["source_file_sha256"],
            "source_char_start": p["source_char_start"], "source_char_end": p["source_char_end"],
            "source_context_sha256": passage_hash,
            "reason": "Standalone query explicitly names the amended permit/application scope or the exact license-rank transition.",
        }
        out["input_handoff_record_sha256"] = p["handoff_record_sha256"]
        repaired_questions.append(out)
    repaired_by_id = {q["id"]: q for q in repaired_questions}

    out_pairs = []
    matched_old_receipts = set()
    corrected_negative_reviews = 0
    for p in pairs:
        qid = p["query_id"]
        q = repaired_by_id[qid]
        text = p["passage"]
        label = float(p["label"])
        kind = "audited_handoff_positive" if label == 1.0 else "audited_handoff_negative"
        extra = {}
        if qid in expected_targets:
            proposal = proposal_by_id[qid]
            if label == 1.0:
                text = proposal["proposed_source_context"]
                receipt = review_by_context[(qid, "positive", proposal["proposed_source_context_sha256"])]
                extra["review_receipt_sha256"] = objsha(receipt)
                extra["source_file_sha256"] = proposal["source_file_sha256"]
                kind = "independently_reviewed_scope_repair_positive"
            else:
                h = sha(text.encode("utf-8"))
                receipt = review_by_pair.get((qid, "proposed_negative", h))
                if not receipt or receipt.get("verdict") != "ZERO_FACT" or receipt.get("supported_fact_indices") != []:
                    raise ValueError(f"corrected_query_negative_not_independently_zero_fact:{qid}")
                extra["review_receipt_sha256"] = objsha(receipt)
                corrected_negative_reviews += 1
                kind = "independently_rechecked_scope_repair_negative"
        elif label == 0.0:
            lineage = q.get("lineage") or {}
            rid = lineage.get("original_query_id") or lineage.get("parent_question_id") or qid
            key = (rid, sha(text.encode("utf-8")))
            verdicts = input_neg.get(key, [])
            if not verdicts or any(v != "PASS_ZERO_FACT" for v in verdicts):
                raise ValueError(f"handoff_negative_receipt_mismatch:{qid}")
            matched_old_receipts.add(key)
            extra["negative_receipt_sha256"] = sha("|".join(verdicts).encode("utf-8"))
        n = len(tok.encode(q["query"], text).ids)
        if not text or n > 384:
            raise ValueError(f"invalid_training_pair:{qid}:{n}")
        out_pairs.append({
            "pair_id": "pair::" + sha((qid + "\0" + str(label) + "\0" + text).encode("utf-8"))[:24],
            "query_id": qid, "query": q["query"], "passage": text, "label": label,
            "canonical_family": q.get("canonical_family") or (q.get("candidates") or [{}])[0].get("canonical_family"),
            "split": "train", "pair_tokens": n, "visible_passage_sha256": sha(text.encode("utf-8")),
            "mining_kind": kind, **extra,
        })

    for q, c in mined_rows:
        qid = q["id"]
        base = repaired_by_id[qid]
        text = c["passage"]
        n = len(tok.encode(base["query"], text).ids)
        if n > 384:
            raise ValueError(f"mined_pair_exceeds_384:{qid}:{n}")
        receipt = c["review_receipt"]
        out_pairs.append({
            "pair_id": "pair::" + sha((qid + "\0mined\0" + text).encode("utf-8"))[:24],
            "query_id": qid, "query": base["query"], "passage": text, "label": 0.0,
            "canonical_family": c["canonical_family"], "split": "train", "pair_tokens": n,
            "visible_passage_sha256": sha(text.encode("utf-8")),
            "mining_kind": "runtime_bm25_train_pool_independently_reviewed_zero_fact",
            "review_receipt": receipt,
            "consumed_train_source_receipts": c.get("consumed_train_source_receipts", []),
        })
    counts = Counter(p["label"] for p in out_pairs)
    if len(out_pairs) != 1349 or counts != Counter({1.0: 431, 0.0: 918}):
        raise ValueError(f"final_pair_counts_changed:{len(out_pairs)}:{dict(counts)}")
    if len(matched_old_receipts) != 899:
        # 907 original reviewed negatives less 8 negatives re-reviewed under repaired scope.
        raise ValueError(f"original_negative_receipt_matches_changed:{len(matched_old_receipts)}")
    if len({p["pair_id"] for p in out_pairs}) != len(out_pairs):
        raise ValueError("pair_id_collision")

    summary = {
        "gate": "PASS_FINAL_TRAIN431_SOURCE_RELATIVE_DERIVATIVE_INTEGRITY",
        "questions": len(repaired_questions), "pairs": len(out_pairs),
        "positive_pairs": int(counts[1.0]), "negative_pairs": int(counts[0.0]),
        "scope_repaired_questions_independently_reviewed": sorted(expected_targets),
        "scope_repaired_positive_receipts": 4,
        "scope_repaired_negative_receipts": corrected_negative_reviews,
        "original_negative_receipts_matched": len(matched_old_receipts),
        "runtime_mined_zero_fact_negatives": len(mined_rows),
        "queries_with_runtime_mined_negative": len({q["id"] for q, _ in mined_rows}),
        "runtime_mined_coverage_fraction": round(len({q["id"] for q, _ in mined_rows}) / len(repaired_questions), 6),
        "explicit_train_split_rows": sum(q.get("split") == "train" for q in repaired_questions),
        "split_fields_normalized_from_handoff": split_normalized,
        "max_pair_tokens": max(p["pair_tokens"] for p in out_pairs),
        "tokenizer_sha256": sha(TOKENIZER.read_bytes()),
        "quarantined_question_ids": ["next50-026"],
        "train_admitted": False, "model_training_authorized": False, "current_law_certified": False,
        "limitations": [
            "Source-relative reviewed data only; no current-law certification.",
            "One original query remains quarantined and is excluded.",
            "Runtime mined negatives cover only the reviewed 11-query capacity; the 70% hard-negative target is advisory and is not met.",
            "Evaluation and final readiness gates still apply; this package itself does not authorize training.",
        ],
    }
    inputs = [
        SAFE_V1 / "manifest.json", SAFE_V1 / "questions.jsonl", SAFE_V1 / "train-pairs.jsonl", ORIGINAL_TRAIN,
        PROPOSAL / "manifest.json", PROPOSAL / "proposals.jsonl", PROPOSAL / "independent-review.jsonl",
        HANDOFF / "manifest.json", HANDOFF / "quarantine.jsonl", REVIEWED, TOKENIZER,
        *sorted(REVIEWS.glob("reviewer-*.jsonl")), REVIEWS / "repair-review.jsonl", Path(__file__),
    ]
    write_stage(OUT, {
        "questions.jsonl": repaired_questions,
        "train-pairs.jsonl": out_pairs,
        "quarantine.jsonl": load_jsonl(HANDOFF / "quarantine.jsonl"),
        "summary.json": summary,
    }, schema="train431-final-source-relative-v1", inputs=inputs, passed=True)
    return summary


if __name__ == "__main__":
    print(json.dumps(build(), ensure_ascii=False, indent=2))
