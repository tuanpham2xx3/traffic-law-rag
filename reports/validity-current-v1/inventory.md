# Current corpus validity inventory

Date: 2026-10-12 (Asia/Bangkok). Read-only source-relative inventory; original PDF review and external current-validity certification remain separate checks.

## Pinned input and actual coverage

Input: `reports/production-candidate-20261010/P4/source-corpus.jsonl`.
SHA-256: `f32e3c3adb2ae04fbc9654bfcc18ca7d952cde4a0054d99b00e4ab34aed63a9e`.
5,612 chunks, 20 corpus document IDs. 4,850 chunks have `effective_date_verified=true`; 4,849 have a fixed date and one has a conditional schedule. 762 lack verified validity. Existing embedded metadata has 36 unique validity states and 8,932 source-reference occurrences, all resolving in this pinned corpus.

| Corpus ID | Chunks | Verified |
|---|---:|---:|
| 08-VBHN-BTC-2023 | 94 | 0 |
| LAW-DUONGBO-2024 | 755 | 755 |
| LAW-TTATGTDB-2024-P1 | 228 | 0 |
| LAW-TTATGTDB-2024-P2 | 651 | 651 |
| ND-165-2024 | 686 | 686 |
| ND-166-2024 | 219 | 0 |
| ND-168-2024 | 1098 | 1098 |
| ND-238-2026 | 135 | 135 |
| ND-241-2026 | 270 | 270 |
| TT-105-2026-BCA | 35 | 35 |
| TT-11-2024-BGTVT | 19 | 0 |
| TT-13-2025-BCA-P1 | 187 | 187 |
| TT-238-2016-TT-BTC | 91 | 0 |
| TT-40-2025-BXD | 21 | 0 |
| TT-47-2024-BGTVT | 291 | 291 |
| TT-51-2025-BCA | 53 | 53 |
| TT-55-2022-TT-BTC | 84 | 0 |
| TT-65-2024-BCA | 61 | 61 |
| TT-79-2024-BCA | 628 | 628 |
| TT-13-2025-BCA-P2 | 6 | 0 |

Missing coverage is 528 chunks in six added documents, plus 228 LAW-TTATGTDB P1 chunks and six TT13 P2 form/table chunks. Split PDF IDs are aliases, not separate laws.

## Old metadata is not the live metadata

Both `validity_overrides.yaml` and `validity_overrides.ocr_migrated.yaml` have 12 documents, five provisions, 26 chunk overrides, and 38 source-reference occurrences. All 38 source references are absent from this pinned corpus. Only four of their 26 override chunk keys exist. Both reference unsplit IDs `LAW-TTATGTDB-2024` and `TT-13-2025-BCA`, absent from corpus document IDs. Reapplying these files directly would break provenance and coverage. Reconstruct candidate metadata from the embedded corpus validity states, remap explicit document/provision aliases, and validate every source reference.

## Source proposals for the six new documents

Exact source text, physical page fields, and UTF-8 text SHA-256 are in `source-proposals.json`. Source PDF paths are absent in these corpus rows; resolve with the existing citation/PDF manifest, rather than inventing a filename or assuming a printed page number.

| Document | Own corpus clause | Source-relative start | Additional required interpretation |
|---|---|---|---|
| ND-166-2024 | Điều 28 khoản 1, PDF p19 | 2025-01-01 | Điểm đ khoản 1 Điều 16 starts 2026-01-01; target `ND-166-2024::dieu_16::khoan_1::diem_dd::0135`, PDF p12. |
| TT-11-2024-BGTVT | Điều 5 khoản 1, PDF p3 | 2024-06-15 | No expiry/repeal clause found in this local document; this does not prove current in-force status. |
| TT-238-2016-TT-BTC | Điều 4 khoản 1, PDF p2 | 2017-01-01 | Replaces TT114/2013 and TT132/2014; TT55 later changes provision and fee appendix, not an automatic whole-document repeal. |
| TT-55-2022-TT-BTC | Điều 3 khoản 1, PDF p2 | 2022-10-08 | Điều 1 amends khoản 1 Điều 3 TT238; Điều 2 replaces its fee schedule. Preserve VAT and certificate-cost interpretation by time. |
| TT-40-2025-BXD | Điều 5, PDF p3 | 2026-01-20 | Local text gives start date and new price mechanism but contains no explicit repeal of TT11/TT238/TT55. Do not infer whole-document repeal from subject overlap. |
| 08-VBHN-BTC-2023 | Opening/footnote, PDF pp1-2 | No independent normative start | Consolidates TT238 effective 2017-01-01 with TT55 amendment effective 2022-10-08. Explicitly says it does not replace those two circulars. Consolidation/authentication date is not an independent commencement date. |

ND166 Điều 28 khoản 2 points a-d ends ND95/2009, ND139/2018, ND30/2023 and ND121/2024 from its general start. They are outside corpus, so record the external document relation without fabricating target chunk IDs. Điều 27 khoản 1 permits already-certified inspection facilities to continue through 2028-12-31 under its stated condition; this is a transition deadline for that situation, not ND166 whole-document expiry. Điều 27 khoản 5 preserves earlier-filed dossier handling under prior rules; preserve this exception when evaluating repeal.

## Alias and provision exceptions requiring explicit repair

1. Alias LAW-TTATGTDB P1/P2 to one legal identity, but retain each physical PDF/page provenance. P2 `dieu_88::khoan_1::0618` is the 2025-01-01 general-date evidence. `dieu_88::khoan_2::0619` makes khoản 3 Điều 10 effective 2026-01-01, whose content is in P1 and currently lacks metadata. Do not copy the general date over that exception.
2. Alias TT13 P1/P2 to one legal identity. Its effective clause is P1 Điều 14 khoản 1; P2 six table rows are forms, not operative law. Date inheritance must preserve form role and not authorize legal advice solely from a blank/form template.
3. ND168 has one conditional emissions provision with no nationwide fixed date. Keep its condition/schedule and location requirements; a document general date cannot resolve that conditional case.
4. Existing amended-by relations may retain stale `future_effective` hints (e.g. ND238 date 2026-08-15 is past as of 2026-10-12). Compute status against requested date; a static hint cannot override a date.
5. ND238/TT105 future exceptions must retain their source-specific 2027/2028/2029 dates. A general amendment document start does not make every amendment operative immediately.

## Actual runtime integration observed locally

`traffic_corpus/validity.py` applies metadata during corpus enrichment and validates source/provision references when requested; default path is the old `validity_overrides.yaml`.
`traffic_rag/runtime/__init__.py` around line 1621 checks cited context on validity questions using `effective_date_verified`, refusing missing metadata. `source_verification.py` also checks required validity support. A non-null date and verified flag is not a complete as-of-date, exception, amendment, transition, or expiry evaluator.
`typed_effective_dates.py` returns `shadow_only=true`, `may_override_guard=false`, `current_validity_verified=false`; it extracts a limited exact grammar. Date statement, question coverage and source excerpt helpers use this module. This inventory is local code plus the pinned previously downloaded corpus, not a fresh proof of deployed live code state.

## Review boundaries

Source proposals are exact corpus facts, not automatic legal-currentness certification. Original PDF review should verify dates, titles, exception targets, footnotes and actual physical pages. Current applicability requires checking additional amendments/repeals outside this closed corpus. Keep unspecified expiry fields null/unknown rather than treating absence of an expiry clause as perpetual validity. A requested date before the earliest corpus-covered version may require an explicit historical coverage gap.
