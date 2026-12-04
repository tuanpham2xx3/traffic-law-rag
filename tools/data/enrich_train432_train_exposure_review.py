"""Attach pinned evidence/source locators to the TRAIN-exposure shortlist."""
from __future__ import annotations

import json
from pathlib import Path

from tools.data.all33_answer_units import ROOT, load_jsonl, write_stage

V3 = ROOT / "reports/train432-pretrain-v3"
SCREEN = V3 / "07-train-exposure-screen-v1"
TRAIN = V3 / "06-safe-training-data-v3/questions.jsonl"
EVAL = V3 / "05-validation-reviewed-v2/questions.jsonl"
TEST = V3 / "05-test-reviewed-v2/questions.jsonl"
OUT = V3 / "07-train-exposure-review-packets-v1"


def source_binding(q: dict) -> dict:
    for c in q.get("candidates", []):
        if c.get("label") == "positive" or c.get("id") == (q.get("positive") or {}).get("id"):
            keys = ("doc_id", "source_id", "canonical_family", "source_locator", "source_sha256",
                    "source_char_start", "source_char_end", "source_quote_sha256", "physical_pages", "pdf_bindings")
            return {k: c[k] for k in keys if c.get(k) is not None}
    keys = ("instrument_id", "source_id", "canonical_family", "source_md", "source_sha256", "source_locator",
            "source_char_start", "source_char_end", "source_quote_sha256", "physical_pages", "pdf_bindings")
    return {k: q[k] for k in keys if q.get(k) is not None}


def build() -> dict:
    if OUT.exists():
        raise FileExistsError(f"immutable_output_exists:{OUT}")
    train_by_id = {q["id"]: q for q in load_jsonl(TRAIN)}
    eval_by_id = {q["id"]: q for q in load_jsonl(EVAL) + load_jsonl(TEST)}
    packets = load_jsonl(SCREEN / "candidate-packets.jsonl")
    enriched = []
    for packet in packets:
        q = eval_by_id[packet["query_id"]]
        row = dict(packet)
        row["expected_answer"] = q.get("expected_answer")
        row["evaluation_component_id"] = q.get("component_id")
        row["evaluation_evidence"] = q.get("positive_evidence") or q.get("evidence") or []
        row["evaluation_source_relative_only"] = q.get("source_relative_only", True)
        row["candidates"] = []
        for candidate in packet["candidates"]:
            c = dict(candidate)
            if c["source"] == "final_train431":
                train_q = train_by_id[c["train_query_id"]]
                c["train_source_binding"] = source_binding(train_q)
            row["candidates"].append(c)
        enriched.append(row)
    summary = {
        "schema": "train432-evaluation-to-train-exposure-review-packets-v1",
        "gate": "PASS_CONTEXT_BOUND_SHORTLIST_PENDING_INDEPENDENT_HUMAN_REVIEW",
        "evaluation_queries": len(enriched),
        "candidate_pairs": sum(len(r["candidates"]) for r in enriched),
        "query_splits": {s: sum(r["split"] == s for r in enriched) for s in ("validation", "test")},
        "pinned_evaluation_and_train_source_bindings_attached": True,
        "evaluation_authorized": False,
        "limits": "Shortlist candidate ranks come from full-catalog BM25 plus baseline reranker on BM25 top50; no ranking score makes a semantic decision. Human reviewer must compare each candidate to every eval fact and source scope.",
    }
    inputs = [SCREEN / "manifest.json", SCREEN / "candidate-packets.jsonl", TRAIN, EVAL, TEST, Path(__file__)]
    write_stage(OUT, {"review-packets.jsonl": enriched, "summary.json": summary},
                schema=summary["schema"], inputs=inputs, passed=True)
    return summary


if __name__ == "__main__":
    print(json.dumps(build(), ensure_ascii=False, indent=2))
