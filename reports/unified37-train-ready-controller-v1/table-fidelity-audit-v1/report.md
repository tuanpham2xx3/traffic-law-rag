# TT17/TT19 appendix structure audit

All15 indexed operation scopes have a source-bound structural inventory. Gate: `PASS_STRUCTURAL_AUDIT_WITH_SCOPED_QUARANTINE_NOT_PAYLOAD_CERTIFICATION`. Full table fidelity0; TRAIN admissions0; provider calls0. C3 remains incomplete.

| Determination | Operations | Meaning |
|---|---:|---|
| Bounded form field inventory PASS | 2 | TT17 Appendix VI/VII: selected labels appear in native PDF and exact Markdown; form images reviewed. This does not certify every content character or physical form layout. |
| Diagram-dependent scope quarantined | 2 | TT17 Appendix II and TT19 Appendix05 contain source figures absent from the Markdown representation. Text-only propositions require their own evidence gates. |
| Ragged Markdown tables quarantined | 2 | TT17 Appendix VIII and TT19 Appendix06 have inconsistent row/header widths. |
| Table/form content not yet independently certified | 9 | Inventories and exact hashes exist; no table fidelity inference from consistent syntax or detector output. |

## Verified structural findings

- TT17 Appendix II, physical PDF p12: the source diagram includes a `3,0m` start-area dimension. The selected Markdown has no corresponding image/diagram serialization or that dimension. This is missing diagram information, not a claim that the prose OCR is wrong. Quarantine geometry-dependent questions until a source-bound diagram representation is added in a new revision.
- TT19 Appendix05, p15: source has two figure groups (incorrect/correct loading and load shift uphill). Markdown retains captions and prose without the figure information. Keep figure-dependent claims outside admission until the needed information is represented.
- TT17 Appendix VIII, p66: three ragged rows detected at scope-local lines1043–1045 (StudentId, SessionGuid, StartTime). They have six cells against the five-column separator in their parsed table run. Multiline fragments and merged source cells need a page-specific grid reconstruction. The detected count is not an exhaustive count of source table errors.
- TT19 Appendix06, p16: the source has four leaf columns under a grouped size heading. The first Markdown header has three cells against its four-column separator/body. All eight data rows match the bounded visual transcription saved in `visual-review.json`, including height/width values. Repair the header representation in a separate derivative; do not change the legal values.

## Inventory limits

The native PDF detector yielded89 **candidate grids**, including false table-like detections on form/layout blocks; these are not89 established tables. Markdown yielded35 table runs, which can split one table across pages or include malformed fragments. These counts are diagnostic and must not be reported as whole-source table counts.

TT19 official pages are scanned with no native text extraction. Their six scopes use pinned existing OCR as explicitly labeled fallback; native detector zero cannot prove absence of tables. Exact selected-Markdown scope hashes identify the data reviewed and do not certify its fidelity.

`audit.jsonl` contains15 source/page/hash-bound determinations. `detected-table-inventory.json` preserves candidate native grids, coordinates, cells/hashes and Markdown row widths/line hashes. `visual-review.json` records the six complete source pages actually reviewed and the independently transcribed8-row TT19 grid. `review-pages/` holds those images. The current source corpus, earlier index, parent controller and manifests were not rewritten.

## Verification and next action

```powershell
py -3 reports/unified37-train-ready-controller-v1/table-fidelity-audit-v1/verify_audit.py
```

This verifier checks all source, image, receipt and output hashes and reconstructs the inventory in memory without exports. It preserves full fidelity=false and TRAIN=false. Next: create targeted source-bound repairs for TT17 p66 and TT19 p16 headers/cells, and source-linked diagram records for TT17 p12 and TT19 p15. Independently review the remaining9 table/form payloads before certifying content fidelity. Respect the prior user appendix approval and avoid requesting that approval again.
