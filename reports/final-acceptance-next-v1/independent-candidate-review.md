# Independent candidate integration review

Read-only review, 2026-10-04. Scope: `final_gold_locator_edition.py`, `tt65_identity_candidate.py`, its underlying split helper, generated Gold/corpus derivatives and manifests. No generation, provider calls, source/candidate edits or deployment.

**Verdict: structural/source-pin integrity PASS for offline candidate research; NOT a fresh human approval or release approval. Two metadata ambiguities require an explicit consumer policy before promotion.**

## Gold locator edition

- All six input pins and all three output pins match actual files. Generator hash matches the generated manifest.
- Original development Gold and original90 question fixture are copied byte-identically. Original validation SHA remains `b90b91c48b3206313dca432e8f1b9c180899632b1991696454671eff6df2f528`; candidate validation is `deec90742469b56a0e0ff89d0aa8d5bcc1bab4a36117a587d97a12455a824569`.
- Independent parsed comparison finds exactly **one changed case**: `gqv2_val_040_rental_driver_license_requirements`. Only `relevant_chunk_ids`, `expected_citations` and `required_facts[].supported_by` change. Each of the two old locators is replaced three times: **six exact reference edits**. Byte comparison with the helper's pure `correction(original_bytes)` confirms there are no other edits.
- Question, answer, required-fact text, forbidden claims, ID, split, date and inherited review fields remain unchanged. The misleading historical case ID is intentionally retained: actual question concerns integrated GPLX points, not rental.
- Targets become `ND-168-2024::dieu_50::khoan_1::diem_d::1044` and `...diem_dd::1045`; no global clause2→clause1 alias is installed.
- Original corpus is still SHA `f32e3c3adb2ae04fbc9654bfcc18ca7d952cde4a0054d99b00e4ab34aed63a9e`. The two target texts, pages103–104, heading/article metadata and serialized record attestations are preserved in the manifest. The source audit and original ND168 PDF SHA `7bb11b939d162499ab404aa41a940cce05dbf071d9cbae7a8898b00d4b4a48bd` are pinned and match.
- PDF provenance relies on the **previous pinned visual audit** of physical PDF pages103/104, which places d/đ under clause1 before clause2 authority. This review independently checks provenance hashes, not a new PDF rendering or legal-validity determination.

### Approval-state ambiguity

Manifest flags `candidate_only: true`, `promoted: false` and explanatory limitations accurately say inherited `review` and `draft_checksum` are historical, not new approval. However the candidate YAML still says `status: human_approved` and `review.human_approval: approved`, and the manifest has no dedicated machine-readable `approval_status: pending_independent_review`. This is **not evidence of new human approval**. Standalone YAML consumers can misread it.

Before using this edition as newly approved Gold, either require/pin the edition manifest as an authoritative candidate-status sidecar with explicit pending status, or publish a separately versioned approval-state edition. Do not silently edit this frozen six-reference-only artifact. The copied historical checksum is not the new candidate checksum; use manifest output pins. Source locator review does not certify applicability at the question's as-of date.

## TT65 identity split

- All six input/code pins in `identity-migration-manifest-v1.json` match disk, including the original corpus, original TT65 PDF, frozen audit and previously audited candidate. Candidate SHA `0b76514fd2987e6d5b085e8c1a6a3e025efd448e6b46295f6c9cc83069cf9f21` matches both its manifest and the prior candidate byte-for-byte.
- Independent `prove_split` replay succeeds: **5612→5613 rows**, unique IDs, **5611 unrelated decoded records exactly equal**, only one original parent replaced by retained theory span and new simulation record. This is record equality, not preservation of raw JSONL serialization bytes.
- Retained ID `TT-65-2024-BCA::dieu_6::khoan_3::diem_e::0027` contains exact old codepoint span `[0,519)`, physical page3. New ID `TT-65-2024-BCA::dieu_6::khoan_4::0060` contains the original `[519,1045)` simulation body plus only the pinned restored clause4 heading and separator; physical page4, clause4, no point. No historical serial0028 alias is invented.
- Removing the restored heading/separator and concatenating both bodies reconstructs the original parent **exactly**, SHA `c14bb9b39a8a2b8ef1b608c8129b56d708c50d38a95d65af6fec4a4b842567e8`. No numeric/legal body correction is introduced by this split.
- Authority/date/validity/source-MD metadata remain inherited unchanged. Content hashes and enriched text are refreshed to match the new bodies/paths; preserving validity metadata is not proof of current legal validity.
- TT65 source PDF SHA `99cb46231e3f555ae7c8949ff89445412cbfebc91452aa64b4c783b4252990e0` and prior visual audit SHA `07a6c6b8062471e8a7cfd2ddc515b8c83b76aafb30bf61d99e31f2b3227eb054` match. The helper checks the frozen visual transcription of clause4 heading and audited original body span. This is explicitly inherited visual attestation, not newly human-reviewed OCR.

### Record provenance ambiguity

Retained theory record has `page_start/page_end: 3/3`, but its shared `correction_provenance.source_pdf_page_1_based: 4` and span `[519,1045)` identify the **removed simulation body/correction event**, not retained text. Operation `remove_clause4_body_from_point_e` and migration manifest's destination page3/span `[0,519)` explain it, so body reconstruction remains valid. Nevertheless generic consumers may interpret that nested field as the record's source page and wrongly navigate to page4.

Before production migration, use explicit distinction between correction-event evidence and each destination's actual body/page provenance, with a narrow resolver regression asserting retained→page3 and new→page4. Do not mutate the frozen candidate to conceal this ambiguity. New indexes/embeddings must be versioned and independently tested; no live promotion follows from this structural proof alone.

## Integration gate

Accept these artifacts as **traceable offline candidates** for the declared zero-provider retrieval comparison, provided runs pin manifests, label the edition as candidate, keep old/new scores separate, and preserve original denominator/gates. Block any claim of fresh human approval, unseen-holdout improvement, current validity, or production readiness from these artifacts alone. Explicit pending-status/consumer handling and unambiguous retained-record PDF provenance are required before release promotion.

No validator, candidate, original corpus, Gold or score artifact was edited by this independent review.
