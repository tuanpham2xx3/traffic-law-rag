# Audit toàn bộ 498 câu — dừng trước sinh thêm

Ngày 2026-10-25; yêu cầu đã duyệt: rà toàn bộ bộ hiện có, tự xử lý lỗi, không sinh câu mới/validation/test, không train/deploy.

1. Khóa corrected-v1/draft.jsonl và negatives.jsonl bằng hash; kiểm integrity trước API.
2. Gemini qua 9router kiểm từng query, từng fact/quote và mọi negative đúng visible packet384. Phải có verdict duy nhất đủ schema cho từng input; thiếu/lỗi không được mặc định pass. Kiểm answerability, đủ ý, đúng chủ thể/điều kiện/ngoại lệ/số/phủ định, không cần nguồn ngoài. Nhãn negative none/partial/full/uncertain; chỉ none chắc chắn nhận negative.
3. So trùng nghĩa trong từng article family (bổ sung kiểm lexical toàn tập). Duplicate suggestions có lý do, giữ nguồn để đối soát; không nhận khác chunk ID là intent mới. Không tuyên bố phát hiện mọi trùng nghĩa toàn tập.
4. Đối soát ca bị cờ: sửa trực tiếp từ nguồn nếu chắc chắn và rejudge revision; nếu không đủ chắc thì quarantine, không ép pass để đủ số. Negative partial/full/uncertain loại khỏi label0; nếu dưới2 negative khác nội dung thì quarantine query. Không tự mine hay sinh bù trong nhánh này.
5. Xuất edition khóa, dispositions cho toàn498, HTML, counts/topic/source/negative/usage/failure/limitations và audit độc lập. Chạy test schema và integrity, review code, cập nhật checkpoint/bài học, commit.

Budget mới riêng nhánh này: tối đa160 API request,3 worker, batch6 query. Retry tối đa1 với request lỗi/schema thiếu, trong budget. 3 provider failures liên tiếp thì STOP_PROVIDER, ghi số còn thiếu và không gọi đó là hoàn thành. Cache/raw/prompt hashes lưu; không lấy secret vào báo cáo. Budget là chặn chi phí local, không thay quota tài khoản.

PASS_AUDIT_COMPLETE khi mọi498 query có disposition minh bạch và mọi cặp được giữ có verdict/hashes/token/split hợp lệ; query chưa đạt phải quarantine. Không đồng nghĩa498 pass hoặc train-ready. STOP_NOT_MET khi provider/budget chặn việc hoàn tất disposition. Điểm dừng theo người dùng: ngay trước sinh câu mới; validation/test/baseline/training không chạy.

## Checkpoint triển khai

- Pipeline fail-closed, cache/raw/packet hash, đối chiếu phiên bản nguồn và raw verdict; 45 validator tests PASS. Reviewer đã chỉ ra nguy cơ dùng stale facts sau repair và thiếu khóa input khi resume; đã sửa, final integrity sẽ kiểm lại artifact thực.
- Audit đang chạy, state tự ghi tại semantic-audit-v1/state.json; không lấy số đang chạy làm kết quả cuối. 348/498 đã có verdict tại checkpoint ghi chú này; timeout giữ thiếu để retry.
- Ruling: bổ sung 67 cross-family lexical neighbors (char TF-IDF >=0.50), duyệt trùng nghĩa qua model trong cùng budget160. Không coi lexical similarity là duplicate và không tuyên bố exhaustive global dedup.
- Ruling: fact unsupported nhưng nguồn được judge xác nhận không cần context ngoài có thể được bổ sung chính quote visible vào fact bằng rule cố định. Không sửa câu hỏi/nguồn, phải rejudge toàn query/negative trước khi giữ. Thiếu chủ thể, câu khuyết hoặc thiếu context: quarantine, không tự đoán.
- Recovery ruling: lượt dedup batch6 nhóm đã chạm 3 TimeoutError liên tiếp, mỗi request150s, sau khi đủ498 review. Giữ checkpoint98 nhóm, thu batch dedup xuống2 và tiếp tục trong tổng budget160. Đây là thử nghiệm giảm kích thước request, chưa khẳng định nguyên nhân provider; nếu vẫn thất bại theo điều kiện dừng thì ghi STOP, không bỏ qua nhóm thiếu.
- Recovery result: batch2 chỉ hoàn tất thêm2 nhóm rồi tiếp tục timeout. Log router có account429 và account khác vẫn trả kết quả, một upstream mất393s > client150s. Dừng lặp dedup API; Codex đọc22 nhóm/130 câu còn thiếu và67 cross-family neighbors, ghi manual provenance riêng (0 API request). Gemini rejudge19 fact với deadline600s,18 positive đạt,1 thiếu context giữ quarantine. Không đổi model/tài khoản, không giả raw Gemini. `stop.json` là checkpoint lịch sử của lỗi trước recovery, không phải kết luận cuối.
- Kết thúc: 498/498 review,122/122 nhóm có disposition; khóa378 Silver/1.098 negative, quarantine120 =106 duplicate-only +12 positive/context +2 insufficient negatives. Final integrity PASS0lỗi,46 validator tests PASS, HTML498cards. Điểm dừng đã tới: trước sinh thêm câu/validation/test. Chi tiết semantic-audit-v1/REPORT.md; số348/98 ở trên là checkpoint lịch sử.
