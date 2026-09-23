# Báo cáo xử lý 6 PDF phí/đăng kiểm theo flow corpus v2

Ngày chạy: 2026-09-23
Trạng thái: candidate cô lập đã qua gate; chưa ghi đè corpus production.

## Phạm vi

- `08-VBHN-BTC-2023`
- `ND-166-2024`
- `TT-11-2024-BGTVT`
- `TT-238-2016-TT-BTC`
- `TT-40-2025-BXD`
- `TT-55-2022-TT-BTC`

## Luồng đã áp dụng

1. Dùng OCR theo đúng trang PDF, bảo toàn `tc_page` và nguồn PDF.
2. Rà toàn trang bằng Gemini qua 9Router nhưng không cho model tự promotion.
3. Quét phụ lục bằng detector xác định ranh giới; sửa detector để nhận tiêu đề Markdown như `**Phụ lục II**`.
4. Tách nội dung quy phạm và phụ lục/biểu mẫu vào `documents/normative` và `documents/forms_raw`.
5. Đọc riêng các bảng giá từ ảnh PDF, không dùng bảng Markdown OCR bị vỡ cột.
6. Chuyển từng hàng thành semantic fact có trang, cột, chủ thể, giá, đơn vị và evidence.
7. Nghiệm thu chéo bằng văn bản hợp nhất/văn bản sửa đổi và bằng lượt đọc ảnh thứ hai với model khác.
8. Loại bảng Markdown thô khỏi nguồn chunk luật, thay bằng tham chiếu sang semantic facts.
9. Build candidate cô lập; không sửa `data/laws/chunks` production.

## Kết quả

- 6/6 PDF đủ số trang: tổng **71 trang**.
- Nội dung quy phạm: **51 trang**.
- Phụ lục/biểu mẫu ND-166: **20 trang**, **12 candidate** (Phụ lục I-XII), không được embedding như điều luật.
- Sửa đối chiếu ảnh: trang 40 ND-166 là **Phụ lục XII**, không phải XI.
- Bảng giá đọc từ ảnh: **16 vùng bảng/trang**, tạo **187 semantic row facts**.
- Cảnh báo semantic còn lại: **0**.
- Nghiệm thu bảng:
  - VBHN 08 so với TT-55: **59/59 dòng chung khớp tuyệt đối**.
  - TT-238 pass Gemini 3.1 Pro so với pass Gemini 3.8 Flash: **64/64 dòng khớp tuyệt đối**.
  - 5 dòng Biểu 3a/3b/4 của VBHN 08 khớp văn bản gốc TT-238.
  - Promotion: **187/187 approved**, **0 pending**.
- Bảng Markdown OCR thô bị loại khỏi normative embedding: **16 block / 210 dòng**.
- Candidate cuối: **341 chunk luật + 187 chunk bảng = 528 chunk**.
- Forms bị loại: **1 file ND-166 forms_raw**; production data modified: **false**.

## Gate và lưu ý

- Kiểm tra ký tự rác/control/mojibake: không còn hit xác định trong 6 bản normative và form raw.
- Hai warning `I. Mức` ở TT-238/TT-55 là tiêu đề số La Mã hợp lệ, không phải lỗi OCR.
- Bảng chữ ký/nơi nhận của TT-11 là layout, không được xem là dữ kiện bảng.
- `forms_raw` chỉ dùng audit/đối chiếu. Nếu sau này muốn trả lời câu hỏi về cách điền mẫu, phải tạo form schema riêng; không đưa ô trống hay ví dụ vào legal facts.
- Candidate này chưa merge vào corpus chính. Chỉ promotion khi đánh giá retrieval/gold xác nhận không làm giảm chất lượng.

## Lượt Gemini hậu kiểm cuối

- Rà lại đủ **71/71 trang**, 0 lỗi API, bằng `ag/gemini-3.1-pro-low` qua 9Router.
- 60 trang được Gemini đánh dấu clean; 11 trang sinh 19 đề xuất cần phân xử.
- Mọi đề xuất đã được đối chiếu ảnh PDF. Chỉ áp dụng các sửa đổi có bằng chứng trực tiếp: đơn vị `m²`, khối chức danh ND-166, mã lưu `40b`, chú thích số 5, bảng loại phôi trang 32 và viết hoa `Giấy chứng nhận` của TT-11.
- Bác các đề xuất hallucination hoặc phá cấu trúc: tự thêm `nhiệm vụ`, đổi tên Điều 3, xóa Markdown heading, xóa nội dung bảng và xóa placeholder biểu mẫu.
- Ledger phân xử: `data/laws/workspace_v2/review/fee_six_pipeline/final_gemini_recheck_after_fix/adjudication.md`.

## Artifact chính

- Workspace: `data/laws/workspace_v2/review/fee_six_pipeline/`
- Appendix inventory: `appendix_scan/appendix_candidate_inventory.jsonl`
- Form manifest: `documents/forms_raw/form_manifest.jsonl`
- Table review bundle: `tables/semantic/table_review_bundle.md`
- Approved table facts: `documents/tables_semantic/approved_table_facts.jsonl`
- Promotion ledger: `documents/tables_semantic/promotion_ledger.jsonl`
- Candidate manifest: `build/candidate_manifest.json`
- Candidate chunks: `build/candidate/corpus_v1_chunks.jsonl`

## Lệnh tái lập chính

```powershell
py -3 scripts/scan_pdf_appendices.py --raw-root data/laws/raw --manifest data/laws/workspace_v2/review/fee_six_manifest.yaml --ocr-candidate-index data/laws/workspace_v2/review/fee_six_candidate_index.json --output-root data/laws/workspace_v2/review/fee_six_pipeline/appendix_scan
py -3 scripts/materialize_appendix_split.py --index data/laws/workspace_v2/review/fee_six_candidate_index.json --inventory data/laws/workspace_v2/review/fee_six_pipeline/appendix_scan/appendix_candidate_inventory.jsonl --out data/laws/workspace_v2/review/fee_six_pipeline --approve-normative
py -3 scripts/build_vision_table_semantics.py --input-root data/laws/workspace_v2/review/fee_six_pipeline/tables/vision --out data/laws/workspace_v2/review/fee_six_pipeline/tables/semantic
py -3 scripts/promote_fee_table_facts.py --primary data/laws/workspace_v2/review/fee_six_pipeline/tables/semantic/table_facts_pending.jsonl --tt238-second data/laws/workspace_v2/review/fee_six_pipeline/tables/semantic_second/table_facts_pending.jsonl --out data/laws/workspace_v2/review/fee_six_pipeline/documents/tables_semantic
py -3 scripts/replace_markdown_tables_with_semantic_refs.py --normative-root data/laws/workspace_v2/review/fee_six_pipeline/documents/normative --approved-facts data/laws/workspace_v2/review/fee_six_pipeline/documents/tables_semantic/approved_table_facts.jsonl --report data/laws/workspace_v2/review/fee_six_pipeline/tables/raw_table_replacement_report.json
py -3 -m scripts.build_corpus_v2_candidate --workspace data/laws/workspace_v2/review/fee_six_pipeline --documents-root data/laws/workspace_v2/review/fee_six_pipeline/documents --out-root data/laws/workspace_v2/review/fee_six_pipeline/build
```
