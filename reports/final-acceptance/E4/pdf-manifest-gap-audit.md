# Citation/PDF manifest gap audit — 2026-10-04

Status: LOCAL FIX TESTED; live/upload unchanged by this audit. Original
`baseline-pdf-inventory-v1/citation-pdf-audit.json` remains immutable FAIL.

## Root causes separated

1. Eight `doc_id_mismatch` reasons were auditor false positives. Table IDs use
   `table::<DOC>::pN::tN::...`; `table` is the namespace, not the document.
   `tools/eval/audit_live_citations_pdf.py::citation_location` now parses the actual
   second component. Legal location, resolver identity, page, URL and verification
   checks are unchanged. Read-only live resolve of all20 sampled IDs returned20,
   missing0; all8 table document checks now pass. Remaining metadata failures:
   invalid PDF URL7 and PDF page URL mismatch7. Whole audit additionally counts
   missing PDF URL7:21 real reasons across7 document mappings, not29 real defects.
2. Seven corpus `doc_id` values are absent from deployed `_PDF_KEYS`. Resolver
   returns verified citations with correct IDs/pages but null `pdf_url` and
   `pdf_page_url`. Existing unsplit `TT-13-2025-BCA` mapping does not cover the
   actual `...-P1`/`...-P2` corpus identities. The five fee-document mappings are
   also missing. None of those corpus records has an explicit `pdf_url` override.
3. TT13 original PDFs already exist publicly and match local source bytes exactly.
   The five fee PDFs return404 at the proposed canonical `laws/pdfs/fees/` keys.
   This proves those public keys are not available, not that no alternative key
   exists anywhere in a private bucket. No R2 object was uploaded/deleted here.

## Read-only deployed evidence

- Daytona sandbox: `75d25fe0-ca13-4bcc-aa82-d00ab69ea1f7`.
- Deployed source inspected via authenticated SDK, not by printing env/secrets:
  `/home/daytona/traffic-rag/app/current/traffic_rag/runtime/citations.py`.
  SHA256: `e5f4b4afd1230a0bf4207814b2a0c5152017bb202dcdf358eea160985447f8ef`.
  Public `_PDF_KEYS` contains the19 original entries and none of the7 needed aliases.
- `/home/daytona/traffic-rag/corpus/current/corpus-manifest.json` SHA256:
  `18c748406fe30ba045f7b11c9408fe96bb601e128febad1fba02a1fa084975fa`.
  Version `corpus-v2-20260926-validity-v10-new`; fingerprint
  `638abbccf1069a35ac3e9c2a74c5f8cf3bde705a0a0a6b2eeb04344f1067d7f5`.
  Manifest is a file-integrity inventory, not a document-to-PDF URL registry.
  Its chunks entry is17,284,536 bytes/SHA256
  `f32e3c3adb2ae04fbc9654bfcc18ca7d952cde4a0054d99b00e4ab34aed63a9e`,
  matching the frozen source corpus used for local record inspection. This is
  manifest equality, not a fresh whole-file remote hash measurement.
- Live `POST https://apipl.tuanpq.com/v1/citations/resolve` reconfirmed HTTP200,
  all7 affected samples resolved/verified, null PDF URLs. Examples include
  `table::TT-13-2025-BCA-P1::p90::t1::schema` and
  `table::TT-13-2025-BCA-P2::p2::t1::(1)`.

## Exact proposed mapping and source files

All relative keys below are under `https://pdf.tuanpq.com/laws/pdfs/`.
All source paths are under
`C:/PROJECT/GP-corpus-clean-v2/data/laws/raw/`; no new source PDF was invented.

