# Kết quả đợt 500 câu Silver

**PASS thu thập/lọc 500 câu**. Chưa huấn luyện, chưa cấp trạng thái train-admitted, chưa phải Gold được chuyên gia xác nhận.

## Số liệu nghiệm thu

- 500 câu được nhận, 0 ô thiếu, 0 mẫu tự động đưa vào train.
- Vòng đầu: 469/500, **93,8% tỷ lệ nhận mẫu**. Bao gồm canary 50 câu đã sửa/rà trước khi mở full; không phải phép đo blind hoặc độ chính xác pháp lý.
- Sau 3 vòng cũ: 493/500. Mốc STOP giữ nguyên trong initial-stop-summary.json và initial-quarantine.json.
- Nhánh sửa nguyên nhân hoàn thành 7 ô còn lại, không đổi quota hay nới gate nội dung.
- **27/27 regression test PASS**, audit cuối PASS, không lỗi invariant.
- 276 chunk nguồn, 125 family điều luật, 119 nhóm nguồn đã dùng. Tối đa 3 câu/chunk, 8 câu/family. 500 câu không đồng nghĩa 500 nội dung pháp lý độc lập.
- Đối chiếu inventory 458 câu/70 file Gold: không trùng câu chuẩn hóa hoặc family trong inventory. Hàng xóm lexical được đưa cho judge kiểm ý định; chưa chứng minh độc lập ngữ nghĩa tuyệt đối hay đã quét mọi benchmark lịch sử.
- 500/500 link PDF ánh xạ từ audit cùng snapshot, có số trang. Chưa probe lại mạng ở chiến dịch này.

## Phân bổ thực tế

| Nghiệp vụ | Câu đạt |
|---|---:|
| Xử phạt | 77 |
| Đăng ký xe | 66 |
| Kiểm định | 80 |
| Quy tắc giao thông | 107 |
| Hạ tầng đường bộ | 112 |
| Phí | 32 |
| GPLX/phục hồi điểm | 26 |
| Tổng | 500 |

Kiểu hỏi: 250 tự nhiên, 150 trực tiếp, 50 lỗi chính tả/không dấu/viết tắt, 50 đa ý. Đa ý ở đợt này có 2+ facts trong cùng packet; không mặc nhiên là đa văn bản hoặc hội thoại nhiều lượt.

Quota dựa trên dung lượng nguồn mới tách Gold, không phải tần suất nhu cầu người dân. Không tuyên bố cân bằng tuyệt đối hay phủ mọi trường hợp. Validation/test mới dành nhóm nguồn, chưa có đủ câu đánh giá mới và cần rà phạm vi đường bộ trước khi sinh.

## Các lỗi đã sửa

1. Sai vai trò xe cứu hộ/xe được cứu hộ: thêm regression có xuống dòng PDF và thay mẫu lỗi.
2. Parser gắn đoạn văn vào heading: chỉ dùng heading hợp lệ; quote quy tắc phải nằm trong body chunk.
3. TT13 đa lĩnh vực: phân theo root điều thật, loại đường thủy/đường sắt/phạm vi hỗn hợp. Không tin chunk ID giả từ tham chiếu giữa câu.
4. Bộ chọn cứ chọn lại cùng đoạn bị cắt dở: sửa nhánh đổi nguồn; cấm nguồn đã xác minh thiếu mệnh đề hoặc chỉ lặp đúng ý Gold.
5. Số thứ tự danh sách `1., 2.` bị nhầm là số pháp lý mới: sửa validator, vẫn kiểm các số tiền/điều khoản thực sự.
6. Bổ sung 3 đoạn ngắn 180–349 ký tự, đầy đủ quy tắc, trong family/group train đã khóa. Hash body, cap tái sử dụng, quota và judge vẫn giữ nguyên; xem repair-manifest.json.

Mẫu chỉ lỗi định dạng được chấm lại; mẫu thiếu nguồn hoặc lặp Gold không được đưa vào để lấy đủ số. Chi tiết canary và đối chiếu nguồn chính thức ở CANARY_NOTES.md.

## Lệnh và artifact

| Checkpoint | Lệnh / artifact | Gate |
|---|---|---|
| Khóa nguồn/split/quota | split-manifest.json, có bản trước sửa domain | PASS |
| Canary + điều phối rà | `py -m tools.data.synthetic_500 --stage canary`; canary-audit.json | PASS |
| Full và vòng bù cũ | `py -m tools.data.synthetic_500 --stage full` | 493/500, STOP được giữ |
| Sửa nguyên nhân và bù | `py -m tools.data.repair_synthetic_500` | 500/500 PASS |
| Đối soát vòng đầu | `py -m tools.data.trace_synthetic_500_first_pass` | 57 batch khớp hash prompt; tái lập đúng 469 |
| Audit toàn tập | `py -m tools.data.audit_synthetic_500` | PASS |
| Regression | `py -m unittest tests.test_synthetic_pilot_validation tests.test_synthetic_pilot_v2 tests.test_synthetic_500` | 27 PASS |

File chính: accepted.jsonl, review.html, summary.json, integrity-audit.json, citation-links.json, first-pass-ledger.jsonl, first-pass-audit.json. Raw author/judge responses giữ để đối chiếu. Không sửa corpus, Gold, BE hoặc FE.

145 response thuộc luồng đang dùng, 3 lỗi provider được ghi nhận; không nhận mẫu thiếu judge. Có 146 response artifact do canary bị ngắt/sửa. Usage trên response lưu được: 1.878.488 prompt tokens, 220.210 completion tokens, 2.098.698 total tokens. Chưa gồm request bị hủy mà không lưu response; không quy đổi thành tiền hoặc phần trăm quota Antigravity.

## Việc tiếp theo trước khi train

1. Rà risk ngữ nghĩa, intent gần nhau và khác phiên bản; cùng nhóm nghĩa phải cùng split. Judge cùng model có tương quan lỗi; 500/500 sau lọc không phải độ chính xác 100%.
2. Tạo/khóa câu validation/test từ nguồn dành riêng với review riêng. Không dùng train để báo chỉ số tổng quát hóa.
3. Chuẩn bị positive/passage theo token budget reranker, giữ đủ điều kiện/evidence; kiểm retrieval production.
4. Mine, xác minh hard negatives để tránh false-negative và trộn negative dễ. Sau đó mới tạo bundle Colab, đo learning curve 500 → 1.000 → 2.000 nếu có lợi trên validation.

Chỉ xác minh theo snapshot nguồn được cấp, không chứng nhận toàn bộ pháp luật hiện hành hoặc quan hệ hiệu lực của mọi văn bản.
