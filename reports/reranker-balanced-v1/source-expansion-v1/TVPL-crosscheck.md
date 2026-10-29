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
