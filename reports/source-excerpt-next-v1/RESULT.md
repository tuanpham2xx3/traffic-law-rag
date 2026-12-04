# Source excerpt fallback — 2026-10-05

## Đã triển khai

`source_excerpt_policy.py` là wrapper candidate quanh policy v2. Chưa tích hợp
vào BE/FE live. Nó giữ nguyên câu trả lời, citation, accepted units và gap units
của policy cũ; thêm riêng `display_answer`, `source_excerpts` và citation bổ trợ.

Unit bị chặn chỉ được đưa trích đoạn khi có quyết định server mới, binding hợp
lệ và nguồn thuộc grammar đã kiểm tra. Không tìm thêm citation tiện tay trong
admitted corpus, không hiển thị prose bị rejected, không bỏ ngoại lệ để vừa
budget. Thiếu quyết định, metadata/grammar không hợp lệ hoặc thiếu liên kết
ngoại lệ thì giữ gap.

Trích đoạn giữ toàn bộ body được nhận dạng và heading riêng với hash/offset.
Đây là **nguồn tham khảo**, không tự chứng nhận nguồn đó trả lời đúng câu hỏi,
đúng tình huống cá nhân hay còn hiệu lực hôm nay. Không thực hiện phép tính
dựa trên dữ kiện người dùng chưa được xác nhận.

## Kết quả offline, mẫu giữ nguyên

| Tập | Trước | Sau |
|---|---|---|
| 12 canary ngôn ngữ tự nhiên | 8 answered, 4 evidence_gap | 8 answered, 4 source_excerpt |
| 90 draft: policy theo unit | 61 answered, 17 partial, 12 evidence_gap | 61 answered, 16 partial, 1 partial_with_source_excerpt, 11 evidence_gap, 1 source_excerpt |
| 90 draft: whole-answer hard guard | 69/90 pass | 69/90 pass, không thay đổi |
| 11 đối chứng sai | Không accepted | Không accepted |

- 90/90 có parity nguyên trạng cho answer/citations/accepted/gap/end_session.
- Không phát hiện prose bị chặn được đưa lại ngoài trích nguồn nguyên văn.
- 3/5 đối chứng đúng vẫn chưa được accepted bởi legacy gate.
- **0 legal unit được hard-approve mới**. Trích nguồn không tính thành pass.
- 99 test liên quan pass, gồm 24 test wrapper mới.
- Full suite trên code cuối: **3.582 test pass / 318,20 giây**.
- Có review độc lập, chưa phát hiện must-fix còn lại trong wrapper.
- 0 provider calls; không sinh lại câu hỏi/draft, không sửa Gold hay corpus.

Hai mẫu số 69/90 và 61/90 không cùng metric: một bên là guard toàn answer theo
query, một bên là policy ghép các unit theo obligation. Không được so trực tiếp.
Canary là synthetic development với oracle sources, không phải independent
Gold, live retrieval benchmark hoặc độ chính xác pháp luật của sản phẩm.

## Giới hạn / chưa hoàn thành

- Đây mới là cách đưa nguồn hữu ích khi proof chưa đủ, không khắc phục toàn bộ
  false refusal bằng kết luận tự động.
- `complete_proposition_coverage_verified=false`: legacy approved prose chưa
  có proof độc lập cho mọi mệnh đề phụ.
- `end_session=false` chỉ là chính sách; chưa chứng minh memory/session qua E2E.
- Page metadata được giữ, nhưng `pdf_resolution_verified=false`; chưa nghiệm
  thu PDF đúng trang và link live trong lượt này.
- Không mở 48 câu còn lại bằng cách coi source_excerpt thành answered.
- Nguồn phải do server corpus adapter tin cậy cấp; hash không xác nhận cơ quan
  ban hành hay chống giả nguồn từ client.

## Tiếp theo

1. Hoàn thiện scope và render từ typed facts cho các kết luận có proof đầy đủ.
2. Bổ sung kiểm tra điều kiện phục hồi điểm/cấp mới, heading và phiên bản.
3. Liên kết dữ kiện follow-up bằng nguyên câu/context, không whitelist số query.
4. Định nghĩa nghiệm thu riêng cho fallback hữu ích; không tự đổi gate full-answer.
5. Khi đủ gate mới port hẹp vào live v83, thêm UI trạng thái trích nguồn, PDF,
   memory/context/reconnect và rollback. Không deploy local tree cũ.

Report: `report.json`; 15 input/code pins: `manifest.json`.
