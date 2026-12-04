# Sửa guard theo vai trò: kết quả thử nghiệm local

## Thay đổi đã triển khai

Năm trong tên đầy đủ của luật được phân loại là tham chiếu, không phải mức phạt.
Chỉ áp dụng khi citation thuộc admission, doc_id là LAW, năm doc_id khớp năm
official_symbol và tên đầy đủ khớp title corpus. Chỉ loại đúng span năm trong
tham chiếu; cùng số đó dùng làm mức phạt hoặc ngày hiệu lực ở chỗ khác vẫn bị
kiểm tra. Không lấy ngày user hỏi làm chứng cứ luật, không dùng vote Gemini
để vượt guard, không gỡ lỗi claim/citation/polarity khác.

Đã nối vào ProductionRuntime local qua
TRAFFIC_RAG_ROLE_AWARE_NUMERIC_GUARD, mặc địnhfalse. Cache identity chứa phiên
bản guard khi bật; rollbackfalse không tái dùng cache tạo lúc bật. Bảnv2 làm
bộ đếm unsupported khớp với issue đã loại. Báo cáo/code thửv1 được giữ nguyên,
v2 ở replay90-v2; không ghi đè các báo cáo lịch sử.

## Replay nguyên90 câu

| Chỉ tiêu | Trước | Sau |
|---|---:|---:|
| Guard pass |64/90|69/90|
| Case có lỗi số |9|3|
| Case đang pass bị reject mới |—|0|

Sáu lỗi số được gỡ; năm câu hết lý do reject, một câu vẫn bị chặn vì thiếu
claim–citation. Không sửa câu hỏi, đáp án, citation, Gold hay corpus. Recompute
guard cũ khớp đúng90/90 báo cáo trước rồi mới áp dụng bản sửa.

Đây không phải69/90 đáp án pháp luật đúng. Chỉ đo quyết định guard trên các
đáp án đã có. Fact/citation metrics trước đó không đổi. Các nguồn/câu trả lời
vẫn cần audit nội dung, phạm vi và hiệu lực riêng.

Các case chuyển từreject sangpass:

- gqv2_rag_law_duongbo_road_components
- gqv2_val_tt79_old_registration_forms_until_2025
- gqv2_val_driver_license_expired_not_effective
- gqv2_new_dev_003_old_license_continues
- gqv2_val_034_old_b1_transition_exchange

gqv2_val_039_effective_dates_law_exception gỡ được lỗi số nhưng vẫn giữ lỗi
legal_candidate_claim_citation_missing, không tự chấp nhận.

## Kiểm thử / tài nguyên

Focused20 test pass: metadata/name/year mismatch, cùng năm bị dùng lại làm
mức phạt bịa, ngày hiệu lực bịa, citation trống, không bỏ lỗi polarity,
không sửa input gốc, giữ lỗi khi parity drift, đồng bộ counters,
runtime flag on/off và cache rollback. Đây là controls có chủ đích, không phải
bộ holdout đánh giá chất lượng tư vấn tổng quát.

Đo helperv1 local900 mẫu:P50 0.482ms,P95 1.626ms. Không phải độ trễ toàn chatbot
hay đo trên VPS. Không gọi provider trong lượt sửa này. Live health/ready200;
chưa deploy, không hạ cấp livev83 bằng code local.

Full-suite cuối và graph được ghi ở VALIDATION.md sau khi hoàn tất.

## Còn lại, không được gọi là đã fix all

Còn21 issue thiếu claim–citation,3 numeric,3 polarity,2 low-support và1
citation-missing, có chồng lấn. Ưu tiên tiếp: kiểm tra các điều kiện cần nhiều
khoản liên kết và tách câu thiếu nguồn khỏi kết luận pháp lý không có nguồn.

Trong các ví dụ đã đọc, selector dùng phrase/number của truy vấn để kiểm tra
từng chunk; quy tắc phục hồi và ngưỡng đạt nằm ở các khoản khác nhau. Đó là
giả thuyết nguyên nhân cho một phần lỗi, không kết luận cả21 lỗi giống nhau.
Không gỡ chung các lỗi này, không nới ngưỡng overlap để ép điểm, không huấn luyện
reranker thêm khi chưa chứng minh nó là nguyên nhân.

Trước khi bật live: port đúng patch vào releasev83, giữ phần unrelated,
canary với tập mới/context/security/PDF và kiểm tra tài nguyên. Các test trong
lượt này là local guard/runtime tests, không nghiệm thu full FE/BE live.
