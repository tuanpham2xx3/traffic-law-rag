# Question Controller Pilot: five training-quality examples

## Result

5/5 rows pass the pre-controller source, unit, label, pair-384, exact split and protected-scope gates. Actual active TRAIN admission: 0/5 because the authoritative 100-row controller has not yet been published.

Required facts: 9; candidate labels: 5 positive and 20 negative; max encoded query-passage length: 190/384 tokens.

## Corrections and evidence

- ND-156 question `unified37-pilot-b01-003`: PDF physical page 3 shows `kể từ`; the source Markdown OCR says `kế từ`. The parent is unchanged; only this derivative passage and unit quote are corrected and page-image evidence is pinned.
- ND-156 question `unified37-b02-a-030`: positive re-bound from the parser's false Điều 29 family to Phụ lục I, Ghi chú 1, PDF physical page 17 (printed page 4). The former negative is re-bound from Điều 29 to Phụ lục IV, physical page 34.
- Appendix I/IV have no matching exact chunk rows in the parent split file. New exact witness rows are derived in this pilot revision from the document's uniform `source-doc-group::ND-156-2024` TRAIN assignment; source group split parent and both Gold/source-block registries are pinned. The split parent remains unchanged.
- Other reviewed PDF pages: ND-156 physical page 3; ND-184 physical page 46; ND-67 physical pages 5–6. Only those question source spans were visually verified; no source edition was promoted.

## Training use boundary

These rows are gate-valid pilot examples, not active TRAIN rows. Do not feed them into the training loader until Task 6 migrates the full 100-row set and Task 7 publishes the single authoritative controller. No current-law validity claim is made.

Provider calls: 0. Gold/test question text opened: no.

See `summary.json` and `manifest.json` for counts and SHA-256 pins.