| Corpus doc_id | Relative source/public key | Local pages | Local bytes | Public probe / action |
| --- | --- | ---: | ---: | --- |
| TT-13-2025-BCA-P1 | amendments/TT-13-2025-BCA__phan1.pdf |95|1,173,013|200, PDF, byte-identical; alias only |
| TT-13-2025-BCA-P2 | amendments/TT-13-2025-BCA__phan2.pdf |12|356,934|200, PDF, byte-identical; alias only |
| 08-VBHN-BTC-2023 | fees/08-VBHN-BTC-2023.pdf |10|443,635|404 at proposed key; upload required if no verified existing alternate |
| TT-11-2024-BGTVT | fees/TT-11-2024-BGTVT.pdf |4|1,527,620|404 at proposed key; same |
| TT-238-2016-TT-BTC | fees/TT-238-2016-TT-BTC.pdf |7|348,874|404 at proposed key; same |
| TT-40-2025-BXD | fees/TT-40-2025-BXD.pdf |3|386,787|404 at proposed key; same |
| TT-55-2022-TT-BTC | fees/TT-55-2022-TT-BTC.pdf |8|375,927|404 at proposed key; same |

The five missing canonical fee objects total3,082,843 bytes (~2.94MiB). TT13 public
responses are `application/pdf`, with no attachment disposition and correct PDF
magic. Fee404 responses are HTML, not valid PDFs. Probe results describe the
observation time, not a guarantee about future storage state.

Source SHA256 (also public SHA for the two confirmed TT13 files):

```text
TT-13-P1 4282ba2b733106f409535529557cfe1d2e6f81ee4248b08e05b63d3b91bf019c
TT-13-P2 496683f3bc6aaa562d93cd879f85e2557de0435dda95dfd8181227f3fdd2d8b5
08-VBHN 24284b4b3080e62c6c805c033568a56b2437d95e135cfd6be07903f433216744
TT-11   c1a4e03922df7fb76fb3f4341ee765d27ea62cf6550754c700bace59363a5642
TT-238  5a4887a8233b6545a5b38988c8f889e6d416258f52d60a8c91ba0ee93e6d69b5
TT-40   3eebbc4f817e66f7c0e79fa1ed3979246d90d748fb8c0cb297067ca299785588
TT-55   53e2fcf5c466ab98d4507ef4d3e5f300516d61a0ecddc5726cf98a74ab9ed11c
```

Frozen corpus record maxima fit local PDF page bounds: TT13P1=90/95,
TT13P2=2/12,08VBHN=10/10,TT11=3/4,TT238=7/7,TT40=3/3,TT55=8/8.
These bounds do not visually prove source alignment or every citation's meaning.

## Local correction and controlled rollout plan

Already changed locally only:

- `traffic_rag/runtime/citations.py`: add exactly the7 mappings above, preserving
  every old URL, original unsplit TT13 behavior and existing explicit source URL
  precedence. No corpus text/IDs, routing, verifier or app version changed.
- `tests/production/test_cit01_citation_resolver.py`: mappings, split table IDs,
  page URL construction, existing mappings/explicit precedence/unknown fallback.
- `tools/eval/audit_live_citations_pdf.py` and its tests: namespace correction
  with wrong-doc/path/page/verification negative controls.
- Combined narrow tests:44/44 pass. Not a full BE suite or live deploy proof.

Main-controlled next actions:

1. Verify actual R2 project bucket/account and object inventory without revealing
   credentials. Reuse a byte-identical canonical object if present; otherwise
   upload only the five verified fee PDFs to `laws/pdfs/fees/<filename>`, with
   `Content-Type: application/pdf` and inline/no-attachment disposition. No broad
   cleanup, bucket move, old object overwrite or corpus regeneration is needed.
2. Re-download public objects and compare the SHA256/page count above; check
   CORS/inline/range behavior as required by the existing viewer.
3. Prepare a versioned narrow deployed patch against the actual live resolver
   source (do not replace live runtime with older local runtime). Pin old/new file
   hashes, release manifest and rollback copy; main decides deployment/restart.
4. Resolve all20 document samples again after rollout: expect seven non-null
   canonical PDF/page URLs. Run the corrected full citation/PDF audit into a new
   immutable directory; keep the original29-reason report unchanged.
5. Check real viewer tabs/pages and right-hand citations, including TT13P1/P2 and
   each fee source. HTTP200 alone is not UI acceptance. Citation IDs/grounding and
   PDF content remain unchanged. Record the new release/hash and remaining gates.

This task performed no upload, deployed edit, service restart or live mutation.
