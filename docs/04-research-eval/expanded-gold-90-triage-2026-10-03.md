# Phân tích Gold mở rộng 90 câu

Ngày phân tích: 2026-10-03  
Lần chạy gốc: `20261003-v65-expanded`

## Kết luận quan trọng

Hai loại lỗi đã bị trộn với nhau:

1. Citation recall `0,1724` phần lớn bị thấp giả tạo vì scorer cũ so sánh exact
   chunk ID. Suffix số thứ tự chunk thay đổi sau mỗi lần build corpus dù vị trí
   pháp lý không đổi.
2. Fact recall `0,6025` chủ yếu là lỗi chất lượng thật: false-refusal, trả lời
   thiếu ý, sai route hoặc lấy nhầm văn bản.

Sau khi chấm citation theo legal-unit ổn định
`doc_id/điều/khoản/điểm`, cùng output v65 đạt:

- citation recall: `0,6207`;
- citation precision: `0,5814`;
- 58/87 câu answerable có ít nhất một legal-unit mong đợi;
- 14/87 câu answerable bị từ chối oan;
- success answer/refusal: `0,8444`.

Artifact chấm lại:
`data/laws/eval/live_playwright_gold/20261003-v65-expanded-rescored-stable/`.

## Phân loại citation miss

Trong 29 câu có citation recall bằng 0:

- 14 false-refusal;
- 8 retrieval miss rồi trả/cite sai nguồn;
- 3 citation sai nhưng thiếu telemetry retrieval;
- 3 completed nhưng không có citation;
- 1 evidence đã chứa legal-unit đúng nhưng composer chọn citation khác.

## Fact scoring

Có ít nhất 5 câu trả lời đúng về nghĩa nhưng trượt ngưỡng lexical `0,8`. Nếu chỉ
sửa riêng các false-negative rõ ràng này, fact recall ước tính tăng lên khoảng
`0,66`; vì vậy phần thiếu còn lại vẫn là lỗi hệ thống thật, không thể giải thích
chỉ bằng scorer.

## Thứ tự khắc phục

1. Chạy lại 90 câu trên v67 để loại bỏ lỗi đã được sửa sau v65.
2. Sửa false-refusal ở nhóm hiệu lực, thay thế, bãi bỏ và chuyển tiếp.
3. Sửa route nhầm TT47 kiểm định khí thải sang TT79 đăng ký xe.
4. Sửa các câu TT79 lấy sai Điều 6/Điều 8 thay vì Điều 17/Điều 3.
5. Bổ sung đủ ngưỡng điểm, cơ quan giải quyết và điều kiện chuyển tiếp còn thiếu.
6. Cho citation composer ưu tiên legal-unit đúng đã có trong evidence.
7. Báo cáo song song lexical fact score và semantic/entailment review; không tự
   nâng điểm bằng paraphrase nếu nội dung vẫn thiếu.

## Thay đổi harness

- `score_live_playwright_gold.py --all-approved` chấm toàn bộ 90 câu bằng nguồn
  evaluator canonical `evals/gold/dev.yaml` và `validation.yaml`.
- Playwright nhận `PENTEST_GOLD_FIXTURE`, nên có thể chạy bộ 90 mà không ghi đè
  fixture pinned 15 câu.

