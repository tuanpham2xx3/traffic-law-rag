# OCR cleanup run — Gemini 3.1 Pro via local 9Router

## Scope

This run creates an isolated review workspace for all fourteen selected OCR documents. Existing page-level Gemini reviews were reused; 25 pages were spot-checked through the local 9Router endpoint (`24` mapped spot-check rows plus the `TT-65` p.1 pilot), and the remaining six documents received their cached-review plus source-image cleanup pass.

The original OCR candidates and source PDFs were not modified.

## Output

`data/laws/preprocessed/clean-gemini-9router-20260908/`

- `*.clean.md`: clean, page-preserving Markdown candidates.
- `source_pdfs/`: copied source PDFs for side-by-side review.
- `ledgers/*.jsonl`: page-scoped accepted/rejected edits.
- `README.md`: per-document ranges and manual-review queue.
- `qa_report.json`: page continuity and residual-character QA.

## Document handling

| Document | Handling |
| --- | --- |
| TT-13-2025-BCA part 1 | Legal pages retained; p.30–94 normalized as forms; p.95 marked publisher-only. |
| TT-13-2025-BCA part 2 | All pages treated as non-normative appendices/forms. |
| TT-47-2024-BGTVT | p.28 onward treated as forms; checkbox glyphs normalized to `[ ]`. |
| TT-79-2024-BCA | p.37 onward treated as forms; known identifier/date OCR residuals corrected. |
| ND-241-2026 | Legal references corrected; p.32 onward treated as appendices. The severely collapsed provincial-code table on p.41 was reconstructed row-by-row from the rendered PDF page. |
| ND-165-2024 | High-risk pages received page-scoped, image-backed OCR cleanup (including p.19/p.30/p.41 and p.45 forms); p.76 retained as a verified empty-page note. |
| TT-65-2024-BCA | Header/stamp OCR noise removed; p.8–9 reconstructed as semantic forms. |
| TT-105-2026-BCA | Trailing `“Z7` noise removed; p.7–8 reconstructed as semantic forms. |
| LAW-TTATGTDB-2024-P1/P2 | Native legal text retained; page markers and cached reviews preserved. |
| LAW-DUONGBO-2024 | Native legal text retained; Article 84 p.67 fee and planning tables converted to labelled prose rows. |
| ND-168-2024 | Official-consensus candidate retained; full 111-page continuity and residual-character checks pass. |
| ND-238-2026 | Legal OCR corrected with cached Gemini review plus page-scoped fixes on p.1–14; p.7/p.11–12 scan noise removed. |
| TT-51-2025-BCA | Legal pages cleaned; p.4 plate-code table reconstructed as labelled rows. The source PDF repeats STT 16 for Khánh Hòa and Lai Châu; this is flagged for manual review. |

## QA result

- All fourteen outputs preserve contiguous page markers (719 pages total).
- All outputs have `0` Markdown table-pipe characters and `0` residual `§` glyphs.
- No replacement characters, question-mark OCR noise, or Unicode control characters remain in the selected outputs.
- The deterministic OCR checker reports only expected form-section labels such as `I.`/`A.`/`a.`; it reports no bad-character errors in the selected outputs.
- 25/25 fresh 9Router calls completed; no request was rejected. Cached reviews were reused for the other pages.
- Recorded fresh-review usage: 219,394 prompt tokens; 22,289 completion tokens (119,085 reasoning tokens).

## Final manual checks before indexing

1. Verify form field order and checkbox meaning in the appendices.
2. Visually verify ND-241 p.1 statutory references and the reconstructed p.41 table.
3. Visually verify the dense engineering/form table on TT-47 p.63.
4. Visually verify TT-51 p.4; keep the duplicate source STT 16 for Khánh Hòa/Lai Châu until resolved.
5. Compare the reconstructed Law Đường bộ p.67 amendment tables with the PDF.
6. Keep ND-238 p.11–12 in the legal review queue; scan noise is removed but these pages contain dense amendments.
7. Spot-check ND-165 p.1, 3, 6, 9, 11–12, 19, 21–25, 30–31, 35–38, 41–42, 45–49, 53, 55, 57, 60–62, 65, 67, 70, 72–75 against the source PDF; the page-scoped cleanup is applied but the document remains high-risk.
8. Do not synthesize ND-165 p.76 during chunking; it is an intentionally empty source page.
