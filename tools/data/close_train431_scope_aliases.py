"""Resolve only the finite scope-alias edges supported by the independent repair receipt."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from tools.data.all33_answer_units import ROOT, load_jsonl, write_stage

V3 = ROOT / "reports/train432-pretrain-v3"
SOURCE_EDGES = ROOT / "reports/train432-pretrain-v2/overlap-topic-review/pair-adjudications.jsonl"
PROPOSAL = V3 / "02-semantic-repair-proposal-v2"
FINAL_TRAIN = V3 / "06-safe-training-data-v3"
OUT = V3 / "03-semantic-closure-v3"

REPAIRED = {"wave6-train-040", "wave6-train-041", "wave6-train-049", "wave8b-035"}


def sha(value: object) -> str:
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


def build() -> dict[str, list[dict] | dict]:
    rows = load_jsonl(SOURCE_EDGES)
    proposals = {r["query_id"]: r for r in load_jsonl(PROPOSAL / "proposals.jsonl")}
    reviews = load_jsonl(PROPOSAL / "independent-review.jsonl")
    review_by_query = {}
    for r in reviews:
        if r["candidate_kind"] == "positive" and r["verdict"] == "SUPPORTS_ALL":
            review_by_query[r["query_id"]] = r
    if set(proposals) != REPAIRED or not REPAIRED <= set(review_by_query):
        raise ValueError("scope_repair_receipt_set_incomplete")
    corrections = []
    corrected = []
    affected = set()
    for edge in rows:
        qids = set(edge.get("query_ids", []))
        needs = qids & REPAIRED
        if not needs or not edge.get("correction_required_query_ids"):
            corrected.append(edge)
            continue
        old = edge["disposition"]
        out = dict(edge)
        all_ids = list(edge["query_ids"])
        if old == "unscoped_query_equivalence" and set(all_ids) == {"wave6-train-040", "wave6-train-049"}:
            new = "distinct_scoped_permit_applications_after_repair"
            reason = "The repaired standalone queries now name different permit/application scopes (GMS/TAD versus ASEAN). Their repeated documentary evidence does not make the queries equivalent; retain both source-specific retrieval targets."
        elif old == "shared_subfact_scope_omitted":
            new = "shared_fact_distinct_scoped_application_after_repair"
            reason = "The repaired query names its permit application scope; this edge remains a shared documentary subfact, not query equivalence."
        elif old == "edition_change_shared_subfact" and "wave8b-035" in qids:
            new = "edition_scoped_shared_fact_after_repair"
            reason = "The repaired query names TT-14/2025 and B→C1; the related TT-17/2026 rule is a separate source edition and transition set. Preserve the shared duration as a relation, not a duplicate question."
        else:
            corrected.append(edge)
            continue
        receipt_hashes = {qid: sha(review_by_query[qid]) for qid in sorted(needs)}
        out["disposition"] = new
        out["correction_required_query_ids"] = []
        out["correction_status"] = "PASS_INDEPENDENT_SCOPE_REVIEW"
        out["correction_reason"] = reason
        out["scope_repair_receipt_hashes"] = receipt_hashes
        out["same_split_protection_required"] = True
        # Every repaired edge retains a shared fact while distinguishing its
        # query scope, procedure, or source edition. This flag must agree with
        # the disposition (the old source flag was false for GMS/TAD vs ASEAN).
        out["keep_distinct_edition_or_actor_or_procedure"] = True
        corrected.append(out)
        affected.update(needs)
        corrections.append({
            "query_ids": all_ids, "prior_disposition": old, "new_disposition": new,
            "correction_required_query_ids": sorted(needs), "receipt_hashes": receipt_hashes,
            "reason": reason, "source_relative_only": True,
            "current_law_certified": False,
        })
    if affected != REPAIRED:
        raise ValueError(f"not_all_scope_repairs_covered_by_alias_edges:{sorted(REPAIRED-affected)}")
    if any(e.get("disposition") == "unscoped_query_equivalence" for e in corrected):
        raise ValueError("unscoped_query_equivalence_remains")
    summary = {
        "schema": "train431-finite-scope-alias-closure-v1",
        "source_adjudication_edges": len(rows), "corrected_edges": len(corrections),
        "repaired_queries": sorted(affected),
        "full_equivalence_edges_remaining": sum(e.get("disposition") == "full_equivalence" for e in corrected),
        "screen_is_exhaustive_all_pairs": False,
        "train_admitted": False, "model_training_authorized": False,
        "current_law_certified": False,
    }
    return {"pair-adjudications.jsonl": corrected, "correction-receipts.jsonl": corrections, "summary.json": summary}


def main() -> None:
    if OUT.exists():
        raise FileExistsError(f"immutable_output_exists:{OUT}")
    payload = build()
    write_stage(OUT, payload, schema="train431-finite-scope-alias-closure-v1",
                inputs=[SOURCE_EDGES, PROPOSAL / "manifest.json", PROPOSAL / "proposals.jsonl",
                        PROPOSAL / "independent-review.jsonl", FINAL_TRAIN / "manifest.json", Path(__file__)],
                passed=True)
    print(json.dumps(payload["summary.json"], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
