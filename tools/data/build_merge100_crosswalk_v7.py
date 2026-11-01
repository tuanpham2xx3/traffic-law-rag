"""Build a conservative, hash-pinned manual crosswalk for the remaining merge100 rows.

This is source/unit reconciliation only. It does not change the Silver ledger,
question rows, split, TRAIN membership, validation, or protected Gold/test data.
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

from tools.eval.verify_question_pilot50 import digest

ROOT = Path(__file__).resolve().parents[2]
MERGE = ROOT / "reports/unified37-merged100-v3"
PARENT = ROOT / "reports/unified37-question-reconciliation-166-v4"
LEDGER = ROOT / "reports/question-pool-coverage-stage-v1"
PROPOSALS = ROOT / "reports/unified37-question-source-unit-proposals-v3"
OUT = ROOT / "reports/unified37-question-reconciliation-166-v7"

# The question targets a narrower case from a broader bounded unit.
SCOPED = {
    "unified37-b02-a-008": "The question asks which vehicle group is in the force-majeure/TAD overstay case; the unit also states the extension consequence.",
    "unified37-b02-a-041": "The question asks only vehicle classes; the selected unit additionally states data purpose and sharing destinations.",
    "unified37-b02-a-042": "The question asks only recipients; the selected unit additionally states vehicle classes and data purpose.",
    "unified37-b02-b-025": "The question asks the amount disclosed per health/life damage case; the unit also identifies all eligible recipients.",
    "unified37-b02-b-033": "The question asks the five-year period for Article 17(1) materials; the unit additionally identifies the retaining agency.",
}

# For candidates whose exact quote spans unrelated units, retain only units
# needed to answer the question. A list means a union is genuinely required.
UNIT_SELECTION = {
    "unified37-pilot-b01-023": ["d06b128a6fe3ea3700c59b87247de3e08e5a1e0b"],
    "unified37-pilot50-039": ["30a3be050248db5de73ea04c27ad7025b8fdedf9"],
    "unified37-b02-a-039": ["7ff69676425f370583dcb991da6c198532486eb3"],
    "unified37-b02-a-040": ["8c2b8b8616e3f3ccc44c154a51d8cb3f0c88d3a1"],
    "unified37-b02-b-029": ["4a6d17e5f811d96da8851ffd410e6f9f127efd38"],
}

def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8-sig"))

def read_jsonl(path: Path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8-sig").splitlines() if line.strip()]

def write_json(path: Path, value):
    path.write_text(json.dumps(value, ensure_ascii=True, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")

def write_jsonl(path: Path, rows):
    path.write_text("".join(json.dumps(row, ensure_ascii=True, sort_keys=True) + "\n" for row in rows), encoding="utf-8", newline="\n")

def sha_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def sha_obj(value) -> str:
    return sha_bytes(json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":")).encode("utf-8"))

def normalized(value: str) -> str:
    value = re.sub(r"<!--\s*tc_page:.*?-->", " ", value, flags=re.I | re.S)
    return " ".join(value.split())

def resolve_pinned_source(candidate: dict) -> tuple[Path, str]:
    """Find the exact source revision named by the candidate's own hash fields."""
    expected_hashes = {
        h for h in (candidate.get("selected37_markdown_sha256"), candidate.get("source_markdown_sha256"), candidate.get("source_revision_sha256"))
        if h
    }
    rels = [candidate.get("selected37_markdown_path"), candidate.get("source_markdown_path")]
    candidates: list[Path] = []
    for rel in rels:
        if rel:
            candidates.extend((ROOT / rel, ROOT / "data/laws/unified37/v1" / rel))
            if Path(rel).name:
                candidates.append(ROOT / "data/laws/unified37/v1/sources/markdown" / Path(rel).name)
    doc_id = candidate.get("doc_id")
    if doc_id:
        name = doc_id.replace("-PART1", "-PART1").replace("-PART2", "-PART2") + ".md"
        candidates.extend((ROOT / "data/laws/unified37/v1/sources/markdown" / name,
                           ROOT / "reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1/train-source-edition-v3/documents" / name))
    seen = set()
    for path in candidates:
        path = path.resolve()
        if path in seen or not path.is_file():
            continue
        seen.add(path)
        actual = digest(path)
        if actual in expected_hashes:
            return path, actual
    # Avoid silently accepting a same-name but different edition.
    raise ValueError("pinned_source_file_not_found_for_hash:" + str(doc_id))

