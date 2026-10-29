# Nghiệm thu lượt rà soát sửa đổi và phụ lục — 29/10/2026

## Kết quả giao duyệt

Mở `final-acceptance-v6/review.html` qua server local cổng5508. Mặc định chỉ
hiện risk cao. Có51 mục lựa chọn thuộc10 nhóm văn bản; mâu thuẫn dẫn chiếu
NĐ236 được trình bày riêng. Chọn kết quả, ghi chú nếu cần, rồi tải
`amendment-review-decisions.json`. Lựa chọn được lưu trong trình duyệt.

Giao diện mới có ba phần OCR, TVPL và PDF gốc nhúng ngay cạnh. Trên điện thoại
ba phần xếp dọc. PDF chỉ tải khi mở mục; có thể chọn nguồn PDF khác hoặc mở tab
riêng. Mục thiếu TVPL/chưa căn chỉnh được ghi rõ, không gắn nhãn giả cho text
PDF hoặc điều khoản sửa đổi. Giữ các lựa chọn đã lưu từ bản UI trước.

Đây là nghiệm thu **lượt rà soát có giới hạn nguồn**, chưa chứng nhận toàn bộ
chuỗi pháp luật hiện hành và chưa mở khóa corpus/TRAIN. Các mức risk là đề xuất
Silver đã kiểm quote, không phải51 lỗi pháp luật/OCR đã được chứng minh.

| Nhóm cần xem | Số mục |
|---|---:|
| NĐ151/2024 | 4 |
| NĐ158/2024 | 6 |
| NĐ67/2023 | 1 |
| NĐ236/2026 | 4 |
| TT13/2025/BCA | 4 |
| TT17/2026/BXD | 7 |
| TT19/2026/BXD | 6 |
| NĐ218/2026 | 16 |
| NĐ220/2026 | 2 |
| NĐ105/2025 | 1 |

## Những việc đã thực hiện

- Rà đủ175 gói:102 chênh lệch đoạn đích và73 nội dung phụ lục thay thế.
  Gemini/9router phân loại61 thấp,64 trung bình,50 cao. Không yêu cầu người dùng
  duyệt nhóm thấp/trung bình trong lượt này. Không sửa nguồn hay promote edition.
- Tất cả175 gói có review với ID và quote nguyên văn hợp lệ. Batch28 phải gộp
  từng mục từ hai raw response; mỗi verdict giữ đường dẫn/hash response thực,
  không giả một response hoàn chỉnh hoặc bịa verdict còn thiếu.
- Thêm một mục cao: Phụ lục VI NĐ105 thay Phụ lục II NĐ67, PDF trang88–100.
  Đã tải phần Công báo kế tiếp, xác nhận bắt đầu Phụ lục VII, nên ranh giới
  Phụ lục VI không còn được suy ra từ một tệp bị cắt dở. Ma trận phí/khấu trừ
  vẫn cần kiểm hàng/cột; text tuyến tính không tự chứng minh đúng bảng.
- Loại một cảnh báo bảng giả: Điều37 NĐ218 là phần Hướng dẫn thuần text.
  Gate bảng hiện còn74 mục; không dùng thao tác đổi nhãn để xóa nội dung nguồn.
- Tải và pin nguồn chính thức NĐ135/2021, NĐ38/2024 và NQ66.22/2026. Xác minh
  Điều60 NĐ38 sửa NĐ135 dù tên văn bản là về thủy sản. Điều5(1) NQ66.22 là
  điều kiện thực sự, không mặc định chỉ có tài khoản mức2 đã đủ hưởng ưu đãi.
- Rà15 việc cũ:4 nghĩa vụ có bằng chứng hoàn thành theo phạm vi,11 vẫn thiếu
  chứng cứ cho exact edition/payload hoặc đóng chuỗi hai chiều. Xem
  `final-acceptance-v2/queue-dispositions.json`; không đổi chúng thành PASS.
- Tạo disposition cho toàn bộ533 quan hệ. Nguồn PDF/OCR gốc18 cặp giữ hash;
  Gold/split đã dựng lại, không có hàng TRAIN cũ cần loại trong revision này.

## Nghiệm thu kỹ thuật

- 242 test liên quan PASS.
- HTML kiểm tại1440px và390px: không tràn ngang;51 lựa chọn xuất JSON;
  lưu trạng thái và tạo payload xuất đạt. Trạng thái QA giả đã được phục hồi.
- 399 link được kiểm;15 PDF có kiểm giới hạn trang vật lý, không có link hỏng
  hoặc số trang vượt tài liệu. Các vị trí còn là ứng viên được ghi đúng là ứng
  viên. PDF có đuôi `.bin` được sao chép nguyên bytes sang `.pdf` trong bundle
  để trình duyệt đọc thuận tiện, không sửa snapshot gốc.
- Manifest114 đầu vào/6 đầu ra tại thời điểm kiểm không có lệch hash.
- Gemini/9router chiến dịch này dùng36 request gồm các lượt phục hồi có giới
  hạn;879.797 token do provider báo. Chi phí upstream của request timeout chưa
  biết, không được ghi là0. Không quy timeout thành mọi tài khoản hết quota.

## Điều kiện còn khóa

NĐ236 Điều18(3), trang vật lý14, ghi dẫn chiếu Điều12 trong cả PDF chính thức
và bản TVPL đã lưu, trong khi chủ đề tương ứng ở Điều13/14. Chưa có bản đính
chính giải quyết được trong các kết quả đã kiểm. Giữ nguyên nguồn và khóa áp
dụng ngày hiệu lực cho phần mâu thuẫn; người duyệt cũng không được dùng suy
đoán để sửa dẫn chiếu thành luật đã xác minh.

Gate nghiệm thu: `READY_FOR_FINAL_HUMAN_REVIEW_WITH_BLOCKED_SOURCES`.
Gate đóng chuỗi pháp lý: `STOP_NOT_MET_SOURCE_INTERNAL_REFERENCE_CONFLICT`.
Chưa có dữ liệu nào được promote. Sau khi nhận file quyết định, đối chiếu ID,
hash edition và từng lựa chọn; chỉ tạo revision mới cho sửa chữa có chứng cứ.
