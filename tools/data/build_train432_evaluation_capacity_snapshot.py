"""Build a hash-pinned snapshot of the current replacement capacity gates."""
from __future__ import annotations

import json
import hashlib
from pathlib import Path

from tools.data.all33_answer_units import ROOT, write_stage

V3 = ROOT / "reports/train432-pretrain-v3"
POS = V3 / "07-train-exposure-review-verification-7eab666feb39"
NEG = V3 / "07-train-negative-exposure-review-verification-217512688360"
SCOPE = V3 / "07-held-scope-exposure-review-verification-e3334381366a"
PDF = V3 / "08-pdf-binding-feasibility-v1"
CAP_V2 = V3 / "08-evaluation-capacity-feasibility-v2"
OUT = V3 / "08-evaluation-capacity-feasibility-v4"


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def verify_stage(stage: Path, *, require_pass: bool = True) -> dict:
    manifest = load(stage / "manifest.json")
    if require_pass and not manifest.get("passed"):
        raise ValueError(f"input_stage_not_passed:{stage}")
    for item in manifest.get("files", []):
        target = stage / item["path"]
        import hashlib
        if not target.is_file() or hashlib.sha256(target.read_bytes()).hexdigest() != item["sha256"]:
            raise ValueError(f"input_stage_file_hash_mismatch:{target}")
    return manifest


