"""Create a hash-pinned derivative integrating the 22-row manual crosswalk.

This does not admit TRAIN, edit the source ledger, or read protected eval text.
"""
from __future__ import annotations

import json
from pathlib import Path

from tools.eval.verify_question_pilot50 import digest
from tools.data.reconcile_question_pool_166 import ROOT, OUT as PARENT

REVIEW = ROOT / "tmp/merge100-root/crosswalk-review.jsonl"
REVIEW_SUMMARY = ROOT / "tmp/merge100-root/summary.json"
OUT = ROOT / "reports/unified37-question-reconciliation-166-v4"
SOURCE = ROOT / "data/laws/unified37/v1/sources/markdown/ND-156-2024.md"


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def read_jsonl(path: Path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8-sig").splitlines() if line.strip()]


def write_json(path: Path, value):
    path.write_text(json.dumps(value, ensure_ascii=True, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def write_jsonl(path: Path, rows):
    path.write_text("".join(json.dumps(row, ensure_ascii=True, sort_keys=True) + "\n" for row in rows), encoding="utf-8")


def build() -> dict:
    if OUT.exists():
        raise FileExistsError("immutable_output_exists:" + str(OUT))
    parent_manifest = read_json(PARENT / "manifest.json")
    for item in parent_manifest["artifacts"]:
        path = PARENT / item["path"]
        if not path.is_file() or digest(path) != item["sha256"]:
            raise ValueError("parent_artifact_drift:" + item["path"])
    review_summary = read_json(REVIEW_SUMMARY)
    review_rows = read_jsonl(REVIEW)
    if len(review_rows) != 22 or review_summary.get("reviewed_rows") != 22:
        raise ValueError("expected_22_crosswalk_reviews")
    if digest(REVIEW) != review_summary["outputs"][0]["sha256"]:
        raise ValueError("crosswalk_review_hash_drift")
    if digest(SOURCE) != "449502bfaa28031464b94c8ead26b5b9485237919a4b337ec1a761629e2524a2":
        raise ValueError("ND156_source_revision_drift")

    crosswalk = {row["question_id"]: row for row in read_jsonl(PARENT / "merged100-bounded-unit-crosswalk.jsonl")}
    status = {row["question_id"]: row for row in read_jsonl(PARENT / "question-status.jsonl")}
    if len(crosswalk) != 100 or len(status) != 166:
        raise ValueError("parent_membership_drift")
    review_by_id = {row["question_id"]: row for row in review_rows}
    if len(review_by_id) != 22 or not set(review_by_id) <= set(crosswalk):
        raise ValueError("review_membership_mismatch")

    accepted, partial, gaps = [], [], []
    for qid, row in review_by_id.items():
        if row["source_evidence"]["question_quote_source_verified"] is not True:
            raise ValueError("source_quote_not_verified:" + qid)
        if row["bounded_ledger_evidence"]["ledger_hash_matches_manifest"] is not True:
            raise ValueError("bounded_ledger_hash_not_verified:" + qid)
        if row["classification"] == "exact_unit_mapping":
            if row["ambiguous_multi_unit"] is not False or row["question_fact_revision_needed"] is not False:
                raise ValueError("mapping_review_not_clear:" + qid)
            if row["full_bounded_unit_coverage"] is True:
                accepted.append(qid)
                crosswalk[qid]["unit_crosswalk_disposition"] = "ROOT_REVIEWED_BOUNDED_UNIT_MAPPING_FULL_SCOPE"
            else:
                partial.append(qid)
                crosswalk[qid]["unit_crosswalk_disposition"] = "ROOT_REVIEWED_BOUNDED_UNIT_MAPPING_SCOPED_PARTIAL"
        elif row["classification"] == "no_bounded_unit_gap_proposal":
            gaps.append(qid)
            crosswalk[qid]["unit_crosswalk_disposition"] = "GAP_PROPOSAL_NOT_A_LEDGER_ADMISSION"
        else:
            raise ValueError("unexpected_crosswalk_classification:" + qid)
        crosswalk[qid]["manual_crosswalk_review"] = {
            "review_sha256": digest(REVIEW),
            "review_row_sha256": digest_bytes(json.dumps(row, sort_keys=True, ensure_ascii=True, separators=(",", ":")).encode()),
            "reviewer": row["reviewer"],
            "root_disposition": crosswalk[qid]["unit_crosswalk_disposition"],
            "source_quote_verified": True,
            "train_admission": False,
            "ledger_mutated": False,
        }

    appendix_ids = ["unified37-b02-a-030", "unified37-b02-a-031"]
    for qid in appendix_ids:
        row = crosswalk[qid]
        if row["canonical_family"] != "ND-156-2024::dieu_29":
            raise ValueError("unexpected_ND156_family:" + qid)
        row["unit_crosswalk_disposition"] = "BLOCKED_STRUCTURAL_FAMILY_MISMATCH_APPENDIX_I_NOTE"
        row["manual_crosswalk_review"] = {
            "review_sha256": digest(REVIEW), "reviewer": "Codex /root",
            "root_disposition": "BLOCKED_STRUCTURAL_FAMILY_MISMATCH_APPENDIX_I_NOTE",
            "evidence": {
                "source_path": "data/laws/unified37/v1/sources/markdown/ND-156-2024.md",
                "source_sha256": digest(SOURCE),
                "physical_page": 17,
                "recorded_family": "ND-156-2024::dieu_29",
                "source_context": "Phụ lục I / Bảng tiêu chí / Ghi chú 1–2",
                "article_29_page": 13,
                "appendix_i_starts_page": 14,
                "frontmatter_status": "unapproved_overlay_draft",
                "ocr_or_parser": "parser_family_mismatch; not established as OCR text error",
            },
            "required_before_train": ["new appendix family/source-group mapping", "new exact split witness", "rejudge labels after rebind", "source image verification"],
            "train_admission": False,
        }
        status[qid]["global_train_controller_ready"] = False
        status[qid]["source_family_disposition"] = "BLOCKED_STRUCTURAL_FAMILY_MISMATCH_APPENDIX_I_NOTE"

    for qid in gaps:
        status[qid]["global_train_controller_ready"] = False
        status[qid]["unit_gap_disposition"] = "GAP_PROPOSAL_REQUIRES_NEW_SOURCE_BOUND_UNIT_REVISION"

    blockers = [
        "78 merged100 rows outside the 22-row manual crosswalk still have exact-quote/chunk mapping signals that do not by themselves certify fact scope or global TRAIN eligibility.",
        "Four bounded-ledger gaps remain proposals only; no Silver ledger row was appended.",
        "Two ND-156 auction-note questions inherit an Article 29 family although their passages are in Appendix I notes on physical page 17; the current source edition is unapproved overlay draft and not image-confirmed.",
        "V72 has two fact-revision-pending mappings and two bounded-inventory gaps across affected questions.",
        "Validation40 preflight passes, but its locked +0.02 nDCG headroom threshold is mathematically above 1.0; it cannot select a model.",
        "No independent test40 artifact was found by directory name; no sealed Gold/test question text was opened.",
    ]
    OUT.mkdir(parents=True)
    write_jsonl(OUT / "question-status.jsonl", status.values())
    write_jsonl(OUT / "merged100-bounded-unit-crosswalk.jsonl", crosswalk.values())
    write_jsonl(OUT / "manual-crosswalk-review-22.jsonl", review_rows)
    (OUT / "manual-crosswalk-review-summary.json").write_bytes(REVIEW_SUMMARY.read_bytes())
    summary = {
        "schema": "unified37-question-reconciliation-166-v4",
        "gate": "PENDING_NOT_TRAIN_READY",
        "question_ids": 166,
        "current_v72_train_decisions": 66,
        "merged100_source_relative_candidates": 100,
        "manual_crosswalk_rows": 22,
        "manual_crosswalk_exact_full_scope_rows": len(accepted),
        "manual_crosswalk_scoped_or_shared_consequent_rows": len(partial),
        "manual_crosswalk_gap_proposals": len(gaps),
        "manual_crosswalk_source_quotes_verified": review_summary["directly_source_evidenced_rows"],
        "nd156_appendix_family_mismatch_rows": len(appendix_ids),
        "ledger_appended": False,
        "merged100_global_train_admitted": False,
        "v72_global_train_ready": False,
        "validation40_gate": "PASS_INDEPENDENT_VALIDATION40_PREFLIGHT",
        "validation40_model_selection": "STOP_NOT_MET_VALIDATION_HEADROOM",
        "independent_test40_found": False,
        "gold_test_question_text_opened": False,
        "provider_calls": 0,
        "whole_corpus_denominator_verified": False,
        "blockers": blockers,
        "next_locked_action": "Build hash-pinned source-bound unit proposals for the two ordinary ledger gaps; correct ND-156 appendix family and split in a new revision; rejudge affected data; resolve V72 fact mappings; create independent harder validation40 and test40 without opening sealed Gold/test; rerun TRAIN readiness.",
    }
    write_json(OUT / "summary.json", summary)
    (OUT / "report.md").write_text(
        "# Reconciliation V72 + merged100 — revision 2\n\n"
        "Gate: `PENDING_NOT_TRAIN_READY`. 66 V72 decisions + 100 merged candidates = 166 unique IDs, not 166 admitted TRAIN rows.\n\n"
        f"Manual crosswalk: 22/22 direct source quote checks pass; {len(accepted)} full-scope unit mappings, {len(partial)} scoped/subset/shared-consequence mappings, and {len(gaps)} gap proposals. The 8 scoped rows are not counted as full unit coverage. No Silver ledger changes were made.\n\n"
        "Two ND-156 questions are structurally mislabeled: their passages are Appendix I notes on printed/OCR page 17, not Article 29 (Article 29 is on page 13; Appendix I begins page 14). This is a parser/family mapping problem, not established OCR corruption. Source frontmatter remains `unapproved_overlay_draft`; no image verification. Both rows stay blocked pending a new family/source-group/split revision and label rejudgment.\n\n"
        "TRAIN remains locked: V72 has 4 fact/unit mapping issues across 3 questions; the merged100 still has 78 rows without completed manual crosswalk adjudication; validation40 has no +0.02 nDCG headroom because the target exceeds 1.0; no independent test40 artifact was found by name. Gold/test content stayed sealed; provider calls=0.\n\n"
        "Next: source-bound revisions for bounded-ledger gaps, appendices and V72 mappings; then create valid independent validation/test sets and rerun the global split/admission gates.\n",
        encoding="utf-8", newline="\n")
    inputs = [
        {"path": "reports/unified37-question-reconciliation-166-v1/manifest.json", "sha256": digest(PARENT / "manifest.json")},
        {"path": "data/laws/unified37/v1/sources/markdown/ND-156-2024.md", "sha256": digest(SOURCE)},
    ]
    artifacts = [{"path": p.name, "sha256": digest(p)} for p in sorted(OUT.iterdir()) if p.is_file()]
    write_json(OUT / "manifest.json", {"schema": "unified37-question-reconciliation-166-manifest-v4", "gate": summary["gate"], "provider_calls": 0, "artifacts": artifacts, "inputs": inputs})
    return verify()


def digest_bytes(data: bytes) -> str:
    import hashlib
    return hashlib.sha256(data).hexdigest()


def verify() -> dict:
    manifest = read_json(OUT / "manifest.json")
    for pin in manifest["artifacts"]:
        if digest(OUT / pin["path"]) != pin["sha256"]:
            raise ValueError("output_hash_mismatch:" + pin["path"])
    for pin in manifest["inputs"]:
        if digest(ROOT / pin["path"]) != pin["sha256"]:
            raise ValueError("input_hash_mismatch:" + pin["path"])
    summary = read_json(OUT / "summary.json")
    rows = read_jsonl(OUT / "merged100-bounded-unit-crosswalk.jsonl")
    if len(rows) != 100 or summary["merged100_global_train_admitted"] is not False:
        raise ValueError("unsafe_or_incomplete_crosswalk")
    if sum(r.get("manual_crosswalk_review", {}).get("root_disposition") == "BLOCKED_STRUCTURAL_FAMILY_MISMATCH_APPENDIX_I_NOTE" for r in rows) != 2:
        raise ValueError("appendix_family_block_not_preserved")
    return {"gate": summary["gate"], "question_ids": summary["question_ids"], "manual_crosswalk": summary["manual_crosswalk_rows"], "train_admitted": False}


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    print(json.dumps(verify() if args.verify else build(), ensure_ascii=True, indent=2))