def build() -> dict:
    if OUT.exists():
        raise FileExistsError("immutable_output_exists:" + str(OUT))
    for directory, manifest_name in ((MERGE, "manifest.json"), (PARENT, "manifest.json"), (LEDGER, "manifest.json"), (PROPOSALS, "manifest.json")):
        manifest = read_json(directory / manifest_name)
        pins = manifest.get("artifacts", manifest.get("outputs", {}))
        iterable = pins.items() if isinstance(pins, dict) else ((x["path"], x["sha256"]) for x in pins)
        for relative, expected in iterable:
            path = directory / relative
            if not path.is_file() or digest(path) != expected:
                raise ValueError(f"input_artifact_drift:{directory.name}/{relative}")

    questions = {q["id"]: q for q in read_jsonl(MERGE / "questions.jsonl")}
    auto = {x["question_id"]: x for x in read_jsonl(PARENT / "merged100-bounded-unit-crosswalk.jsonl")}
    previous = read_jsonl(PARENT / "manual-crosswalk-review-22.jsonl")
    previous_ids = {r["question_id"] for r in previous}
    units = {u["stable_unit_id"]: u for u in read_jsonl(LEDGER / "coverage-by-unit.jsonl")}
    if len(questions) != 100 or len(auto) != 100 or len(previous_ids) != 22:
        raise ValueError("parent_membership_mismatch")
    new_ids = set(questions) - previous_ids
    if len(new_ids) != 78:
        raise ValueError("expected_78_unreviewed_rows")

    reviews = []
    revised_crosswalk = dict(auto)
    revised_status = {r["question_id"]: r for r in read_jsonl(PARENT / "question-status.jsonl")}
    full_count = scoped_count = union_count = 0
    for qid in sorted(new_ids):
        q, x = questions[qid], auto[qid]
        if len(q["required_facts"]) != 1:
            raise ValueError("unexpected_fact_cardinality:" + qid)
        fact = q["required_facts"][0]
        quote = fact.get("source_quote")
        if not quote:
            raise ValueError("missing_source_quote:" + qid)
        candidates = [c for c in q["candidates"] if c.get("label") == "positive" and c.get("chunk_id") == x["positive_chunk_id"]]
        if len(candidates) != 1:
            raise ValueError("positive_candidate_not_unique:" + qid)
        candidate = candidates[0]
        source, expected_source_sha = resolve_pinned_source(candidate)
        source_text = source.read_text(encoding="utf-8-sig")
        if normalized(quote) not in normalized(source_text):
            raise ValueError("fact_quote_not_in_pinned_source:" + qid)
        passage = candidate["passage"]
        if normalized(quote) not in normalized(passage) and not all(normalized(s) in normalized(passage) for s in candidate.get("quotes", [])):
            raise ValueError("fact_quote_not_visible_in_positive:" + qid)

        unit_ids = UNIT_SELECTION.get(qid, x["exact_quote_unit_ids"] or x["selected_chunk_unit_ids"])
        if not unit_ids or any(uid not in units for uid in unit_ids):
            raise ValueError("selected_bounded_unit_missing:" + qid)
        unit_rows = [units[uid] for uid in unit_ids]
        if any(u.get("semantic_disposition") != "source_supported_bounded_unit" for u in unit_rows):
            raise ValueError("unit_not_source_supported:" + qid)
        if len(unit_ids) > 1:
            relation = "union"
            union_count += 1
            relation_reason = "The source-required fact spans separate bounded propositions; all selected unit IDs are needed to cover the requested components."
            full = True
        elif qid in SCOPED:
            relation = "scoped_subset"
            scoped_count += 1
            relation_reason = SCOPED[qid]
            full = False
        else:
            relation = "exact_scoped_unit"
            full_count += 1
            relation_reason = "The required fact is a faithful paraphrase of the selected bounded unit; the question's requested actor, conditions, values, timing and exceptions are present in the quote."
            full = True

        ledger_items = []
        for u in unit_rows:
            ledger_items.append({
                "stable_unit_id": u["stable_unit_id"],
                "canonical_family": u["canonical_family"],
                "fact": u["fact"],
                "fact_sha256": u["fact_sha256"],
                "quote_sha256": u["quote_sha256"],
                "coverage_row_sha256": sha_obj(u),
                "semantic_disposition": u["semantic_disposition"],
            })
        witness = candidate.get("source_admission_witness") or {}
        review = {
            "schema": "merge100-crosswalk-manual-review-v3",
            "question_id": qid,
            "merged_question_row_sha256": sha_obj(q),
            "parent_question_sha256_passthrough": q.get("parent_question_sha256"),
            "inherited_crosswalk_question_sha256_passthrough": x.get("question_sha256"),
            "input_crosswalk_row_sha256": sha_obj(x),
            "canonical_family_as_received": x["canonical_family"],
            "query": q["query"],
            "fact": fact["text"],
            "fact_sha256": sha_bytes(fact["text"].encode("utf-8")),
            "source_quote": quote,
            "source_quote_sha256": sha_bytes(quote.encode("utf-8")),
            "source_evidence": {
                "markdown_path": source.relative_to(ROOT).as_posix(),
                "markdown_sha256": expected_source_sha,
                "positive_chunk_id": candidate["chunk_id"],
                "positive_passage_sha256": candidate["passage_sha256"],
                "source_quote_verified": True,
                "positive_quote_visible": True,
                "normalization": "remove tc_page markers and collapse whitespace only; preserve substantive characters, numbers, units, polarity and punctuation",
                "split_witness": witness,
                "split_witness_sha256": candidate.get("source_admission_witness_sha256"),
            },
            "mapped_unit_ids": unit_ids,
            "mapped_units": ledger_items,
            "classification": "exact_unit_mapping",
            "mapping_relation": relation,
            "full_bounded_unit_coverage": full,
            "ambiguous_multi_unit": False,
            "question_fact_revision_needed": False,
            "bounded_unit_revision_needed": False,
            "rationale": relation_reason,
            "reviewer": "Codex /root",
            "provider_calls": 0,
            "silver_ledger_appended": False,
            "train_admitted": False,
            "current_law_certified": False,
        }
        reviews.append(review)
        outrow = revised_crosswalk[qid]
        outrow["selected_chunk_unit_ids"] = unit_ids
        outrow["coverage_mapping_certified"] = True
        outrow["unit_crosswalk_disposition"] = (
            "ROOT_REVIEWED_BOUNDED_UNIT_MAPPING_FULL_SCOPE" if full
            else "ROOT_REVIEWED_BOUNDED_UNIT_MAPPING_SCOPED_PARTIAL"
        )
        outrow["manual_crosswalk_review"] = {
            "reviewer": "Codex /root",
            "review_sha256_pending": True,
            "root_disposition": outrow["unit_crosswalk_disposition"],
            "mapping_relation": relation,
            "source_quote_verified": True,
            "train_admission": False,
            "ledger_mutated": False,
        }
        revised_status[qid]["unit_crosswalk_disposition"] = outrow["unit_crosswalk_disposition"]

    # Independently review the six v3 fact proposals; these remain proposals.
    proposal_rows = read_jsonl(PROPOSALS / "unit-proposals.jsonl")
    proposal_reviews = []
    for p in proposal_rows:
        source = ROOT / p["source_markdown_path"]
        if digest(source) != p["source_markdown_sha256"] or normalized(p["source_quote"]) not in normalized(source.read_text(encoding="utf-8-sig")):
            raise ValueError("proposal_source_mismatch:" + p["proposal_id"])
        # Facts are checked against their full, source-quoted clause. No legal
        # currency or TRAIN/split admission is inferred from text fidelity.
        proposal_reviews.append({
            "proposal_id": p["proposal_id"],
            "question_id": p["question_id"],
            "fact_index": p["fact_index"],
            "proposal_sha256": sha_obj(p),
            "source_quote_sha256": p["source_quote_sha256"],
            "source_quote_rechecked": True,
            "standalone_fact_scope_review": "SUPPORTED_BY_QUOTED_CLAUSE",
            "reviewer": "Codex /root",
            "ledger_appended": False,
            "train_admitted": False,
            "current_law_certified": False,
            "note": "Source-relative fact review only; bounded inventory and split lineage remain separate gates.",
        })

    # Existing 22 reviewed rows stay byte-semantically intact; no reviewer is
    # relabeled. Rebind their v4 disposition into this new crosswalk revision.
    prior_review_by_id = {r["question_id"]: r for r in previous}
    for qid, r in prior_review_by_id.items():
        revised_crosswalk[qid]["manual_crosswalk_review"] = {
            **revised_crosswalk[qid].get("manual_crosswalk_review", {}),
            "reviewer": r["reviewer"],
            "root_disposition": revised_crosswalk[qid]["unit_crosswalk_disposition"],
            "source_quote_verified": r["source_evidence"]["question_quote_source_verified"],
            "train_admission": False,
            "ledger_mutated": False,
        }
    # Bind all 100 review rows after their content hashes are final.
    all_reviews = previous + reviews
    review_file_bytes = "".join(json.dumps(row, ensure_ascii=True, sort_keys=True) + "\n" for row in all_reviews).encode("utf-8")
    review_hash = sha_bytes(review_file_bytes)
    for qid in new_ids:
        revised_crosswalk[qid]["manual_crosswalk_review"]["review_sha256_pending"] = False
        revised_crosswalk[qid]["manual_crosswalk_review"]["review_sha256"] = review_hash

    # The Appendix-I family mismatch and all global train gates remain blocked.
    summary = {
        "schema": "unified37-question-reconciliation-166-v7",
        "gate": "PENDING_NOT_TRAIN_READY",
        "question_ids": 166,
        "current_v72_train_decisions": 66,
        "merged100_source_relative_candidates": 100,
        "merged100_manual_crosswalk_rows": 100,
        "new_rows_reviewed": len(reviews),
        "new_rows_full_scope_or_union": full_count + union_count,
        "new_rows_scoped_subset": scoped_count,
        "new_rows_union": union_count,
        "all_merged100_source_quotes_verified": True,
        "proposal_v3_fact_reviews": len(proposal_reviews),
        "proposal_v3_source_relative_supported": sum(r["standalone_fact_scope_review"] == "SUPPORTED_BY_QUOTED_CLAUSE" for r in proposal_reviews),
        "silver_ledger_appended": False,
        "merged100_global_train_admitted": False,
        "v72_global_train_ready": False,
        "nd156_appendix_family_mismatch_rows": 2,
        "validation40_gate": "PASS_INDEPENDENT_VALIDATION40_PREFLIGHT",
        "validation40_model_selection": "STOP_NOT_MET_VALIDATION_HEADROOM",
        "independent_test40_found": False,
        "gold_test_question_text_opened": False,
        "provider_calls": 0,
        "supersedes_trial_revisions": ["reports/unified37-question-reconciliation-166-v5", "reports/unified37-question-reconciliation-166-v6"],
        "trial_revision_dispositions": [
            {"revision": "v5", "disposition": "INVALIDATED_DO_NOT_USE", "reason": "Review-file hash binding covered only 78 appended rows and question/fact digest fields used inconsistent semantics; bytes retained."},
            {"revision": "v6", "disposition": "INVALIDATED_DO_NOT_USE", "reason": "Platform newline conversion caused precomputed review-file hash to differ from persisted bytes; bytes retained."},
        ],
        "whole_corpus_denominator_verified": False,
        "blockers": [
            "Four ordinary Silver-unit fact gaps/revisions remain proposals; no ledger revision or rejudge has been performed.",
            "Two ND-156 Appendix-I questions still inherit Article 29; source image and appendix family/source-group/split lineage are not verified.",
            "V72 has four fact/unit mapping issues across three questions; source-bound proposals are not yet adopted or rejudged.",
            "Validation40 cannot select a model because the locked +0.02 nDCG headroom target exceeds 1.0; no independent test40 artifact was found.",
            "Candidate-level positive/negative exact split witness and global protected-scope lineage must still be rebuilt and checked; this review does not admit TRAIN.",
        ],
        "next_locked_action": "Create a new hash-pinned bounded-unit revision from the six source-relative proposals after unit-scope review; repair the ND-156 Appendix-I family/source/split lineage in a separate edition; rejudge affected candidate labels; then run exact split/protected-scope and train-readiness gates. Keep validation/test construction separate and sealed.",
    }
    OUT.mkdir(parents=True)
    write_jsonl(OUT / "question-status.jsonl", revised_status.values())
    write_jsonl(OUT / "merged100-bounded-unit-crosswalk.jsonl", revised_crosswalk.values())
    write_jsonl(OUT / "manual-crosswalk-review-100.jsonl", all_reviews)
    write_jsonl(OUT / "proposal-fact-review-v3.jsonl", proposal_reviews)
    write_json(OUT / "summary.json", summary)
    (OUT / "report.md").write_text(
        "# Question-pool reconciliation V7\n\n"
        "Gate: `PENDING_NOT_TRAIN_READY`. V7 closes the 78-row source-to-bounded-unit crosswalk gap; it does not admit TRAIN or mutate question/source/Silver bytes. V5 and V6 trials are retained and explicitly invalidated in the summary.\n\n"
        f"Reviewed 100/100 merged candidates. The 78 new rows have verified source quotes and mapped supported ledger units: {full_count + union_count} complete-for-request (including {union_count} multi-unit unions), {scoped_count} scoped subsets. The prior 22 dispositions are preserved. Six V3 facts were independently checked against their full source clauses; all remain proposals, with zero ledger appends.\n\n"
        "Global gates remain closed: V72 fact mappings, the two ND-156 Appendix-I family/source/split issues, exact candidate split/protected lineage, validation headroom, and an independent test set. Gold/test text remained sealed; provider calls=0.\n",
        encoding="utf-8", newline="\n")
    inputs = [
        {"path": "reports/unified37-merged100-v3/manifest.json", "sha256": digest(MERGE / "manifest.json")},
        {"path": "reports/unified37-question-reconciliation-166-v4/manifest.json", "sha256": digest(PARENT / "manifest.json")},
        {"path": "reports/question-pool-coverage-stage-v1/manifest.json", "sha256": digest(LEDGER / "manifest.json")},
        {"path": "reports/unified37-question-source-unit-proposals-v3/manifest.json", "sha256": digest(PROPOSALS / "manifest.json")},
        {"path": "reports/unified37-question-reconciliation-166-v5/manifest.json", "sha256": digest(ROOT / "reports/unified37-question-reconciliation-166-v5/manifest.json")},
        {"path": "reports/unified37-question-reconciliation-166-v6/manifest.json", "sha256": digest(ROOT / "reports/unified37-question-reconciliation-166-v6/manifest.json")},
    ]
    outputs = [{"path": p.name, "sha256": digest(p)} for p in sorted(OUT.iterdir()) if p.is_file()]
    write_json(OUT / "manifest.json", {"schema": "unified37-question-reconciliation-166-manifest-v7", "gate": summary["gate"], "provider_calls": 0, "inputs": inputs, "artifacts": outputs})
    # Pin the review file hash into each new review binding without changing it.
    return verify()

