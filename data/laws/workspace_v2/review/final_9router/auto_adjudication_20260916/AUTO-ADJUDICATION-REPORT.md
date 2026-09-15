# Auto-adjudication report — 2026-09-16

## Scope and safety

- Human decisions imported from both review exports: **71** (67 accepted, 4 rejected).
- Gemini model: `ag/gemini-3.1-pro-low`, through local 9Router.
- Gemini reviewed **494** remaining proposed OCR patches using exact page context and compact human examples.
- This folder is a candidate only. `workspace_v2/documents` and production corpus were not modified.

## Decisions

| Decision | Count |
| --- | ---: |
| Gemini accept | 355 |
| Gemini reject | 88 |
| Gemini defer | 51 |
| Applied to candidate | 416 |
| Kept as-is after Gemini reject/defer | 116 |

Applied items are the 40 human-accepted corrections plus low/medium-risk patches that passed type-specific confidence rules (word breaks >= 0.90; layout/strange character >= 0.95; garbage deletion only at 0.99 with a tiny token). Remaining numeric/legal-marker/mojibake edits were not auto-applied from text alone.

## Residual review

The user-reviewed high-risk items have been resolved: **no risk-high item remains**. The remaining medium/low cases were finalized automatically: 75 were kept because Gemini rejected their patch and 41 were kept because Gemini deferred for lack of evidence. There is no manual review queue left.

## Candidate content

`documents/` contains a complete copy of **21/21** reviewed Markdown documents. The deterministic OCR checker found no resolved prior warning and 7 additional warnings; all 7 are expected form headings introduced by human-approved Roman numeral corrections (for example `I. Thành phần`), not a new OCR corruption.

## Artifacts

- `manual_decisions.json`: durable copy of browser decisions.
- `gemini_adjudications.jsonl`: every Gemini decision and usage metadata.
- `application_ledger.jsonl`: exact applied/non-applied status per patch.
- `documents/`: complete, isolated candidate corpus.
- `summary.json`: machine-readable run summary (509,103 Gemini tokens through 9Router).
- `final_decision_ledger.jsonl`: final per-patch disposition, including 416 applied and 116 explicitly kept-as-is.
- `ocr-review-residual.html`: final UI state with zero pending issue.
