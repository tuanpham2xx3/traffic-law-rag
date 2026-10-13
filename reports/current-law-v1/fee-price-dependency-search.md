# TT40 maximum-price decision dependency

Research/cutoff: 2026-10-13. Outcome: **UNRESOLVED_ENACTED_MAXIMUM_PRICE_DECISION**. This bounded discovery does not establish that no decision exists or that historical TT238 prices remain applicable.

## Query log

All queries were executed with the web search tool. A missing exact enacted decision in results is not a complete database search or proof of non-enactment.

1. `site:moc.gov.vn "giá tối đa" "40/2025/TT-BXD"`: official TT40 PDF surfaced; dependency on a Ministerial decision, not a identified numbered decision.
2. `site:congbao.chinhphu.vn "giá tối đa" "kiểm định" "2026"`: unrelated Gazette containers; no exact road-inspection price decision.
3. `site:vanban.chinhphu.vn "giá tối đa" "kiểm định" "2026"`: no exact enacted dependency located.
4. `site:moc.gov.vn "Quyết định" "giá tối đa dịch vụ kiểm định"`: draft road-inspection circular and unrelated ship/industrial inspection drafts; no admissible price decision.
5. `"giá tối đa" "miễn kiểm định lần đầu" "Quyết định" "2026"`: TT40, secondary commentary and Gazette TT40 containers; no exact official enacted decision.
6. `site:moc.gov.vn "giá tối đa" "xe cơ giới" "QĐ-BXD"`: no exact operative price decision.
7. `site:vr.org.vn "giá tối đa" "2026"`: no exact price decision surfaced.
8. `site:congbao.chinhphu.vn "miễn kiểm định lần đầu" "Quyết định"`: TT40/TT11 publication containers and unrelated entries; no exact enacted dependency.
9. `"kiểm định" "giá tối đa" "QĐ-BXD" "2026"`: irrelevant or secondary results; no exact numbered decision.
10. `site:moc.gov.vn "mức giá tối đa" "kiểm định" "2026"`: no exact enacted dependency.
11. `site:vr.org.vn "40/2025/TT-BXD"`: official sector news discusses dissemination of TT23 and TT40 but does not identify the price decision.
12. `site:vanban.chinhphu.vn "kiểm định" "giá tối đa" "Quyết định"`: unrelated measurement law/old vehicle procurement records, no exact price dependency.

## Sources and access outcomes

- Official enacted TT40 PDF indexed: https://www.moc.gov.vn/Images/FileVanBan/BXD_40-2025-TT-BXD_28112025.pdf . Direct web-reader open returned **Internal Error**; indexed content available. This is an access limitation, not HTTP404 or proof document is absent. Index describes concrete prices capped by a separate decision; no numbered price decision identified.
- Gazette TT40 publication container indexed: https://congbao.chinhphu.vn/van-ban-dang-cong-bao/trang-216.htm . Contains TT40 and empty relation counts; those counts do not establish closure or exclude an administrative pricing decision.
- Official sector news indexed: https://www.vr.org.vn/tin-tuc-su-kien/Pages/ListNews.aspx?ItemID=10688&OriginalUrl=vn%2Ftin-tuc-su-kien%2Ftin-tuc-chuyen-nganh%2Fnam-2025-danh-dau-buoc-chuyen-bien-cua-linh-vuc-dang-kiem-xe-co-gioi-duong-bo-10688.html . Disseminates TT23/TT40, not the missing decision.
- Official planning/report PDF indexed: https://moc.gov.vn/Images/editor/files/Nam%202025/BXD_75-KL-TTr_12052025.pdf . Mentions task to build/issue a maximum-price decision; **not itself an enacted pricing decision**.
- Excluded draft: https://moc.gov.vn/Images/editor/files/Duthao/2025/DT%20TT%20Qd%20co%20che%2C%20cs%20quan%20ly%20gia%20dv%20kiem%20dinh%2C%20mien%20kiem%20dinh%20lan%20dau%20cho%20xe%20co%20gioi%2C%20xe%20may%20chuyen%20dung.pdf . Draft says VAT10% included, while enacted TT40 index says VAT excluded; **do not reuse draft pricing terms**.
- Excluded related but different instruments: TT36/2025 equipment inspection, ship/industrial inspection drafts; their price schedules cannot substitute for road vehicle inspection.
- Secondary media about January2026 uncertainty was found but is not admitted as operative evidence, nor extrapolated to cutoffOctober2026.

## Precise remaining blocker / locked action

Missing evidence is an **identified enacted Minister of Construction decision setting maximum prices for road-vehicle inspection/first-inspection exemption**, with exact symbol, issue/effective date, signed bytes/hash, scope and price schedule. No such document identified here. Therefore no numeric current fee schedule may be admitted based solely on TT40's framework, draft tables, or search silence.

