# TRAIN431 evaluation-v2 source expansion inventory

Date: 2026-11-05. Discovery only; this report does not approve source admission, create questions, change the context corpus, or freeze a split.

## Why this inventory was made

The current semantic source audit still lacks enough reviewed, component-disjoint evidence for registration/plates, sanctions, licensing-points, and amendment/validity. The raw source tree contains additional traffic-law PDFs that are not in `data/laws/unified37/v1/sources.jsonl`. File presence is not proof that a PDF is promulgated, current, cleanly extracted, or safe to use for evaluation.

## Priority candidates

| Source | Topic use | Local raw PDF | Primary-source check | Current status for this project |
|---|---|---|---|---|
| TT-34-2024-BGTVT | Toll-station operation; fee/infrastructure diagnostics | `data/laws/raw/LAW-DUONGBO-2024_bundle/TT-34-2024-BGTVT.pdf` | Official Government Gazette PDF identifies instrument 34/2024/TT-BGTVT and its toll-station scope | Candidate only; current status and local PDF hash still need a dedicated admission receipt |
| TT-38-2024-BGTVT | Speed and safe-distance rules | `data/laws/raw/LAW-TTATGTDB-2024_bundle/TT-38-2024-BGTVT.pdf` | National legal database entry reports effective from 2025-01-01 and currently in force when checked | Good source candidate; no local OCR/source-family review yet |
| TT-45-2024-BGTVT | Vehicle-inspector certificate process | `data/laws/raw/LAW-TTATGTDB-2024_bundle/TT-45-2024-BGTVT.pdf` | Government Gazette and Ministry of Construction entries identify the official instrument and 2025-01-01 effective date | Candidate only; amendment/current-status closure not assessed |
| TT-46-2024-BGTVT | Inspection-facility certificates and emissions-inspection facilities | `data/laws/raw/LAW-TTATGTDB-2024_bundle/TT-46-2024-BGTVT.pdf` | Government portal record and official PDF identify the instrument, signature, and 2025-01-01 effective date | Candidate only; amendment/current-status closure not assessed |
| TT-14-2025-BXD | Current successor source for driver training/licensing content | Current unified37 source is an unapproved overlay; retrieve/pin the official primary PDF | Official National Legal Database PDF states TT-14 takes effect 2025-09-01 and repeals TT-35/2024/TT-BGTVT | High-priority source-provenance repair before using any licensing candidate |
| TT-12-2025-BXD | Current successor source for weight/size/load rules | Current unified37 source is an unapproved overlay; retrieve/pin the official primary PDF | Official National Legal Database PDF states TT-12 takes effect 2025-07-01 and replaces TT-39/2024/TT-BGTVT | High-priority source-provenance repair before using any load/permit candidate |

Additional raw documents (TT-40, TT-51, TT-56, TT-58 and technical QCVN promulgation notices) may support infrastructure/signage/technical slices. Add them only after their exact source identity, effect status, and local PDF/page bindings are reviewed. Do not add unrelated Ministry of National Defence or administrative documents because their filenames share the source bundle.

## Official references checked

- TT-34/2024/TT-BGTVT official Gazette PDF: <https://congbao.chinhphu.vn/tai-ve-van-ban-so-34-2024-tt-bgtvt-43232-52836?format=pdf>
- TT-38/2024/TT-BGTVT legal-database record: <https://vbpl.vn/bonoivu/Pages/vbpq-vanbanlienquan.aspx?ItemID=173068&Keyword=>
- TT-45/2024/TT-BGTVT Gazette record: <https://congbao.chinhphu.vn/van-ban/thong-tu-so-45-2024-tt-bgtvt-43595.htm>
- TT-45/2024/TT-BGTVT Ministry record: <https://moc.gov.vn/pl/Pages/ChiTietVanBan.aspx?TypeVB=1&vID=325>
- TT-46/2024/TT-BGTVT Government record: <https://vanban.chinhphu.vn/?classid=1&docid=212072&pageid=27160&typegroupid=6>
- TT-46/2024/TT-BGTVT official PDF: <https://datafiles.chinhphu.vn/cpp/files/vbpq/2024/12/46-bgtvt.pdf>
- TT-14/2025/TT-BXD official PDF and repeal of TT-35: <https://vbpl.vn/FileData/TW/Lists/vbpq/Attachments/179201/VanBanGoc_Th%C3%B4ng%20t%C6%B0%2014.2025.TT-BXD.pdf>
- TT-12/2025/TT-BXD official PDF and replacement of TT-39: <https://vbpl.vn/FileData/TW/Lists/vbpq/Attachments/179198/VanBanGoc_Th%C3%B4ng%20t%C6%B0%2012.2025.TT-BXD.pdf>
- TT-39/2024/TT-BGTVT legal-database record showing it ended on 2025-07-01: <https://vbpl.vn/thanhhoa/Pages/ivbpq-toanvan.aspx?ItemID=173114&Keyword=>

## Admission procedure

1. Fetch the official primary PDF and pin URL, SHA-256, page count, official symbol, and signature metadata. Keep source files immutable.
2. Extract/OCR into a new source revision with physical PDF page markers. Verify each selected quote against the official PDF page; do not infer from a stale Markdown overlay.
3. Review exact topic, answerability, source-relative scope, amendment relations, and semantic overlap against safeTRAIN431 and prior evaluation families. Keep `HOLD` if source approval or page binding is missing.
4. Add accepted source chunks to a new target-blind context corpus version, preserve old versions, then run the component allocator and freeze an evaluation-v2 split before authoring.
5. Only after a frozen split author questions, review each question independently, build retrieval-produced pools of 50, review all pairs, and verify zero leakage. Never inspect the exposed original locked test again.

## Gate

**HOLD_SOURCE_EXPANSION_REQUIRED.** This inventory identifies plausible documents and official references; none is admitted by this report. The current all-topic evaluation remains incomplete. No provider calls, optimizer steps, corpus modifications, or question/pool changes were made while creating this inventory.
