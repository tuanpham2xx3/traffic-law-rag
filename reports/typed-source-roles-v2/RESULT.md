# Typed source roles — 2026-10-05

## Kết quả thực tế

Đã triển khai hai thành phần **shadow-only**, chưa gắn vào BE live:

1. Ngày hiệu lực: tách ngày hiệu lực chung khỏi ngày của điều/khoản cụ thể.
   Điều 88 khoản 2 là nơi quy định; khoản 3 Điều 10 là đối tượng áp dụng ngày.
   Không lấy metadata ngày chung của chunk làm ngày riêng của điều khoản.
2. Bài thi lý thuyết: tách hạng GPLX, thời lượng, số câu, ngưỡng điểm,
   toán tử `>=` và ngoại lệ câu điểm liệt. Điểm giả định 22/25 không thay
   ngưỡng nguồn 21/25. Phép tính dưới giả định cho kết quả không đạt nếu sai
   câu điểm liệt; chưa tự xác nhận đây là dữ kiện của người dùng.

Chỉ nhận grammar nguồn rõ ràng; grammar khác là unknown, không suy đoán.
Mọi record pin toàn bộ nguồn; có giới hạn kích thước/độ sâu metadata.
Không chấp nhận số khoản trong body mâu thuẫn với vị trí khoản metadata.
Một target có nguồn mâu thuẫn thì không được coi là consistent.

## Nghiệm thu bước này

- 50 test mới pass: đảo ngày, sai target, sai văn bản, bỏ ngoại lệ,
  thay nguồn/heading/metadata, sai số khoản, metadata quá lớn/sâu,
  sai hạng GPLX/đơn vị/mẫu số/toán tử, sai câu điểm liệt.
- Có review độc lập; đã sửa lỗi liên kết số khoản nguồn và giới hạn envelope.
- Replay offline dùng đúng nguồn của 4 canary từng bị chặn:
  2 trường hợp ngày có trích đoạn nguồn hoàn chỉnh, 2 quy tắc bài thi đọc được.
  Hai đối chứng đảo ngày đều bị đánh dấu inconsistent theo role.
- Không gọi provider, không sửa câu hỏi/cached answer/citation, không deploy.

Đây là test lập trình và dữ liệu phát triển source-relative, **không phải**
độ chính xác pháp luật 100%, benchmark retrieval mới hay independent Gold.

## Chỉ số KHÔNG thay đổi

- Frozen 90: 69/90 qua hard gate như trước.
- Canary 12: 8 answered, 4 evidence_gap như trước.
- Không tính việc đọc được fact/trích đoạn là một câu trả lời hoàn chỉnh mới.
- Chưa mở rộng 48 câu còn lại vì chưa qua gate hoàn chỉnh.

Report: `report.json`; nguồn và code pin: `manifest.json`.
`reports/typed-source-roles-v1` là replay prototype trước review, giữ lịch sử;
không dùng manifest của nó để nghiệm thu code hiện tại. Bản nghiệm thu là v2.

## Phần cần làm tiếp

1. Ánh xạ từng proposition của **toàn bộ** câu trả lời vào typed facts hoặc
   trích dẫn nguyên văn; chưa được coi một record khớp là chứng minh cả prose.
2. Giữ phạm vi phục hồi điểm khác cấp GPLX mới, điều kiện heading và phiên bản
   văn bản. Hash nguồn chỉ pin dữ liệu, không diễn giải những hạn chế này.
3. Ràng buộc dữ kiện giả định với nguyên câu/context người dùng, kiểm tra
   phủ định và follow-up. Không lấy số có trong query làm số đúng của luật.
4. Render trích đoạn có nhãn khi thiếu proof; không đổi nó thành `answered`.
5. Qua đối chứng, canary và hồi quy rồi mới mở 48 câu; sau đó mới port hẹp
   vào live v83 cùng flags/cache/rollback. Không deploy local tree cũ.

Chưa xác minh hiệu lực pháp lý hiện tại, chưa làm kiểm thử hội thoại live,
load test hay nghiệm thu E2E trong bước này.