Next safe action: inspect the Ministry/Cục Đăng kiểm official document catalogue or direct issuer publication of that decision, fetch a signed copy, verify identity/operative date and fee table, and independently review. Retain partial/no-numeric-answer gate for this fee dependency until then; no graph or corpus change made by this discovery track.

## Direct public catalogue follow-up (not search-index only)

- Native PowerShell `Invoke-WebRequest -UseBasicParsing` using OS certificate trust reached issuer homes HTTP200: https://www.moc.gov.vn/ and https://www.vr.org.vn/ . Python requests failed certificate-chain verification; TLS verification was not disabled. Ministry home links identify `TypeVB=1` as **Văn bản điều hành**, and `TypeVB=2` as **Văn bản hợp nhất**.
- Actual navigated Ministry catalogue https://moc.gov.vn/vn/Pages/Vanbanphapluat.aspx?TypeVB=1 returned HTTP200. Public ASP.NET search form was submitted using its existing hidden fields and `lkSearchCoBan` event (ordinary search, no bypass). Keyword `giá tối đa` returned one result / one page: **814/QĐ-BGTVT**, not the target.
- Result detail https://www.moc.gov.vn/vn/Pages/ChiTietVanBan.aspx?vID=4500&TypeVB=1 returned HTTP200 on retry, title: maximum **maritime pilotage** prices at Vietnamese seaports, dated01/07/2024. Excluded wrong service. Attachment link exposed: https://www.moc.gov.vn/Images/FileVanBan/BGTVT_814-QD-BGTVT_01072024(1).pdf . No road-price inference.
- Same public Ministry search with `kiểm định` returned4 results /1 page, all unrelated:1171/QĐ-BXD (2026 internal administrative process),648/QĐ-BXD (2026 construction/labour-safety procedures),984/QĐ-BXD (2024 labour-safety procedures),1257/QĐ-BGTVT (2024 draft equipment-inspection appraisal council). Not an enacted road-inspection fee schedule.
- Public Ministry search with `miễn kiểm định` produced no matching detail rows while hidden counters remained579/29 (apparently stale/default counters): treat as **ambiguous empty search**, not579 reviewed records.
- Public Ministry broad keyword `giá` returned206 results across11 pages; first page contains2026 administrative documents and unrelated aviation-service pricing1060/QĐ-BXD. **This11-page result has not been fully enumerated**; not an exhausted catalogue claim.
- Consolidated catalogue https://moc.gov.vn/vn/Pages/Vanbanphapluat.aspx?TypeVB=2 returned HTTP200 after a500 on www host; public search `kiểm định` returned4 consolidated construction/equipment instruments (66,62,61,60/2026/VBHN-BXD), not target decision.
- Actual Cục Đăng kiểm catalogue discovered from home navigation: https://www.vr.org.vn/van-ban/ HTTP200. Its exposed search JavaScript generates `?search=ad&SearchIn=2&Keyword=...` (2 = Trích yếu). https://www.vr.org.vn/van-ban/?search=ad&SearchIn=2&Keyword=gi%C3%A1%20t%E1%BB%91i%20%C4%91a returned HTTP200 and explicitly **Tìm thấy:0 văn bản**. Keyword `kiểm định` yielded8 visible older records including238/2016/TT-BTC; exact TT40 search by title returned no visible record. This catalogue demonstrably does not surface all known current instruments, so zero is not closure.
- Transient Ministry failures: HTTP500 SharePoint URL mapping error on www catalogue and HTTP500 SaveConflict while rendering the detail page's public visitor-counter footer; alternate official host / retry returned200. **No persistent source-access blockage established**.

Current honest status: target still unlocated, precise-phrase catalogue searches completed, broad206-result/11-page catalogue enumeration remains a safe outstanding action. It would be incorrect to report a true access blocker or complete source exhaustion at this point.

### Broad catalogue pagination completed

Continued the same public search session with its exposed `lkNext` pagination event. All **11 pages HTTP200**, row counts **20×10 +6 =206**; examined every returned title/link for road-inspection pricing, `kiểm định`, `đăng kiểm`, `tối đa`. This exhausts the206-result keyword-`giá` set, not all possible issuer publications.

Matches were unrelated procedure/registry instruments1171,744/QĐ-BXD and1504,1257,1117,233,194,162,77,62/QĐ-BGTVT; maritime pilotage814/QĐ-BGTVT; domestic aviation cap1723/QĐ-BGTVT; consolidated waterway staffing07/VBHN-BGTVT. No exact road-inspection maximum-price decision found among206 results. Latest matching record inspected was2026; no hidden assertion that records beyond the cutoff were admitted.

Outcome after pagination: **unlocated official dependency**, not persistent access failure. Source-access failures were recoverable, so they cannot justify stopping as an access blocker. No signed numbered decision can be admitted from this evidence. Further publisher confirmation or another public official catalogue remains necessary before numeric current fees; search/catalogue silence still cannot certify nonexistence or whole-domain closure.