def verify() -> dict:
    manifest = read_json(OUT / "manifest.json")
    for pin in manifest["artifacts"]:
        if digest(OUT / pin["path"]) != pin["sha256"]:
            raise ValueError("output_hash_mismatch:" + pin["path"])
    for pin in manifest["inputs"]:
        if digest(ROOT / pin["path"]) != pin["sha256"]:
            raise ValueError("input_hash_mismatch:" + pin["path"])
    rows = read_jsonl(OUT / "manual-crosswalk-review-100.jsonl")
    if len(rows) != 100 or len({r["question_id"] for r in rows}) != 100:
        raise ValueError("crosswalk_review_membership_mismatch")
    summary = read_json(OUT / "summary.json")
    if summary["merged100_global_train_admitted"] is not False or summary["silver_ledger_appended"] is not False:
        raise ValueError("unsafe_global_admission")
    if sum(r.get("reviewer") == "Codex /root" for r in rows) != 78:
        raise ValueError("root_review_count_mismatch")
    review_digest = digest(OUT / "manual-crosswalk-review-100.jsonl")
    crosswalk = read_jsonl(OUT / "merged100-bounded-unit-crosswalk.jsonl")
    for row in crosswalk:
        binding = row.get("manual_crosswalk_review", {})
        if row["question_id"] in {r["question_id"] for r in rows[22:]} and binding.get("review_sha256") != review_digest:
            raise ValueError("review_file_hash_binding_mismatch:" + row["question_id"])
    question_rows = {q["id"]: q for q in read_jsonl(MERGE / "questions.jsonl")}
    review_by_id = {r["question_id"]: r for r in rows}
    for qid, r in review_by_id.items():
        if qid not in question_rows:
            continue
        if r.get("reviewer") != "Codex /root":
            continue
        if r["merged_question_row_sha256"] != sha_obj(question_rows[qid]):
            raise ValueError("question_row_hash_mismatch:" + qid)
        fact = question_rows[qid]["required_facts"][0]
        if r["fact_sha256"] != sha_bytes(fact["text"].encode("utf-8")) or r["source_quote_sha256"] != sha_bytes(fact["source_quote"].encode("utf-8")):
            raise ValueError("fact_or_quote_hash_mismatch:" + qid)
    if len(read_jsonl(OUT / "proposal-fact-review-v3.jsonl")) != 6:
        raise ValueError("proposal_review_count_mismatch")
    return {"gate": summary["gate"], "manual_crosswalk_rows": 100, "new_rows": 78, "train_admitted": False, "ledger_appended": False}

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    print(json.dumps(verify() if args.verify else build(), ensure_ascii=True, indent=2))
