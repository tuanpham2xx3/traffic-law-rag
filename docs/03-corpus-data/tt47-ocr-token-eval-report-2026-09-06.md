# Báo cáo thử OCR và tiêu thụ token TT-47-2024-BGTVT

## Phạm vi

Chạy toàn bộ pipeline OCR v2 trên file kế tiếp trong manifest là TT-47-2024-BGTVT, đo thời gian và token thực từ response Gemini qua 9Router. Output nằm trong run cô lập, không thay corpus production.

## Kết quả chạy

- PDF có 89 trang: 62 trang `native_good`, 24 trang `complex_layout`, 3 trang `native_broken`.
- Phương thức cuối: 62 trang pdfplumber, 27 trang Tesseract.
- Lần đầu mất 1.142,27 giây và đạt 88/89 trang. Trang 44 bị từ chối vì Gemini trả `original` không tồn tại nguyên văn trong OCR.
- Resume mất 227,17 giây, dùng cache cho 88 trang và hoàn tất 89/89.
- Review phát hiện 622 vấn đề: auto-accept 295, review queue 183, invariant chặn 144.

## Token và giá quy đổi

- Input: 791.673.
- Completion: 80.852.
- Reasoning được metadata ghi nhận: 430.992.
- Tổng provider báo: 872.525, trung bình 9.803,7 token/trang.
- Quy đổi theo pricing local của 9Router: khoảng 10,3114 USD cho usage thành công đã lưu.
- Route Antigravity không thu tiền API trực tiếp trong lần chạy này, nhưng tiêu quota.
- Response lỗi trang 44 không lưu usage nên tổng thực tế cao hơn nhẹ con số báo cáo.

## QA và đánh giá

- Đủ 89 marker đúng thứ tự; 35 tiêu đề Điều liên tục.
- 379/379 chunk giữ provenance trang 1–89.
- Còn 26 lỗi deterministic, 75 ký tự private-use/control và 23 mẫu rác đã biết.
- Lỗi tập trung ở phụ lục, biểu mẫu và bảng. Đây là dạng nội dung mà OCR text tuyến tính cộng Gemini review hiện tại chưa xử lý đủ tốt.

## Quyết định

- Không promote và chưa embedding candidate này.
- Cần bổ sung bước làm sạch phụ lục/bảng, sau đó chạy lại QA.
- Có thể giảm chi phí/thời gian ở các file sau bằng cách dùng model rẻ hơn cho trang `native_good`, chỉ đưa `complex_layout` và trang fail gate sang Gemini Pro.

## Cập nhật cleanup Gemini

- Rà targeted 10 trang nhiều rác: 9 review hợp lệ, 1 review bị validation gate chặn.
- Usage targeted đã lưu: 95.278 input, 13.202 completion, 58.469 reasoning metadata; 108.480 provider-reported token.
- Policy apply: confidence `>= 0.99`, `source_support=page_image`, giữ nguyên chuỗi số và trường pháp lý được bảo vệ. Residual layout chỉ sửa exact theo trang.
- Candidate cuối `candidate_gemini_cleanup_v3`: đủ 89 trang, 35 Điều, 380/380 chunk có provenance, 0 Unicode control/private-use, 0 hit rác đã biết.
- 36 warning deterministic còn lại phần lớn là cảnh báo bảo thủ trên marker La Mã/A-B-C và checkbox; không auto-fix.
- 45 test OCR liên quan đã pass.

Candidate v3 đủ điều kiện để test RAG, nhưng vẫn `hold` promotion cho tới khi qua gold retrieval/answer eval.

## Artifact

- Run: `data/laws/preprocessed/_runs/ocr_v2/tt47-token-eval-20260906/`.
- Token analysis: `data/laws/preprocessed/_runs/ocr_v2/tt47-token-eval-20260906/token_cost_analysis.json`.
- QA: `data/laws/preprocessed/_runs/ocr_v2/tt47-token-eval-20260906/candidate_qa.json`.
- Research report: `data/laws/eval/research/tt47_ocr_token_eval_20260906.json` và `.md`.

## Kiểm thử

Pipeline coverage gate đã hoạt động đúng: lần đầu không cho hoàn tất ở mức 88/89, lần resume mới ghi trạng thái `complete` khi đạt 89/89. Candidate vẫn fail quality gate nên không cần chạy embedding/gold RAG ở vòng này.
