# Kết quả rà dẫn chứng theo từng đoạn — chưa triển khai live

## Đã làm

- Đóng băng16 đối chứng lấy từ thân nguồn TT65:5 câu được nguồn hỗ trợ,
  11 câu cố tình sai hạng, số, đơn vị, so sánh, ngoại lệ, phủ định, nguồn hoặc ngày.
  Nhãn chỉ chứng thực so với nguồn đã cung cấp, không xác nhận hiệu lực hiện hành.
- Lượt phân đoạn bằng AI:12/16 đánh giá hợp lệ,12 khớp nhãn;4 lỗi segment_fields
  do model trả null thay vì chuỗi. Không sửa kết quả hoặc tính4 lỗi là pass.
- Viết bộ tách ranh giới câu bằng code, giữ đúng toàn bộ ký tự/offset, không tự
  miễn kiểm tra disclaimer hay câu pháp lý. Số thập phân không bị cắt. Câu ghép
  vẫn có thể chứa nhiều mệnh đề: đây không phải parser atomic hoàn hảo.
- Canary mới dùng cùng16 đối chứng:16/16 hợp lệ,5 câu hỗ trợ nhận đúng và11 câu
  cố tình sai không được chấp nhận. Không phải100% độ chính xác pháp luật.
- Rà nguyên90 đáp án/citation cũ, không sinh lại hoặc chỉnh Gold/corpus/guard.

## Rà90 câu

| Chỉ tiêu | Kết quả |
|---|---:|
| Lượt API hoàn tất |90/90|
| Hợp đồng đánh giá hợp lệ |87/90|
| Đáp án có vote supported_advisory |86/90|
| Đoạn có vote supported |240|
| Đoạn nonlegal |7|
| Đoạn unmapped |1|
| Guard từ chối nhưng vote hỗ trợ dương |23 câu|
| Guard pass nhưng vote hợp lệ không dương |0 câu|

23 bất đồng KHÔNG đồng nghĩa23 false-refusal đã được chứng minh. Reviewer cùng
provider, tập đối chứng nhỏ và không xác nhận necessity/hiệu lực. Giữ guard cũ.

Ba lỗi hợp đồng:

- gqv2_ret_tt79_online_new_vehicle_registration:review_schema.
- gqv2_ret_tt65_car_restore_points:review_schema.
- gqv2_new_dev_003_old_license_continues:uncited_or_inexact_binding.

Câu phí2026 là unmapped vì nguồn không chứa mức phí đó. Đáp án chỉ nêu thiếu
dữ liệu, không bịa mức phí. Không được coi thiếu chứng cứ cho một câu limitation
là bằng chứng câu trả lời sai. Cần contract riêng phân biệt limitation đúng với
assertion pháp lý không có nguồn trước khi thay đổi quyết định của guard.

## Lỗi guard cần rà theo vai trò

36 issue occurrences trên26 câu:21 thiếu citation cho claim truy vấn,9 số,
3 polarity,2 overlap thấp và1 không citation. Các nhóm có chồng lấn.
guard-audit.json giữ câu hỏi/đáp án/thân nguồn/hash/claim tương ứng, tất cả diagnosis
vẫn unresolved. NUMERIC_TRIAGE.md ghi cụ thể9 trường hợp số và giới hạn suy luận.
Năm trong tên luật, locator điều và ngày tham chiếu không nên bị trộn với mức phạt;
nhưng không được whitelist chung các số đó, hoặc lấy ngày user làm chứng cứ hiệu lực.

## Kiểm thử và chi phí quan sát

- Full local suite sau các code cuối:3437 passed,259.94s.
- Focused suite122 passed; nằm trong full suite, không cộng hai số.
- Graph cập nhật AST:16262 nodes,52155 edges,518 communities.9 SQL không được
  parse vì thiếu tree_sitter_sql; không phải lỗi mới của serving runtime.
-134 lần gọi Antigravity:16 extraction +12 review +16 canary +90 audit,
  zero retry/repair. Không dùng AIStudio. Tổng token provider báo654908;
  không quy đổi thành tiền hoặc phần trăm quota và không bù phần usage thiếu.
- Live health/live và health/ready200 sau khi chạy. Không đổi BE live v83,
  không đổi process phục vụ, không deploy FE/BE trong lượt này.

Fact91.1877%,citation recall96.5517%,precision84.2036% của thử nghiệm recovered
trước đó vẫn giữ nguyên vì đáp án/citation không đổi. Không báo chúng là chỉ số live.

## Việc còn lại trước promotion

1. Calibration mở rộng actor/vehicle, điều kiện đồng thời, limitation và citation
   necessity; set mới giữ nhãn nguồn độc lập, không auto-approve theo Gemini.
2. Sửa lỗi cơ học bằng span/role metadata được pin, kèm negative controls nơi cùng
   năm/số bị dùng lại thành mức phạt bịa. Các lỗi schema/provenance vẫn unknown.
3. Audit necessity/đủ ngoại lệ và23 bất đồng ở exact spans, không cho model bypass.
4. Giữ nguyên90 làm regression, thêm holdout thực sự mới đã review; sau đó test
   full FE/BE/context/security/PDF và1/5/10 user, encoding tài nguyên, rollback.

Lượt triển khai/calibration/audit này đã hoàn tất. Plan tổng và promotion chưa xong.
