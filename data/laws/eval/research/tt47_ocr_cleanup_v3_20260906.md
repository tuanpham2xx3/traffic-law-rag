# TT-47 OCR cleanup v3

- Gemini targeted review: 10 trang, 9 hợp lệ, 1 bị validation gate chặn.
- Targeted usage: 95.278 input, 13.202 completion, 58.469 reasoning metadata.
- Guard apply: confidence từ 0,99; dựa trên ảnh trang; không đổi chuỗi số hay trường pháp lý được bảo vệ.
- QA cuối: 89/89 page marker; 35 Điều; 380/380 chunk có provenance; 0 Unicode control/private-use; 0 mẫu rác đã biết.
- 36 warning bảo thủ còn lại chủ yếu thuộc marker biểu mẫu/checkbox, không được auto-fix.
- Test: 45 passed.
- Promotion: hold cho tới khi gold retrieval/answer eval đạt.

Candidate: `data/laws/preprocessed/_runs/ocr_v2/tt47-token-eval-20260906/candidate_gemini_cleanup_v3/TT-47-2024-BGTVT/TT-47-2024-BGTVT.md`.