def main() -> None:
    input_stages = [POS, NEG, SCOPE, PDF, CAP_V2]
    manifests = {str(path.relative_to(ROOT)): verify_stage(path, require_pass=path != CAP_V2)
                 for path in input_stages}
    pos_summary, neg_summary = load(POS / "summary.json"), load(NEG / "summary.json")
    scope_summary, pdf_summary = load(SCOPE / "summary.json"), load(PDF / "summary.json")
    prior = load(CAP_V2 / "feasibility.json")
    pos_disp = [load_line for load_line in
                (json.loads(line) for line in (POS / "query-dispositions.jsonl").read_text(encoding="utf-8").splitlines())]
    neg_disp = [json.loads(line) for line in (NEG / "query-dispositions.jsonl").read_text(encoding="utf-8").splitlines()]
    pos_held = {row["query_id"] for row in pos_disp if row["disposition"] != "CLEAR_AFTER_BOUNDED_MULTI_CHANNEL_SCREEN"}
    neg_held = {row["query_id"] for row in neg_disp if row["disposition"] != "CLEAR_AFTER_BOUNDED_NEGATIVE_SCREEN"}
    union = sorted(pos_held | neg_held)
    overlap = sorted(pos_held & neg_held)

    scope_rows = prior["reserve_scope_screen"]["scope_rows"]
    pdf_rows = [json.loads(line) for line in (PDF / "scope-pdf-bindings.jsonl").read_text(encoding="utf-8").splitlines()]
    pdf_by_scope = {row["scope_id"]: row for row in pdf_rows}
    eligible_bounded = [row for row in scope_rows if row["status"] == "NO_SHORTLISTED_EXPOSURE"]
    component_pass = [row for row in eligible_bounded if row["exposure_family_screen"] == "PASS_CURRENT_COMPONENT_SCREEN"]
    component_pending = [row for row in eligible_bounded if row["exposure_family_screen"] != "PASS_CURRENT_COMPONENT_SCREEN"]
    fully_mapped = [row for row in component_pass if row["scope_id"] in pdf_by_scope]

    result = {
        "schema": "train432-evaluation-capacity-snapshot-v3",
        "gates": {
            "positive_exposure": {"gate": pos_summary["gate"], "pairs": pos_summary["reviewed_pairs"],
                                  "held_queries": len(pos_held)},
            "negative_exposure": {"gate": neg_summary["gate"], "pairs": neg_summary["reviewed_pairs"],
                                  "held_queries": len(neg_held)},
            "reserve_scope_shortlist": {"gate": scope_summary["gate"], "pairs": scope_summary["reviewed_pairs"],
                                         "scopes_without_shortlist_exposure": scope_summary["scopes_without_shortlisted_exposure"],
                                         "scopes_with_potential_exposure": scope_summary["scopes_with_potential_exposure"]},
            "source_pdf_binding": {"gate": pdf_summary["gate"], "scopes": pdf_summary["verified_scope_count"],
                                   "unique_pdfs": pdf_summary["unique_pdf_count"],
                                   "source_bundle_manifest_passed": pdf_summary["source_bundle_manifest_passed"]},
        },
        "exposure_union": {"count": len(union), "validation_count": sum(x.startswith("v3-val-") for x in union),
                            "test_count": sum(x.startswith("v3-test-") for x in union),
                            "positive_negative_overlap": len(overlap), "query_ids": union},
        "replacement_capacity": {
            "numeric_replacements_needed": len(union),
            "bounded_no_exposure_scopes": len(eligible_bounded),
            "component_screen_pass": len(component_pass),
            "component_screen_pending": len(component_pending),
            "component_pass_with_exact_pdf_page_binding": len(fully_mapped),
            "source_alias_review_pending": len(eligible_bounded),
            "evaluation_authorized_scopes": 0,
            "status": "NUMERICALLY_PLAUSIBLE_BUT_NOT_AUTHORIZED" if len(fully_mapped) >= len(union) else "CAPACITY_UNPROVEN",
        },
        "limitations": [
            "The exposure union is from finite, fully reviewed BM25/reranker shortlists; all potential overlaps remain held.",
            "The PDF audit verifies exact Markdown hashes/offsets, PDF hashes, page counts and page bounds; it does not certify official-source authority or current legal validity.",
            "All no-shortlist source scopes still need semantic alias, relation/effect, split and source-status closure. No candidate scope is authorized by this snapshot.",
            "The source revision bundle's manifest has passed=false/source approval not assessed; locator verification is not a source-authority approval.",
        ],
        "evaluation_authorized": False,
        "train_admitted": False,
        "model_training_authorized": False,
        "model_trained": False,
    }
    held_rows = [{"query_id": qid, "positive_exposure": qid in pos_held, "negative_exposure": qid in neg_held,
                  "disposition": "HOLD_REPLACE_OR_PROVE_INDEPENDENCE"} for qid in union]
    report = f"""# TRAIN432 evaluation capacity — corrected snapshot v3\n\n## Current gates\n\n| Gate | Result |\n|---|---:|\n| Positive exposure | {pos_summary['gate']} — {pos_summary['reviewed_pairs']}/{pos_summary['expected_pairs']} pairs; {len(pos_held)} queries held |\n| Negative exposure | {neg_summary['gate']} — {neg_summary['reviewed_pairs']}/{neg_summary['expected_pairs']} pairs; {len(neg_held)} queries held |\n| Reserve-scope screen | {scope_summary['gate']} — {scope_summary['reviewed_pairs']}/{scope_summary['expected_pairs']} pairs; {scope_summary['scopes_without_shortlisted_exposure']} no-shortlist, {scope_summary['scopes_with_potential_exposure']} exposed scopes |\n| PDF/page binding | {pdf_summary['gate']} — {pdf_summary['verified_scope_count']}/{pdf_summary['scope_count']} scopes, {pdf_summary['unique_pdf_count']} exact PDFs |\n\nThe union is **{len(union)} evaluation rows** ({result['exposure_union']['validation_count']} validation, {result['exposure_union']['test_count']} test; overlap {len(overlap)}). They remain held: {', '.join(union)}.\n\n## Capacity decision\n\nNumerically, {len(fully_mapped)} no-shortlist scopes pass the current component screen and have exact PDF/page binding evidence, enough in count to consider replacing {len(union)} rows. **Authorized replacement capacity remains 0.** All {len(eligible_bounded)} no-shortlist scopes still need semantic alias and relation/effect closure; no split allocation is frozen for these candidates.\n\nThe earlier v2 report counted only PDF bindings embedded in each scope row and therefore said most candidates lacked them. This v3 joins each exact Markdown path and SHA to `source-files.jsonl`, verifies the source file's actual bytes and quote offsets, hashes the original PDF, and checks physical page numbers against its actual page count. It resolves the locator-metadata gap only. The source bundle manifest still says `passed=false` and source approval is unassessed; this is not legal-source certification.\n\n## Next work\n\n1. Close aliases against all active/historical TRAIN facts and passage families for the selected no-shortlist candidates; preserve component and same-split family constraints.\n2. Close official source, amendment/repeal/effect, and PDF locator obligations for selected scopes.\n3. Select exactly {result['exposure_union']['validation_count']} validation and {result['exposure_union']['test_count']} test replacements; keep exposed originals as regression-only.\n4. Author and independently review queries and answers, then rebuild fixed retrieval pools of at least 50 candidates and independently judge every candidate.\n5. Re-freeze validation/test and run final fail-closed acceptance. No train or model experiment until `READY_TO_TRAIN`.\n\nNo evaluation flags, questions, labels, TRAIN rows, or model artifacts were changed by this snapshot.\n"""
    write_stage(OUT, {"feasibility.json": result, "held-evaluation-rows.jsonl": held_rows,
                      "REPORT.md": report}, schema=result["schema"],
                inputs=[path / "manifest.json" for path in input_stages] +
                       [POS / "query-dispositions.jsonl", NEG / "query-dispositions.jsonl",
                        CAP_V2 / "feasibility.json", PDF / "scope-pdf-bindings.jsonl"], passed=True)
    # `write_stage` serializes non-JSONL values as JSON. Store Markdown as plain UTF-8
    # and update its file receipt so the stage remains verifiable.
    report_path = OUT / "REPORT.md"
    report_path.write_text(report, encoding="utf-8", newline="\n")
    manifest_path = OUT / "manifest.json"
    stage_manifest = load(manifest_path)
    report_receipt = next(item for item in stage_manifest["files"] if item["path"] == "REPORT.md")
    report_bytes = report_path.read_bytes()
    report_receipt["sha256"] = hashlib.sha256(report_bytes).hexdigest()
    report_receipt["size_bytes"] = len(report_bytes)
    manifest_path.write_text(json.dumps(stage_manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
