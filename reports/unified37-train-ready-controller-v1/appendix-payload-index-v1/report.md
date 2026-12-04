# BXD appendix payload index — bounded checkpoint

Gate: `PASS_BOUNDED_APPENDIX_LOCATOR_AND_TEXT_INDEX_ONLY`.

Fifteen operation records now have verified physical start/end page boundaries, exact selected-Markdown page-range slices, full scoped text hashes, source PDF hashes, and source/target appendix identities. This does not close C3: table fidelity, payload content fidelity, reverse relation closure, Gold/heldout and split admission remain unverified. Provider calls = 0; TRAIN admissions = 0.

| Source appendix | Physical PDF pages | Target in earlier instrument |
|---|---:|---|
| TT17 I | 1–11 | TT14 XXVIII (add) |
| TT17 II | 12–13 | TT14 XXIX (add) |
| TT17 III | 14–27 | TT14 I |
| TT17 IV | 28–30 | TT14 II |
| TT17 V | 31–34 | TT14 XV |
| TT17 VI | 35 | TT14 XVI |
| TT17 VII | 36 | TT14 XIX |
| TT17 VIII | 37–70 | TT14 Mẫu số 2 Phụ lục XXII |
| TT17 IX | 71–72 | TT14 XXVII |
| TT19 01 | 7–8 | TT12 I |
| TT19 02 | 9 | TT12 II |
| TT19 03 | 10–12 | TT12 III |
| TT19 04 | 13–14 | TT12 IV |
| TT19 05 | 15 | TT12 XII |
| TT19 06 | 16–17 | TT12 XVI |

TT17 appendix headings agree with the native PDF text and visual source tops. TT19 has no native extractable text on its appendix pages: all17 source page tops were visually reviewed to verify its six starts, and its last page17 was reviewed. TT17 last page72 was also reviewed. Images and source hashes are pinned by `boundary-review.json` and `visual-review-manifest.json`.

Nine TT17 payloads have nonempty full native PDF extraction. Six TT19 payloads use the exact pinned existing selected-Markdown OCR slices as fallback. The files ending `.pdf-native.txt` for TT19 intentionally contain no substantive native extraction; this does not mean those PDF pages are blank. The fallback is explicitly labeled `existing_selected_markdown_ocr` and is not newly reviewed OCR or certified table text.

`index.jsonl` contains all15 bound rows. `payload-text/` contains30 exact scope text files:15 selected Markdown slices plus15 native extraction attempts. Original source files, historical reports and the parent controller's manifest have not been rewritten.

Commands:

```powershell
py -3 reports/unified37-train-ready-controller-v1/appendix-payload-index-v1/render_boundaries.py
py -3 reports/unified37-train-ready-controller-v1/appendix-payload-index-v1/build_index.py
py -3 reports/unified37-train-ready-controller-v1/appendix-payload-index-v1/build_visual_receipt_manifest.py
py -3 reports/unified37-train-ready-controller-v1/appendix-payload-index-v1/verify_index.py
```

The verifier is read-only: it reconstructs scoped text and boundaries in memory, checks source/output/image/receipt hashes and compares exact bytes; it does not export or rewrite manifests. It passed with15 boundaries,15 Markdown bindings,9 native scopes,6 OCR fallback scopes, table fidelity0, admission0.

Next locked action: inspect each full scoped payload's actual table/form content and bind rows/cells/units before certifying content fidelity. The user's prior appendix approval remains a separate human disposition; no repeated manual queue is requested here. C3 reverse marker discovery remains an independent unfinished obligation.
