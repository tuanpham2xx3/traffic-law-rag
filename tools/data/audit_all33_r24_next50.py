"""Screen new drafts against TRAIN332; record actual overlap without admission."""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from tools.data.all33_answer_units import ROOT, load_jsonl, write_stage

PARENT = ROOT / "reports/all33-r24-next50-question-draft-v1"
OUT = ROOT / "reports/all33-r24-next50-question-audit-v1"
TRAIN = ROOT / "reports/train332-freeze-v1/train.jsonl"
KNOWN_OVERLAPS = {
    "008": ("amendment-wave-016", "Same operative fact: cargo must not shift or fall during transport."),
    "010": ("s500_0077", "Same conditions and 100-percent reinspection fee rule."),
    "017": ("wave-b-09", "Same decree scope and the two budget revenue sources."),
    "023": ("authoring-wave-09", "Same death-within-30-days and no-confirmation-decision cancellation condition."),
    "037": ("wave-b-10", "Same Ministry of Public Security entitlement to auction revenue after budget payment."),
}


def main() -> None:
    questions, train = load_jsonl(PARENT / "questions.jsonl"), load_jsonl(TRAIN)
    texts = [q["question"] + " " + q["expected_answer"] for q in questions]
    texts += [q.get("query", "") + " " + " ".join(f.get("fact", "") for f in q.get("required_facts", [])) for q in train]
    matrix = TfidfVectorizer(analyzer="char", ngram_range=(3, 5)).fit_transform(texts)
    similarities = cosine_similarity(matrix[:len(questions)], matrix[len(questions):])
    train_by_id = {q["id"]: q for q in train}
    receipts = []
    for question, scores in zip(questions, similarities):
        nearest = [int(index) for index in scores.argsort()[-3:][::-1]]
        suffix = question["id"].rsplit("-", 1)[-1]
        overlap = KNOWN_OVERLAPS.get(suffix)
        if overlap and overlap[0] not in train_by_id:
            raise ValueError("missing_reviewed_train_witness:" + overlap[0])
        receipts.append({
            "question_id": question["id"],
            "nearest_train_candidates": [
                {"id": train[index]["id"], "similarity": float(scores[index]),
                 "query": train[index].get("query"), "required_facts": train[index].get("required_facts", [])}
                for index in nearest
            ],
            "verdict": "HOLD_EXISTING_TRAIN_FACT_OVERLAP" if overlap else "NO_CONFIRMED_OVERLAP_IN_NEAREST_THREE",
            "confirmed_existing_train_id": overlap[0] if overlap else None,
            "reason": overlap[1] if overlap else "Root read the three nearest TRAIN question/fact records; exhaustive semantic novelty is not certified.",
            "reviewer": "Codex /root", "independent_review": False,
            "exhaustive_similarity_screen_train_queries": len(train),
            "exhaustive_semantic_review": False,
            "train_admitted": False,
        })
    summary = {
        "gate": "HOLD_NOT_TRAIN_READY",
        "questions_authored": len(questions),
        "comparison_train_queries": len(train),
        "reviewed_nearest_neighbor_pairs": 3 * len(questions),
        "novelty_dispositions": dict(Counter(r["verdict"] for r in receipts)),
        "confirmed_duplicate_questions": [r["question_id"] for r in receipts if r["confirmed_existing_train_id"]],
        "train_ready": 0, "train_admissions": 0,
        "pending": ["resolve confirmed overlap using separately authorized new fact slots", "complete protected semantic alias checks",
                    "verify runtime positives", "review zero-fact negatives independently", "run full admission verifier"],
        "provider_calls": 0,
    }
    write_stage(OUT, {"novelty-receipts.jsonl": receipts, "summary.json": summary},
                schema="all33-r24-next50-novelty-audit-manifest-v1",
                inputs=[PARENT / "manifest.json", TRAIN, Path(__file__)], passed=False)
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
