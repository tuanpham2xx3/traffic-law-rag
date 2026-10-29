# Secondary web text cross-check — 2026-10-29

User requests searching thuvienphapluat.vn for cleaner web text. Initial search
found the following matching instrument pages; this is not a completed15-source
coverage or semantic equivalence audit.

- TT12/2025/TT-BCA: https://thuvienphapluat.vn/van-ban/Giao-thong-Van-tai/Thong-tu-12-2025-TT-BCA-sat-hach-cap-giay-phep-lai-xe-su-dung-giay-phep-lai-xe-quoc-te-645271.aspx
- TT14/2025/TT-BXD: https://thuvienphapluat.vn/van-ban/Giao-thong-Van-tai/Thong-tu-14-2025-TT-BXD-dao-tao-lai-xe-boi-duong-kiem-tra-kien-thuc-phap-luat-giao-thong-duong-bo-664151.aspx
- ND158/2024/ND-CP: https://thuvienphapluat.vn/van-ban/Giao-thong-Van-tai/Decree-158-2024-ND-CP-Road-Transport-644980.aspx
- ND218/2026/ND-CP amendment candidate: https://thuvienphapluat.vn/van-ban/Giao-thong-Van-tai/Nghi-dinh-218-2026-ND-CP-sua-doi-Nghi-dinh-158-2024-ND-CP-hoat-dong-van-tai-duong-bo-711730.aspx

TT12 andTT14 pages were opened successfully. Presence of web text does not
establish every appendix/table is HTML text. Next: verify original vs amended
edition, complete section/appendix coverage, and quote-level discrepancies
against official PDF. Preserve URL/access date and page mapping. Use secondary
text to diagnose OCR; do not silently replace an original edition with amended
or consolidated text or remove source-legibility blocks from search snippets.
No corpus edits or source promotion performed by this lookup.

## Free public amendment lookup — ND151 Article7

Official Gazette PDF for ND184/2025:
https://congbaocdn.chinhphu.vn/CongBaoCP/CongBao/2025/7/45447/57471-1-927-928.pdf
Search evidence identifies Article27(1) amending the title of ND151 Article7
to add vocational education establishments, and Article27(2) replacing
Article7(2) including that education scope. This verifies a specific amendment
behind the combined amend-guidance marker; the marker alone is not evidence.

Further amendment source:
https://congbao.chinhphu.vn/van-ban/nghi-dinh-so-236-2026-nd-cp-469899.htm
Official page confirms ND236/2026 amends ND151 as amended by ND184/2025,
issued2026-06-26/effective2026-07-01. This does NOT establish ND236 amends
Article7 specifically or that the amendment chain is exhaustive.
Retain original and amending instruments separately; create a derived
effective-text edition with paragraph-level sources/dates only after complete
clause and temporal verification. Do not overwrite OCR source editions.

## Reusable skill checkpoint — 2026-10-29

Created `.codex/skills/tvpl-legal-text-crosscheck/` to preserve the approved
workflow: exact instrument identity, TVPL article text, DOM marker discovery,
bidirectional amendment/guidance closure, official-source verification,
edition-aware OCR diff, provenance hashes, and Gold-blocked/component gates.
The skill includes a dependency-free marker extractor and artifact schema.
Validation passed against the supplied `data-type="amend-guidance"` example.
This checkpoint creates no corpus, Gold, TRAIN, or OCR-edition mutation.

## Approved full intake execution — 2026-10-29

Scope: all 15 new legal instruments represented by 18 physical PDFs and 1154
pages in `full-source-review-input-v2/full-source-review-manifest.json`.
Execution artifacts: `tvpl-crosscheck-v1/`, split into BCA, BXD and decree
tracks. Existing source editions and their manual-review gate stay immutable.

Checkpoints, in order:
1. Pin all 18 OCR draft/PDF hashes against the existing review manifest.
2. Search all 15 instruments on TVPL; record query/results/disposition.
3. Save accessible HTML, text and amendment/guidance marker inventory per
   instrument, distinguishing unavailable pages and edition uncertainty.
4. Trace markers through operative amendment/guidance clauses and official
   sources; retain unverified relation edges and queued searches explicitly.
5. Compare aligned legal articles against OCR, preserving original page map;
   proposed corrections require official evidence and a new revision.
6. Aggregate all tracks, verify saved hashes and report per-instrument gates.

PASS requires every instrument's required gates and source verification to be
complete. STOP_NOT_MET_EXTERNAL_SOURCE_ACCESS applies only after public search,
direct fetch and browser alternatives have been tried and inaccessible source
content prevents verification; record exact URLs/errors and remaining work.
Source legibility/manual approval remains a separate S3 STOP and cannot be
cleared by web text alone. A partial lookup is not full completion.

### CloakBrowser bounded test

Installed cloakbrowser0.6.4 in isolated `.venv-cloak-test`, using the available
free Chromium146 binary; latest155 requires GitHub login/free key and was not
tested. Command: `.venv-cloak-test/Scripts/python.exe tools/ops/test_cloak_tvpl.py`.
Evidence: `tvpl-crosscheck-v1/cloak-test-v1/result.json` plus per-document HTML,
text and marker snapshots/hashes. Headless default/no proxy test:2/3 bodies
retrieved. TT14BXD197147 characters/33amend-guidance markers; TT12BCA79348
characters/0observed markers; ND184 remained challenge with no legal body.
TT14 initial HTTP403 was followed by successful DOM content; record initial
status separately from final DOM availability. Zero observed markers does not
certify complete relation closure. No corpus corrections/promotions performed.
Next: use successful snapshots for comparison; keep failed-source browser
retry/manual verification separate. This sample does not prove universal access.

### User-verified browser capture

User completed browser verification. Preserved project-only profile outside
the repository under LOCALAPPDATA/GP; no cookie/key stored in report. Captured
all15 TVPL page DOMs with `tools/ops/capture_tvpl_verified_profile.py` into
`tvpl-crosscheck-v1/verified-browser-v1/`:15/15 body-accessible snapshots,
1738303characters and209observed amend-guidance markers. These are raw DOM
access counts, not semantic or language verification. ND158 snapshot is English
and must be replaced by verified Vietnamese text; ND151 DOM contains mixed
language anchors requiring section isolation. Therefore no full OCR diff or
relation closure PASS yet. All original18 PDF/draft hashes verified unchanged.
