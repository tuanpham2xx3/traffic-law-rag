"""Versioned offline identity split proof; never modifies serving corpus or Gold."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from tools.eval import tt65_verified_heading_candidate as split

AUDIT_SHA = "07a6c6b8062471e8a7cfd2ddc515b8c83b76aafb30bf61d99e31f2b3227eb054"
PRIOR_CANDIDATE_SHA = "0b76514fd2987e6d5b085e8c1a6a3e025efd448e6b46295f6c9cc83069cf9f21"
NEW_ID = "TT-65-2024-BCA::dieu_6::khoan_4::0060"


def prove_split(original: list[dict], candidate: list[dict], new_id: str) -> dict:
    before = {r["chunk_id"]: r for r in original}
    after = {r["chunk_id"]: r for r in candidate}
    if len(before) != len(original) or len(after) != len(candidate):
        raise ValueError("duplicate_identity")
    if len(original) != 5612 or len(candidate) != 5613 or new_id != NEW_ID:
        raise ValueError("unexpected_count_or_identity")
    if set(after) != set(before) | {new_id}:
        raise ValueError("unexpected_identity_change")
    old, retained, corrected = before[split.PARENT_ID], after[split.PARENT_ID], after[new_id]
    if retained["text"] != old["text"][:split.BODY_START]:
        raise ValueError("retained_body_changed")
    if corrected["text"] != split.HEADING + "\n\n" + old["text"][split.BODY_START:split.BODY_END]:
        raise ValueError("simulation_body_or_heading_changed")
    reconstructed = retained["text"] + corrected["text"][len(split.HEADING) + 2:]
    if reconstructed != old["text"]:
        raise ValueError("body_reconstruction_failed")
    unchanged = [cid for cid in before if cid != split.PARENT_ID]
    if any(before[cid] != after[cid] for cid in unchanged):
        raise ValueError("unrelated_record_changed")
    for field in ("doc_id", "official_symbol", "validity", "source_md", "effective_date", "effective_date_verified", "status_hint"):
        if retained[field] != old[field] or corrected[field] != old[field]:
            raise ValueError("authority_or_validity_changed")
    if corrected["article_path"]["clause"] != "4" or corrected["article_path"]["point"] is not None:
        raise ValueError("wrong_new_locator")
    if (retained["page_start"], retained["page_end"], corrected["page_start"], corrected["page_end"]) != (3, 3, 4, 4):
        raise ValueError("wrong_page_provenance")
    return {"input_rows": 5612, "output_rows": 5613, "unrelated_records_equal": len(unchanged),
            "body_reconstructed_exactly": True, "reconstructed_body_sha256": split.sha256(reconstructed.encode()),
            "new_heading_only_added_text": split.HEADING, "record_equality_not_jsonl_byte_equality": True,
            "source_authority_and_validity_metadata_preserved": True}


def build(corpus: Path, audit: Path, output: Path, source_pdf: Path, prior_candidate: Path) -> dict:
    if output.exists():
        raise ValueError("output_directory_already_exists")
    audit_raw = audit.read_bytes()
    prior_raw = prior_candidate.read_bytes()
    if split.sha256(audit_raw) != AUDIT_SHA:
        raise ValueError("wrong_frozen_source_audit")
    if split.sha256(prior_raw) != PRIOR_CANDIDATE_SHA:
        raise ValueError("wrong_prior_candidate")
    original_raw = corpus.read_bytes()
    correction = split.build_candidate(corpus, audit, output, source_pdf=source_pdf)
    candidate_path = output / "corpus_v1_chunks.candidate.jsonl"
    candidate_raw = candidate_path.read_bytes()
    rows = lambda raw: [json.loads(line) for line in raw.decode("utf-8").splitlines()]
    proof = prove_split(rows(original_raw), rows(candidate_raw), correction["new_chunk_id"])
    if candidate_raw != prior_raw:
        raise ValueError("new_candidate_differs_from_previously_audited_split")
    manifest = {
        "version": "tt65-identity-migration-candidate-v1", "candidate_only": True,
        "promoted": False, "canonical_aliases_installed": False, "gold_modified": False,
        "current_legal_validity_established": False,
        "inputs": {str(corpus.resolve()): split.sha256(original_raw), str(audit.resolve()): AUDIT_SHA,
                   str(source_pdf.resolve()): split.PDF_SHA256, str(prior_candidate.resolve()): PRIOR_CANDIDATE_SHA,
                   str(Path(split.__file__).resolve()): split.sha256(Path(split.__file__).read_bytes()),
                   str(Path(__file__).resolve()): split.sha256(Path(__file__).read_bytes())},
        "candidate_corpus_sha256": split.sha256(candidate_raw), "matches_prior_candidate_bytes": True,
        "proof": proof,
        "migration": [{"operation": "one_parent_to_two_source_spans", "old_id": split.PARENT_ID,
                       "old_body_sha256": split.PARENT_SHA256,
                       "destinations": [{"id": split.PARENT_ID, "source_span_codepoints": [0, split.BODY_START],
                                         "locator": "Điều 6 khoản 3 điểm e", "pdf_page": 3},
                                        {"id": NEW_ID, "source_span_codepoints": [split.BODY_START, split.BODY_END],
                                         "locator": "Điều 6 khoản 4", "pdf_page": 4,
                                         "heading_origin": "frozen_original_pdf_visual_audit"}]}],
        "historical_gold_id_0028_is_not_an_alias": True,
        "evaluation_policy": "New independently reviewed Gold edition and corpus/model rebuild only; preserve original fresh scores.",
    }
    if corpus.read_bytes() != original_raw or audit.read_bytes() != audit_raw or prior_candidate.read_bytes() != prior_raw:
        raise ValueError("source_changed_during_build")
    with (output / "identity-migration-manifest-v1.json").open("x", encoding="utf-8") as stream:
        json.dump(manifest, stream, ensure_ascii=False, indent=2)
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("corpus", "audit", "output", "source-pdf", "prior-candidate"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(build(args.corpus, args.audit, args.output, args.source_pdf, args.prior_candidate), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
