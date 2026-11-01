# Nghiệm thu pilot 50 sau bổ sung negative gần chủ đề

Gate: `PASS_PILOT50_REVIEWED_NEAR_TOPIC_NEGATIVES`. Đây là bản pilot đã duyệt để phục vụ bước admission dataset; chưa tự nhận vào TRAIN tổng và chưa chạy train model.

| Chỉ tiêu | Pilot gốc | Bản nâng cấp v3 |
|---|---:|---:|
| Câu hỏi | 50 | 50 |
| Positive | 50 | 50 |
| Negative | 100 | 200 |
| Negative/câu | 2 | 4 |
| Negative gần chủ đề qua hai reviewer/câu | Chưa có gate này | 2 |
| Tổng cặp | 150 | 250 |
| Nội dung negative khác nhau toàn bộ | 8 | 81 |
| Pair dài nhất | 252/384 | 351/384 |
| Provider calls mới | 0 | 0 |

Các câu hỏi, required facts và positive không đổi. Độ khó đến từ phân biệt chủ thể, phương tiện, loại giấy phép, thủ tục, thời hạn hoặc loại khoản tiền. TF-IDF chỉ tìm ứng viên, không quyết định nhãn và không được gọi là production retrieval.

Lượt kiểm chéo đầu phát hiện 11 lựa chọn cần sửa (2 partial và 9 đoạn quá rộng). Giữ edition v1/v2 cùng các verdict fail. Edition v3 đã thay toàn bộ các đoạn đó và kiểm chứng đủ 100 negative mới bằng hai reviewer Codex khác nhau. Review của cặp không đổi được dùng lại qua bằng chứng query/facts/passage/hash chính xác; không ghi thành lượt provider mới.

Trường hợp cuối TT12 Điều 21: đoạn về đổi GPLX bị hỏng bị bỏ khỏi pool ban đầu vì parser ghép phần mở đầu khoản với điểm b không liền nhau trong raw text. Revision mới xác minh riêng phần mở đầu và body trong cùng Điều/khoản, đúng trang PDF 15, giữ nguyên nguồn và witness split. Đây là sửa binding runtime, không phải sửa luật hay OCR.

Ledger giữ riêng 3 positive bổ sung, 11 partial và 24 unlabeled. Chỉ 100 negative mới đã qua kiểm chéo được thêm vào bản câu hỏi; không coi các ứng viên chưa đủ context là negative. Các nhãn còn là kết quả review Codex theo nguồn, không phải chứng nhận đúng tuyệt đối hoặc hiệu lực pháp luật hiện hành.

Kiểm thử tập trung: **53 passed**, gồm chặn fact revision cũ, passage/hash sai, partial bị chọn negative, boolean sai kiểu, context khác Điều/trang và witness offset sai. Source/split/protected/token gates đều qua; nội dung Gold/test không mở.

Artifact hiện hành:

- `questions.jsonl`: 50 câu và nhãn hiện hành.
- `draft-pairs.jsonl`: 250 cặp, vẫn có `train_admitted=false`.
- `candidate-review-ledger.jsonl`: các verdict và disposition, bao gồm partial/unlabeled.
- `verification.json`: số đo và kết quả gate.
- `source-overlays.json`: binding nguồn cho context TT12.
- `manifest.json`: hash artifact khi finalize.
- `review.html`: xem câu, facts, positive và 4 negative.

Tiếp theo khi gộp dataset: global admission, độ đầy đủ nhãn trong candidate pool và validation/test độc lập. Chưa có phép đo chứng minh bản nâng cấp làm tăng MRR hoặc chất lượng production.
