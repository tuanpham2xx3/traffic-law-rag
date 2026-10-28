# S3 source cleanup checkpoint — 2026-10-29

Status: **STOP_NOT_MET_SOURCE_LEGIBILITY_AND_LAYOUT** for source promotion.
This is an unapproved review edition, not a100% clean corpus certificate.

- Inventory:18 physical PDFs,1154 physical pages; all retained.
- Additional image review:931 pages,927 structurally valid proposals;
  four protocol failures retained with separate source-image corrections.
- Legacy provenance recovery:37/37 new raw-response-backed proposals.
- Current-draft cleanup:170/170 reviewed,141 resolved proposals,29 held.
- Independent source audit of29 held pages:14 source-verified corrections,
 15 remain blocked. Revisions v5 preserve original raw and revision history.
- Cumulative review reservation:1415/1500 requests,
 14145225/15000000 reserved tokens. This is a local conservative budget,
 not a provider quota percentage or exact invoice.
- No corpus, training set or production model was promoted.

## Current draft roots

- `reports/reranker-balanced-v1/remaining-source-drafts-v5`:13 PDFs/931 pages.
- `reports/reranker-balanced-v1/prior-mixed-drafts-v5`:3 PDFs/211 pages.
- `reports/reranker-balanced-v1/pilot-source-drafts-v1`:2 PDFs/12 pages.

## Fifteen blocked physical pages

| Document | PDF pages | Verified blocking condition |
|---|---|---|
| ND-158-2024-PART1 |162,164,166,168,170,172,174| Watermarks/scan marks obscure text; full multilingual transcription cannot be verified. |
| TT-12-2025-BCA-PART1 |53,57| Mirrored damaged scans; some glyphs remain uncertain after viewing derived images. |
| TT-12-2025-BCA-PART1 |113–116| Tiny multilingual IDP facsimiles/security backgrounds; not all text verified. |
| TT-14-2025-BXD-PART1 |19,21| Calendar/group cell mapping requires manual comparison; source-readable proposal does not prove faithful full mapping. |

Evidence: `codex-final-unresolved-nd158-v1/source-dispositions.json`,
`codex-final-unresolved-bca-v1/source-dispositions.json`, and
`codex-final-unresolved-other-v1/source-dispositions-v2.json`.
Only source-verified eligible proposals were overlaid; blocked proposals were
not passed through an adapter that would reset unresolved to zero.

## Remaining review limitations

Post-v5 heuristic reports retain1266 numerical-edit flags,2045 repeated-run
flags,253 placeholder flags,65 table-layout flags and26 unresolved page/issue
flags. Counts overlap; many runs are legitimate form furniture. They are not
counts of confirmed errors. No global deletion is authorized from these flags.
The15 source blockers are not the only pages needing final human approval.

Next locked action: review the combined unapproved HTML against source PDFs,
obtain readable source/review decisions for blocked pages and disposition the
remaining table/form flags before S3 PASS or any training admission.
