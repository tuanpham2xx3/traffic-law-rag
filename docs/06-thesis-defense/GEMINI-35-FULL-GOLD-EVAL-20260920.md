# Gemini 3.5 Flash Lite full gold evaluation — 2026-09-20

## Phạm vi và cấu hình

- 137 câu answerable đủ điều kiện và 12 câu thiếu dữ kiện (tổng 149 case thực chạy; một case trong tập 138 không đủ điều kiện retrieval).
- Model: `gemini-3.5-flash-lite` qua Google AI Studio trực tiếp.
- Retrieval cố định: `B_parser_only_router_guard`.
- Prompt: `gemini_answer_fact_slot_planner_v4`.
- Context: tối đa 18 chunk, 1.200 ký tự/chunk.
- Gold và context được sửa mojibake bằng `ftfy` ở biên benchmark trước khi dựng prompt và chấm.

## Kết quả answerable cuối

| Chỉ số | Kết quả |
| --- | ---: |
| Valid structured response | 100% |
| Citation faithfulness | 100% |
| Expected citation hit | 98,54% |
| Mean required-fact coverage | 97,29% |
| Strict pass | 124/137 = 90,51% |
| Refusal | 1/137 = 0,73% |
| Latency trung bình | 2,420 giây |
| P95 latency | 4,088 giây |
| Token | 711.771 |

Strict pass yêu cầu đồng thời: response hợp lệ, không từ chối, citation nằm trong context, trúng citation kỳ vọng và bao phủ 100% required facts.

13 case chưa strict-pass tập trung ở: exhaustive list (6), vehicle-specific penalty (3), direct (2), amendment/effective-date (1), cross-reference (1). Đây chủ yếu là thiếu sibling/nhánh điều khoản hoặc thiếu fact; retry mù không sửa được.

## Kết quả thiếu dữ kiện

- 12/12 câu nói rõ chưa đủ dữ kiện và chỉ ra yếu tố còn thiếu.
- Citation faithfulness: 12/12.
- Expected citation hit: 11/12; case còn lại đã có retrieval miss từ đầu.
- Mean required-fact coverage: 95,83%.
- Latency trung bình: 2,102 giây; P95: 2,596 giây.

Với câu thiếu dữ kiện, prompt bắt buộc mở đầu bằng thông báo thiếu dữ kiện, nêu chính xác yếu tố thiếu, sau đó mới trình bày các nhánh có căn cứ. Đây là conditional guidance, không phải từ chối trống.

## Độ ổn định và kết luận retry

Hai full run trước khi sửa Unicode đạt strict pass 124/137 và 123/137. Toàn bộ 13 lỗi của lượt đầu vẫn lỗi ở lượt hai; retry mù không phục hồi case nào và còn sinh thêm một lỗi. Vì vậy:

- chỉ retry/rotate key khi 429, quota, timeout hoặc provider/5xx;
- tối đa một attempt/key và ba key/request;
- lỗi thiếu fact, sai citation, thiếu evidence hoặc malformed output không retry mù;
- sửa retrieval/prompt/parser/corpus rồi chạy targeted regression.

## Production smoke

- `https://apipl.tuanpq.com/health/ready`: ready và warmed.
- Luồng session → ask → poll hoàn tất, có câu trả lời và một citation.
- VPS dùng `gemini-3.5-flash-lite`; ba key được xoay và ghi usage riêng.

## Artifact

- Answerable: `data/laws/workspace_v2/eval/gemini35_flash_lite_full_unicodefix_20260920/`
- Insufficient-context: `data/laws/workspace_v2/eval/gemini35_flash_lite_abstention_12_unicodefix_20260920/`
