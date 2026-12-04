"""Freeze an exact, quarantined TRAIN derivative from the audited 431-row handoff.

This verifies structural integrity and existing source-bound review receipts only.
It does not admit data or authorize model training.
"""
from __future__ import annotations

import hashlib
import json
from collections import Counter
from pathlib import Path

from tokenizers import Tokenizer

from tools.data.all33_answer_units import ROOT, load_jsonl, write_stage


HANDOFF = ROOT / "reports/train432-pretrain-v1/07-audited-stop-handoff"
REVIEWS = ROOT / "reports/train432-pretrain-v1/reviews"
TOKENIZER = ROOT / "reports/train332-colab-v2/tokenizer/tokenizer.json"
OUT = ROOT / "reports/train432-pretrain-v3/06-safe-training-data-v1"


def sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def answer_passage(row: dict) -> str:
    if isinstance(row.get("positive"), dict):
        return row["positive"].get("passage", "")
    if row.get("positive_passage"):
        return row["positive_passage"]
    for c in row.get("candidates", []):
        if c.get("label") == "positive" or c.get("id") == row.get("id"):
            return c.get("passage", "")
    return ""


def negative_receipts() -> dict[tuple[str, str], list[str]]:
    found: dict[tuple[str, str], list[str]] = {}
    for path in sorted(REVIEWS.glob("reviewer-*.jsonl")) + [REVIEWS / "repair-review.jsonl"]:
        for row in load_jsonl(path):
            for review in row.get("negative_reviews", []):
                key = (row["query_id"], review.get("visible_sha256", ""))
                found.setdefault(key, []).append(review.get("verdict", ""))
    return found


def build() -> dict:
    handoff_manifest = json.loads((HANDOFF / "manifest.json").read_text(encoding="utf-8"))
    for item in handoff_manifest["files"]:
        actual = hashlib.sha256((HANDOFF / item["path"]).read_bytes()).hexdigest()
        if actual != item["sha256"]:
            raise ValueError(f"handoff_hash_mismatch:{item['path']}")

    questions = load_jsonl(HANDOFF / "questions-content-reviewed.jsonl")
    pairs = load_jsonl(HANDOFF / "pairs-content-reviewed.jsonl")
    quarantine = load_jsonl(HANDOFF / "quarantine.jsonl")
    q_by_id = {q["id"]: q for q in questions}
    if len(questions) != 431 or len(q_by_id) != 431:
        raise ValueError("expected_431_unique_reviewed_questions")
    if len(pairs) != 1338:
        raise ValueError("expected_1338_handoff_pairs")
    if len(quarantine) != 1 or quarantine[0].get("query_id") != "next50-026":
        raise ValueError("unexpected_quarantine_set")
    if "next50-026" in q_by_id:
        raise ValueError("quarantined_question_included")

    counts = Counter(float(p["label"]) for p in pairs)
    if counts != Counter({1.0: 431, 0.0: 907}):
        raise ValueError(f"unexpected_label_counts:{dict(counts)}")
    tok = Tokenizer.from_file(str(TOKENIZER))
    tok.no_truncation()
    tok.no_padding()
    receipts = negative_receipts()
    review_ids = {}
    for q in questions:
        lineage = q.get("lineage") or {}
        review_ids[q["id"]] = lineage.get("original_query_id") or lineage.get("parent_question_id") or q["id"]

    token_counts = []
    used_negative_receipts = set()
    positive_by_id = Counter()
    for pair in pairs:
        qid = pair["query_id"]
        if qid not in q_by_id:
            raise ValueError(f"pair_unknown_question:{qid}")
        q = q_by_id[qid]
        if pair.get("query") != q.get("query"):
            raise ValueError(f"pair_query_mismatch:{qid}")
        if float(pair["label"]) == 1.0:
            positive_by_id[qid] += 1
            if pair.get("passage") != answer_passage(q):
                raise ValueError(f"positive_passage_mismatch:{qid}")
        else:
            key = (review_ids[qid], sha(pair["passage"]))
            verdicts = receipts.get(key, [])
            if not verdicts or any(v != "PASS_ZERO_FACT" for v in verdicts):
                raise ValueError(f"negative_missing_zero_fact_receipt:{qid}:{key[1]}")
            if key in used_negative_receipts:
                raise ValueError(f"negative_receipt_reused:{qid}:{key[1]}")
            used_negative_receipts.add(key)
        n = len(tok.encode(pair["query"], pair["passage"]).ids)
        if n > 384:
            raise ValueError(f"pair_exceeds_384_tokens:{qid}:{n}")
        token_counts.append(n)

    if set(positive_by_id) != set(q_by_id) or any(v != 1 for v in positive_by_id.values()):
        raise ValueError("each_question_must_have_exactly_one_positive")
    if len(used_negative_receipts) != 907:
        raise ValueError("negative_receipt_count_mismatch")
    if any(q.get("current_law_certified") is True for q in questions):
        raise ValueError("unexpected_current_law_claim")

    # Keep the original question objects verbatim at the JSON value level;
    # materialize a model-ready pair table from the exact reviewed handoff rows.
    pair_rows = []
    for pair in pairs:
        q = q_by_id[pair["query_id"]]
        pair_rows.append({
            "pair_id": "pair::" + hashlib.sha256(
                (pair["query_id"] + "\0" + str(pair["label"]) + "\0" + pair["passage"]).encode("utf-8")
            ).hexdigest()[:24],
            "query_id": pair["query_id"], "query": pair["query"],
            "passage": pair["passage"], "label": float(pair["label"]),
            "canonical_family": q.get("canonical_family") or (q.get("candidates") or [{}])[0].get("canonical_family"),
            "split": "train", "pair_tokens": len(tok.encode(pair["query"], pair["passage"]).ids),
            "visible_passage_sha256": sha(pair["passage"]),
        })
    if len({r["pair_id"] for r in pair_rows}) != len(pair_rows):
        raise ValueError("pair_id_collision")

    summary = {
        "gate": "PASS_EXACT_AUDITED_HANDOFF_DERIVATIVE_INTEGRITY",
        "questions": len(questions), "pairs": len(pair_rows),
        "positive_pairs": int(counts[1.0]), "negative_pairs": int(counts[0.0]),
        "negative_zero_fact_receipts_matched": len(used_negative_receipts),
        "quarantined_question_ids": ["next50-026"],
        "max_pair_tokens": max(token_counts), "tokenizer_sha256": hashlib.sha256(TOKENIZER.read_bytes()).hexdigest(),
        "input_is_audited_content_handoff_not_admission": True,
        "train_admitted": False, "model_training_authorized": False,
        "current_law_certified": False,
        "limitations": [
            "This derivative preserves the exact 431-question audited handoff; it does not repair the quarantined row.",
            "Source-relative content review is not current-law certification.",
            "Training remains blocked until evaluation pools, isolation, and the final readiness gate pass.",
        ],
    }
    write_stage(OUT, {
        "questions.jsonl": questions,
        "train-pairs.jsonl": pair_rows,
        "quarantine.jsonl": quarantine,
        "summary.json": summary,
    }, schema="train431-safe-handoff-derivative-v1",
       inputs=[HANDOFF / "manifest.json", HANDOFF / "questions-content-reviewed.jsonl",
               HANDOFF / "pairs-content-reviewed.jsonl", HANDOFF / "quarantine.jsonl",
               *sorted(REVIEWS.glob("reviewer-*.jsonl")), REVIEWS / "repair-review.jsonl", TOKENIZER, Path(__file__)],
       passed=True)
    return summary


if __name__ == "__main__":
    print(json.dumps(build(), ensure_ascii=False, indent=2))
