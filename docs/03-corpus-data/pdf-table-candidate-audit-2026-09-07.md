# PDF table-candidate audit

Read-only audit using the same `TABLE_SETTINGS` as ingestion. A candidate is not considered a real table solely because `pdfplumber` found it; the validator result and geometry are recorded separately.

- Source-PDF candidates: **186**
- Accepted by validator: **38**
- Rejected/reclaimed as text: **148**
- Missing/error records: **0**

## Accepted candidates — must match a visible table in the PDF

| Doc | Page | Candidate | Rows | Cols | Empty ratio | Line objects | Rectangle edges | Preview |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| `LAW-DUONGBO-2024` | 67 | 1 | 2 | 3 | 0.0 | 0 | 100 | 1.1 Phí sử dụng đường bộ thu qua đầu phương tiện đối với xe ô tô Chính phủ 1.1a Phí sử dụng đường bộ cao tốc đối với phương tiện lưu thông trên đường bộ cao tốc thuộc sở hữu toàn dân do Nhà nước đại diện chủ sở hữu và trực tiếp quản lý, khai thác Chính phủ đối với đường bộ cao tốc do Bộ Giao thông vận tải quản lý; Hội đồng nhân dân cấp tỉnh đối với đường bộ cao tốc do địa phương quản lý |
| `LAW-DUONGBO-2024` | 67 | 3 | 2 | 3 | 0.0 | 0 | 100 | STT TÊN QUY HOẠCH VĂN BẢN QUY ĐỊNH 23 Quy hoạch kết cấu hạ tầng đường bộ Luật Đường bộ số 35/2024/QH15 |
| `TT-47-2024-BGTVT` | 30 | 1 | 5 | 4 | 0.6 | 0 | 222 | Loại ắc quy/điện áp-dung lượng (V-kWh): TT Ký hiệu ĐC Loại ĐC Công suất lớn nhất |
| `TT-47-2024-BGTVT` | 30 | 2 | 4 | 4 | 0.688 | 0 | 172 | Thông tin các trục Kiểu treo Kiểu giảm chấn Số lốp Cỡ lốp |
| `TT-47-2024-BGTVT` | 33 | 1 | 2 | 3 | 0.5 | 0 | 44 | Thông số kỹ thuật(5) Giá trị Đơn vị |
| `TT-47-2024-BGTVT` | 36 | 1 | 8 | 2 | 0.062 | 0 | 215 | Biển số: Tình trạng phương tiện: Loại phương tiện: Mã số VIN: |
| `TT-47-2024-BGTVT` | 36 | 2 | 14 | 2 | 0.214 | 0 | 341 | Thông số kích thước, khối lượng cơ bản Kích thước bao (DxRxC) (mm): Kích thước lòng/ bao thùng xe/ bao xi téc (mm): |
| `TT-47-2024-BGTVT` | 37 | 1 | 16 | 4 | 0.625 | 0 | 465 | Công suất lớn nhất của động cơ điện (kW): Loại ắc quy/điện áp-dung lượng (V-kWh): Hệ thống truyền lực |
| `TT-47-2024-BGTVT` | 38 | 1 | 6 | 2 | 0.0 | 0 | 167 | Biển số: Tình trạng phương tiện: Loại phương tiện: Mã số VIN: |
| `TT-47-2024-BGTVT` | 38 | 2 | 8 | 2 | 0.312 | 0 | 167 | Khối lượng bản thân (kg): Kích thước bao (DxRxC) (mm): |
| `TT-47-2024-BGTVT` | 38 | 3 | 3 | 3 | 0.667 | 0 | 64 | Thông số kỹ thuật Giá trị Đơn vị |
| `TT-47-2024-BGTVT` | 39 | 1 | 15 | 5 | 0.387 | 0 | 396 | Danh mục Lần kiểm định trong ngày Ghi chú Lần 1 Lần 2 Lần 3 |
| `TT-47-2024-BGTVT` | 43 | 1 | 9 | 4 | 0.333 | 0 | 218 | TT Loại phương tiện Chu kỳ (tháng) Chu kỳ đầu (1) Chu kỳ định kỳ (2) |
| `TT-47-2024-BGTVT` | 44 | 1 | 17 | 4 | 0.25 | 0 | 372 | 2.3 Có cải tạo (3) 12 06 3. Ô tô chở người các loại trên 08 chỗ (không kể chỗ của người của lái xe) và ô tô chở người chuyên dùng 24 |
| `TT-47-2024-BGTVT` | 49 | 1 | 9 | 2 | 0.056 | 0 | 243 | Cơ sở nhập khẩu: Điện thoại: Địa chỉ: |
| `TT-47-2024-BGTVT` | 49 | 2 | 20 | 2 | 0.175 | 0 | 501 | Thông số kích thước, khối lượng cơ bản Kích thước bao (DxRxC) (mm): |
| `TT-47-2024-BGTVT` | 50 | 1 | 11 | 4 | 0.659 | 0 | 354 | Hệ thống lái Kiểu cơ cấu lái: Kiểu dẫn động: |
| `TT-47-2024-BGTVT` | 50 | 3 | 4 | 3 | 0.667 | 0 | 37 | Đường kiểm tra phanh(1): ……………………………………………….….................. Thời gian kiểm định: …………………………………………………………………. |
| `TT-47-2024-BGTVT` | 53 | 1 | 13 | 4 | 0.288 | 0 | 318 | - Tình trạng hoạt động; lực điều khiển; các chi tiết của hệ thống điều khiển; các thiết bị chỉ thị; cơ cấu hạn chế hành trình. 7 Hệ thống phanh(3) - Yêu cầu chung: dầu phanh hoặc khí nén; đường ống dẫn dầu phanh hoặc khí nén; cơ cấu điều khiển; hành trình bàn đạp phanh; bình chứa khí nén; lực điều khiển cơ cấu phanh; - Yêu cầu đối với đường thử phanh; - Yêu cầu đối với hiệu quả phanh. |
| `TT-47-2024-BGTVT` | 55 | 1 | 8 | 4 | 0.438 | 0 | 163 | TT Thông số Giá trị Kết luận 1 Nồng độ CO (%) |
| `TT-47-2024-BGTVT` | 59 | 1 | 2 | 6 | 0.5 | 0 | 59 | STT Số quản lý hồ sơ phương tiện Biển số đăng ký Số sêri Giấy chứng nhận, Tem kiểm định Ghi chú Chủ xe ký nhận |
| `TT-47-2024-BGTVT` | 59 | 2 | 2 | 6 | 0.5 | 0 | 76 | STT Số phiếu kiểm định Biển số đăng ký Số sêri Giấy chứng nhận, Tem kiểm định Ghi chú Chủ xe ký nhận |
| `TT-47-2024-BGTVT` | 59 | 3 | 2 | 6 | 0.5 | 0 | 76 | STT Biển số đăng ký Lý do cấp lại Số sêri Giấy chứng nhận, Tem kiểm định Ghi chú Chủ xe ký nhận |
| `TT-47-2024-BGTVT` | 59 | 4 | 2 | 6 | 0.333 | 0 | 58 | Ngày Số lượng xe Giấy chứng nhận, Tem kiểm định Miễn kiểm định Kiểm định Số lượng cấp Số lượng hỏng Seri hỏng |
| `TT-47-2024-BGTVT` | 63 | 1 | 14 | 4 | 0.125 | 0 | 330 | STT Nội dung tính toán Nội dung cải tạo Xe ô tô Rơ moóc, sơ mi rơ moóc |
| `TT-47-2024-BGTVT` | 64 | 1 | 16 | 5 | 0.3 | 0 | 388 | của thân xe hoặc thùng xe với khung xe; thành thùng xe; mui phủ. 3 Khung xương ghế và liên kết của ghế với sàn xe x x (7) |
| `TT-47-2024-BGTVT` | 65 | 1 | 6 | 3 | 0.0 | 0 | 124 | STT Nội dung tính toán Nội dung cải tạo 1 Tính toán cơ cấu di chuyển --- |
| `TT-47-2024-BGTVT` | 68 | 1 | 2 | 5 | 0.0 | 0 | 49 | Biển số đăng ký Số động cơ Số khung Loại phương tiện Nhãn hiệu-số loại ... … … … … |
| `TT-47-2024-BGTVT` | 68 | 2 | 3 | 4 | 0.5 | 0 | 85 | TT Tổng thành, hệ thống, nội dung cải tạo(*) Theo thiết kế (**) Kết quả kiểm tra thực tế(***) 1 |
| `TT-47-2024-BGTVT` | 70 | 1 | 2 | 5 | 0.0 | 0 | 49 | Biển số đăng ký Số động cơ Số khung Loại phương tiện Nhãn hiệu-số loại ... … … … … |
| `TT-47-2024-BGTVT` | 70 | 2 | 3 | 4 | 0.5 | 0 | 85 | TT Tổng thành, hệ thống, nội dung cải tạo(*) Theo thiết kế(**) Kết quả kiểm tra thực tế(***) 1 |
| `TT-47-2024-BGTVT` | 75 | 1 | 8 | 5 | 0.25 | 0 | 232 | ST T Thông số kỹ thuật Đơn vị Xe cơ giới trước cải tạo Xe cơ giới sau cải tạo 1 Loại phương tiện --- |
| `TT-47-2024-BGTVT` | 76 | 1 | 5 | 5 | 0.48 | 0 | 148 | 8 Số người cho phép chở (ngồi/đứng/nằm): (không bao gồm người lái) người 9 Khối lượng hàng chuyên chở cho phép tham gia giao thông kg |
| `TT-47-2024-BGTVT` | 77 | 1 | 6 | 5 | 0.4 | 0 | 176 | STT Thông số kỹ thuật Đơn vị Xe máy chuyên dùng trước cải tạo Xe máy chuyên dùng sau cải tạo 1 Loại phương tiện |
| `TT-47-2024-BGTVT` | 77 | 2 | 2 | 5 | 0.4 | 0 | 64 | STT Thông số kỹ thuật Đơn vị Xe máy chuyên dùng trước cải tạo Xe máy chuyên dùng sau cải tạo 1 |
| `TT-47-2024-BGTVT` | 78 | 1 | 9 | 5 | 0.422 | 0 | 260 | STT Thông số kỹ thuật Đơn vị Xe mô tô, xe gắn máy trước cải tạo Xe mô tô, xe gắn máy sau cải tạo 1 Loại phương tiện |
| `TT-47-2024-BGTVT` | 80 | 1 | 2 | 5 | 0.5 | 0 | 64 | TT Biển đăng ký Số động cơ Số khung Ký hiệu thiết kế |
| `TT-47-2024-BGTVT` | 80 | 2 | 10 | 5 | 0.38 | 0 | 288 | TT Thông số kỹ thuật Đơn vị Xe cơ giới trước cải tạo Xe cơ giới sau cải tạo 1 Loại phương tiện --- |

## Rejected candidates — text reclaimed

| Doc | Page | Candidate | Reason | Rows | Cols | Empty ratio | Line objects | Rectangle edges | Preview |
|---|---:|---:|---|---:|---:|---:|---:|---:|---|
| `LAW-TTATGTDB-2024-P1` | 1 | 1 | `too_few_rows` | 1 | 3 | 0.0 | 0 | 8 | được các phương tiện tham gia giao thông đường bộ đến từ hướng khác nhường |
| `LAW-TTATGTDB-2024-P1` | 2 | 1 | `sparse_sentence_rows` | 4 | 2 | 0.5 | 0 | 16 | 13. Thiết bị an toàn cho trẻ em là thiết bị có đủ khả năng bảo đảm an toàn cho trẻ em ở tư thế ngồi hoặc nằm trên xe ô tô, được thiết kế để giảm nguy cơ chấn |
| `LAW-TTATGTDB-2024-P1` | 2 | 2 | `sparse_sentence_rows` | 5 | 2 | 0.5 | 0 | 20 | 14. Thiết bị thông minh hỗ trợ chỉ huy, điều khiển giao thông đường bộ là thiết bị kỹ thuật công nghệ có khả năng phát hiện, phân tích, đánh giá các tình huống |
| `LAW-TTATGTDB-2024-P1` | 12 | 1 | `too_few_columns` | 11 | 1 | 0.0 | 0 | 44 | 6. Vạch kẻ đường là vạch chỉ sự phân chia làn đường, vị trí hoặc hướng đi, vị trí dừng lại. |
| `LAW-TTATGTDB-2024-P2` | 11 | 1 | `sparse_sentence_rows` | 5 | 2 | 0.5 | 0 | 20 | 1. Biển số xe đưa ra đấu giá là biển số xe ô tô, xe mô tô, xe gắn máy được quy định tại điểm c và điểm d khoản 2 Điều 36 của Luật này, được công khai để tổ |
| `LAW-TTATGTDB-2024-P2` | 11 | 2 | `sparse_sentence_rows` | 3 | 2 | 0.5 | 0 | 12 | 2. Giá khởi điểm của một biển số xe ô tô đưa ra đấu giá không thấp hơn 40 triệu đồng; giá khởi điểm một biển số xe mô tô, xe gắn máy đưa ra đấu giá không |
| `LAW-TTATGTDB-2024-P2` | 12 | 1 | `sparse_sentence_rows` | 5 | 2 | 0.5 | 0 | 16 | 4. Khi hết thời hạn đăng ký tham gia đấu giá mà chỉ có một người đăng ký tham gia đấu giá hoặc có nhiều người đăng ký tham gia đấu giá nhưng chỉ có một |
| `LAW-TTATGTDB-2024-P2` | 12 | 2 | `sparse_sentence_rows` | 3 | 2 | 0.5 | 0 | 10 | 5. Đăng ký xe và biển số xe trúng đấu giá sau khi chuyển nhượng, trao đổi, tặng cho, để thừa kế xe gắn biển số xe trúng đấu giá được quản lý, cấp, thu hồi |
| `LAW-TTATGTDB-2024-P2` | 12 | 3 | `sparse_sentence_rows` | 3 | 2 | 0.5 | 0 | 10 | 6. Số tiền thu được từ đấu giá biển số xe sau khi trừ các khoản chi phí tổ chức đấu giá, chi phí quảng cáo, chi phí quản trị hệ thống đấu giá được nộp vào ngân |
| `LAW-TTATGTDB-2024-P2` | 12 | 4 | `sparse_sentence_rows` | 3 | 2 | 0.5 | 0 | 10 | b) Được đăng ký biển số xe trúng đấu giá gắn với phương tiện thuộc sở hữu của mình tại cơ quan Công an nơi quản lý biển số xe trúng đấu giá hoặc nơi thường |
| `LAW-TTATGTDB-2024-P2` | 12 | 5 | `sparse_sentence_rows` | 4 | 2 | 0.5 | 0 | 13 | d) Trong thời hạn 30 ngày kể từ ngày có thông báo kết quả trúng đấu giá mà chưa được cấp quyết định xác nhận biển số xe trúng đấu giá, nếu người trúng đấu |
| `LAW-TTATGTDB-2024-P2` | 12 | 6 | `sparse_sentence_rows` | 5 | 2 | 0.5 | 0 | 16 | đ) Trong thời hạn 12 tháng kể từ ngày được cấp quyết định xác nhận biển số xe trúng đấu giá, nếu người trúng đấu giá chết nhưng chưa thực hiện thủ tục đăng |
| `LAW-TTATGTDB-2024-P2` | 13 | 1 | `sparse_sentence_rows` | 7 | 2 | 0.5 | 0 | 28 | a) Nộp đủ số tiền trúng đấu giá trong thời hạn 30 ngày kể từ ngày có thông báo kết quả trúng đấu giá; tiền trúng đấu giá không bao gồm lệ phí đăng ký, cấp biển |
| `LAW-TTATGTDB-2024-P2` | 13 | 2 | `sparse_sentence_rows` | 7 | 2 | 0.5 | 0 | 28 | b) Thực hiện thủ tục đăng ký xe để gắn biển số xe trúng đấu giá trong thời hạn 12 tháng kể từ ngày được cấp quyết định xác nhận biển số xe trúng đấu giá; trường |
| `LAW-TTATGTDB-2024-P2` | 13 | 3 | `too_few_columns` | 2 | 1 | 0.0 | 0 | 7 | 3. Chính phủ quy định chi tiết Điều này. Điều |
| `LAW-TTATGTDB-2024-P2` | 13 | 4 | `sparse_sentence_rows` | 3 | 2 | 0.5 | 0 | 12 | a) Chứng nhận thu hồi đăng ký xe, biển số xe; chứng nhận thu hồi đăng ký xe đối với trường hợp chuyển nhượng, trao đổi, tặng cho, để thừa kế xe gắn với biển |
| `LAW-TTATGTDB-2024-P2` | 14 | 1 | `sparse_sentence_rows` | 4 | 2 | 0.5 | 0 | 16 | a) Đã có chứng nhận chất lượng an toàn kỹ thuật và bảo vệ môi trường, phiếu kiểm tra chất lượng xuất xưởng xe cơ giới, xe máy chuyên dùng để di chuyển từ |
| `LAW-TTATGTDB-2024-P2` | 14 | 2 | `sparse_sentence_rows` | 7 | 2 | 0.5 | 0 | 28 | b) Xe làm thủ tục thu hồi để tái xuất hoặc chuyển quyền sở hữu; xe phục vụ các sự kiện do Đảng, Nhà nước tổ chức; xe đăng ký ở nước ngoài được cơ quan |
| `LAW-TTATGTDB-2024-P2` | 14 | 3 | `sparse_sentence_rows` | 3 | 2 | 0.5 | 0 | 12 | b) Xe nhập khẩu được miễn thuế hoặc xe tạm nhập của cơ quan, tổ chức, cá nhân nước ngoài mà tái xuất, chuyển quyền sở hữu hoặc tiêu hủy; xe hết thời hạn |
| `LAW-TTATGTDB-2024-P2` | 15 | 1 | `sparse_sentence_rows` | 3 | 2 | 0.5 | 0 | 12 | c) Xe đã đăng ký nhưng phát hiện hồ sơ xe bị làm giả hoặc có kết luận của cơ quan có thẩm quyền về việc thay đổi trái phép số khung, số máy; xe tháo máy để |
| `LAW-TTATGTDB-2024-P2` | 15 | 2 | `sparse_sentence_rows` | 3 | 2 | 0.5 | 0 | 12 | 7. Bộ trưởng Bộ Công an quy định trình tự, thủ tục cấp, thu hồi chứng nhận đăng ký xe, biển số xe cơ giới, xe máy chuyên dùng tham gia giao thông đường bộ, |
| `LAW-TTATGTDB-2024-P2` | 15 | 3 | `sparse_sentence_rows` | 3 | 2 | 0.5 | 0 | 12 | 8. Bộ trưởng Bộ Quốc phòng quy định trình tự, thủ tục cấp, thu hồi chứng nhận đăng ký xe, biển số xe cơ giới, xe máy chuyên dùng tham gia giao thông |
| `LAW-TTATGTDB-2024-P2` | 16 | 1 | `sparse_sentence_rows` | 4 | 2 | 0.5 | 0 | 16 | 4. Việc thừa nhận chứng nhận chất lượng an toàn kỹ thuật và bảo vệ môi trường của nước ngoài đối với xe cơ giới, phụ tùng xe cơ giới được thực hiện theo |
| `LAW-TTATGTDB-2024-P2` | 35 | 1 | `too_few_columns` | 20 | 1 | 0.0 | 0 | 80 | 3. Việc đào tạo để nâng hạng giấy phép lái xe thực hiện đối với những đối tượng sau đây: |
| `LAW-TTATGTDB-2024-P2` | 39 | 1 | `sparse_sentence_rows` | 3 | 2 | 0.5 | 0 | 12 | a) Quan sát, nắm tình hình người, phương tiện tham gia giao thông đường bộ; tình hình trật tự, an toàn giao thông đường bộ; an ninh, trật tự trên tuyến giao |
| `LAW-TTATGTDB-2024-P2` | 40 | 1 | `sparse_sentence_rows` | 3 | 2 | 0.5 | 0 | 12 | i) Phối hợp với cơ quan quản lý đường bộ phát hiện, ngăn chặn hành vi vi phạm quy định của pháp luật về bảo vệ công trình đường bộ và hành lang an toàn |
| `LAW-TTATGTDB-2024-P2` | 40 | 2 | `sparse_sentence_rows` | 6 | 2 | 0.5 | 0 | 24 | a) Dừng phương tiện tham gia giao thông đường bộ theo quy định tại Điều 66 của Luật này để kiểm tra việc chấp hành các quy định về quy tắc giao thông đường |
| `LAW-TTATGTDB-2024-P2` | 41 | 1 | `sparse_sentence_rows` | 3 | 2 | 0.5 | 0 | 12 | ử dụng hệ thống, phương tiện, thiết bị, dữ liệu theo quy định tại các khoản 1, 2, 3 và 4 Điều 67 của Luật này và vũ khí, công cụ hỗ trợ theo quy |
| `LAW-TTATGTDB-2024-P2` | 42 | 1 | `too_few_columns` | 2 | 1 | 0.0 | 0 | 6 | 4. Có tin báo, tố giác, phản ánh, kiến nghị, đề nghị của cơ quan, tổ chức, cá nhân về tội phạm, hành vi vi phạm pháp luật khác. |
| `LAW-TTATGTDB-2024-P2` | 42 | 2 | `too_few_columns` | 14 | 1 | 0.0 | 0 | 42 | 1. Vận hành, sử dụng hệ thống giám sát bảo đảm an ninh, trật tự, an toàn giao thông đường bộ; hệ thống camera trên tuyến giao thông, trong đô thị; công trình, |
| `LAW-TTATGTDB-2024-P2` | 42 | 3 | `too_few_columns` | 8 | 1 | 0.0 | 0 | 24 | 1. Khi thực hiện nhiệm vụ tuần tra, kiểm soát, chỉ huy, điều khiển giao thông đường bộ, giải quyết tai nạn giao thông đường bộ, trong trường hợp cấp bách để |
| `LAW-TTATGTDB-2024-P2` | 43 | 1 | `sparse_sentence_rows` | 6 | 3 | 0.667 | 0 | 21 | cấp bách chấm dứt. Trường hợp người, phương tiện, thiết bị dân sự được huy động làm nhiệm vụ bị thiệt hại thì được hưởng chế độ, chính sách, đền bù; đơn vị có người |
| `LAW-TTATGTDB-2024-P2` | 43 | 2 | `too_few_columns` | 16 | 1 | 0.0 | 0 | 32 | 1. Khi phát hiện phương tiện giao thông đường bộ vi phạm quy định dừng, đỗ trên đường bộ gây cản trở, ùn tắc giao thông hoặc nguy cơ dẫn đến tai nạn giao thông |
| `LAW-TTATGTDB-2024-P2` | 44 | 1 | `too_few_columns` | 5 | 1 | 0.0 | 0 | 20 | 3. Vũ khí, công cụ hỗ trợ trang bị được quản lý theo quy định của pháp luật về quản lý, sử dụng vũ khí, vật liệu nổ và công cụ hỗ trợ; phương tiện, thiết bị kỹ |
| `LAW-TTATGTDB-2024-P2` | 46 | 1 | `sparse_sentence_rows` | 13 | 3 | 0.641 | 0 | 35 | Điều 73. Ngăn chặn hành vi không chấp hành yêu cầu kiểm tra, kiểm soát, cản trở, chống người thi hành công vụ |
| `LAW-TTATGTDB-2024-P2` | 47 | 1 | `sparse_sentence_rows` | 7 | 2 | 0.5 | 0 | 22 | c) Trường hợp người vi phạm có hành vi chống người thi hành công vụ thì tùy theo tình huống, tính chất, mức độ nguy hiểm của hành vi, người thi hành công vụ |
| `LAW-TTATGTDB-2024-P2` | 58 | 1 | `too_few_columns` | 3 | 1 | 0.0 | 0 | 9 | b) Giấy phép lái xe hạng A2 được tiếp tục điều khiển xe mô tô hai bánh có dung tích xi-lanh từ 175 cm3 trở lên hoặc có công suất động cơ điện từ 14 kW trở lên |
| `LAW-TTATGTDB-2024-P2` | 59 | 1 | `too_few_columns` | 32 | 1 | 0.0 | 0 | 128 | c) Giấy phép lái xe hạng A3 được tiếp tục điều khiển xe mô tô ba bánh, các loại xe quy định cho giấy phép lái xe hạng A1 quy định tại điểm a khoản này và |
| `LAW-DUONGBO-2024` | 5 | 1 | `sparse_sentence_rows` | 6 | 2 | 0.5 | 0 | 20 | a) Quốc lộ là đường nối liền Thủ đô Hà Nội với trung tâm hành chính cấp tỉnh; đường nối liền các trung tâm hành chính cấp tỉnh; đường có vị trí quan trọng đối |
| `LAW-DUONGBO-2024` | 5 | 2 | `sparse_sentence_rows` | 3 | 2 | 0.5 | 0 | 10 | c) Đường huyện là đường nối trung tâm hành chính của huyện với trung tâm hành chính của xã, cụm xã hoặc trung tâm hành chính của huyện lân cận; đường có |
| `LAW-DUONGBO-2024` | 6 | 1 | `sparse_sentence_rows` | 3 | 2 | 0.5 | 0 | 10 | d) Đường xã là đường nối trung tâm hành chính của xã với thôn, làng, ấp, bản, buôn, bon, phum, sóc (sau đây gọi là thôn) và điểm dân cư nông thôn hoặc đường nối |
| `LAW-DUONGBO-2024` | 6 | 2 | `sparse_sentence_rows` | 3 | 3 | 0.667 | 0 | 12 | e) Đường đô thị là đường trong phạm vi địa giới hành chính nội thành, nội thị bao gồm: đường cao tốc đô thị, đường phố, đường ngõ, ngách, kiệt, hẻm trong đô thị; |
| `LAW-DUONGBO-2024` | 8 | 1 | `sparse_sentence_rows` | 4 | 2 | 0.5 | 0 | 16 | b) Tên, số hiệu đường bộ tham gia vào mạng lưới đường bộ quốc tế thực hiện theo điều ước quốc tế giữa nước Cộng hòa xã hội chủ nghĩa Việt Nam với các quốc |
| `LAW-DUONGBO-2024` | 19 | 1 | `too_few_columns` | 6 | 1 | 0.0 | 0 | 24 | 1. Bảo vệ kết cấu hạ tầng đường bộ bao gồm: a) Hoạt động bảo đảm an toàn kết cấu hạ tầng đường bộ; |
| `LAW-DUONGBO-2024` | 19 | 2 | `too_few_columns` | 17 | 1 | 0.0 | 0 | 68 | 3. Trách nhiệm bảo vệ kết cấu hạ tầng đường bộ quy định như sau: a) Bộ Giao thông vận tải tổ chức thực hiện bảo vệ kết cấu hạ tầng đường bộ |
| `LAW-DUONGBO-2024` | 20 | 1 | `too_few_columns` | 6 | 1 | 0.0 | 0 | 18 | 4. Tổ chức, cá nhân phát hiện công trình đường bộ bị hư hỏng hoặc bị xâm hại, hành lang an toàn đường bộ bị lấn chiếm phải kịp thời thông báo cho Ủy ban nhân |
| `LAW-DUONGBO-2024` | 28 | 1 | `sparse_sentence_rows` | 3 | 2 | 0.5 | 0 | 16 | việc thẩm tra, thẩm định an toàn giao thông được thực hiện cùng với công tác thẩm tra, |
| `LAW-DUONGBO-2024` | 29 | 1 | `too_few_rows` | 1 | 2 | 0.0 | 0 | 8 | thông thông suốt, an toàn |
| `LAW-DUONGBO-2024` | 40 | 1 | `too_few_rows` | 1 | 2 | 0.0 | 0 | 9 | 1. Chi phí quản lý, vận hành , khai thác, bảo trì và bảo vệ |
| `LAW-DUONGBO-2024` | 40 | 2 | `sparse_sentence_rows` | 3 | 3 | 0.556 | 0 | 14 | 4. Đối với các trường hợp quy định tại khoản 8 Điều 37 của Luật này thì chi phí được sử dụng trong tổng mức đầu tư của dự án |
| `LAW-DUONGBO-2024` | 41 | 1 | `too_few_rows` | 1 | 2 | 0.0 | 0 | 8 | dịch vụ sử dụng đường bộ của các dự án đầu tư , xây dựng |
| `LAW-DUONGBO-2024` | 41 | 2 | `sparse_sentence_rows` | 4 | 2 | 0.5 | 0 | 16 | Điều 43. Thanh toán điện tử giao thông đường bộ 1. Thanh toán điện tử giao thông đường bộ là việc thanh toán các loại phí, giá, |
| `LAW-DUONGBO-2024` | 41 | 3 | `sparse_sentence_rows` | 3 | 2 | 0.5 | 0 | 12 | 2. Tài khoản giao thông là tài khoản mở cho chủ phương tiện giao thông đường bộ và kết nối với phương tiện thanh toán hợp pháp để thực hiện thanh toán |
| `LAW-DUONGBO-2024` | 43 | 1 | `too_few_columns` | 6 | 1 | 0.0 | 0 | 12 | Trường hợp quyết định tách dự án thành các tiểu dự án, dự án thành phần, cấp quyết định chủ trương đầu tư quyết định việc giao cho một cơ quan chủ trì chịu |
| `LAW-DUONGBO-2024` | 44 | 1 | `sparse_sentence_rows` | 4 | 2 | 0.5 | 0 | 16 | 1. Việc mở rộng, nâng cấp đường cao tốc hoặc đường bộ đang khai thác nâng cấp thành đường cao tốc được thực hiện để đáp ứng yêu cầu vận tải, phục vụ phát |
| `LAW-DUONGBO-2024` | 44 | 2 | `sparse_sentence_rows` | 4 | 2 | 0.5 | 0 | 16 | 2. Đối với dự án đã được đầu tư theo phương thức đối tác công tư đang trong giai đoạn thực hiện hợp đồng dự án, cơ quan ký kết hợp đồng thỏa thuận với nhà |
| `LAW-DUONGBO-2024` | 44 | 3 | `sparse_sentence_rows` | 4 | 2 | 0.5 | 0 | 16 | 3. Trường hợp thỏa thuận được với nhà đầu tư, cơ quan có thẩm quyền thực hiện thủ tục điều chỉnh chủ trương đầu tư, dự án đầu tư theo quy định của Luật |
| `LAW-DUONGBO-2024` | 44 | 4 | `sparse_sentence_rows` | 3 | 2 | 0.5 | 0 | 12 | Luật Đầu tư theo phương thức đối tác công tư đối với trường hợp chấm dứt hợp đồng vì lợi ích quốc gia, bảo đảm yêu cầu về quốc phòng, an ninh |
| `LAW-DUONGBO-2024` | 63 | 1 | `sparse_sentence_rows` | 4 | 2 | 0.5 | 0 | 16 | 2. Dịch vụ đại lý vận tải hàng hóa là việc tổ chức, cá nhân được đơn vị kinh doanh vận tải thuê thực hiện một hoặc nhiều công đoạn trong quá trình vận tải, trừ |
| `LAW-DUONGBO-2024` | 67 | 2 | `sparse_sentence_rows` | 3 | 2 | 0.5 | 0 | 12 | 21/2017/QH14 đã được sửa đổi, bổ sung một số điều theo Luật số 15/2023/QH15, Luật số |
| `LAW-DUONGBO-2024` | 68 | 1 | `sparse_sentence_rows` | 3 | 2 | 0.5 | 0 | 12 | hoặc đường bộ đang khai thác được cải tạo, nâng cấp thành đường cao tốc nhưng phải bảo đảm quyền lựa chọn của |
| `LAW-DUONGBO-2024` | 68 | 2 | `sparse_sentence_rows` | 4 | 2 | 0.5 | 0 | 16 | Sửa đổi, bổ sung khoản 5 và bổ sung khoản 5a vào sau khoản 5 Điều 51 của Luật Điện lực số 28/2004/QH11 đã được sửa đổi, bổ sung một số điều theo Luật số |
| `LAW-DUONGBO-2024` | 68 | 3 | `sparse_sentence_rows` | 3 | 2 | 0.5 | 0 | 12 | “5. Ở những đoạn giao chéo giữa đường dây dẫn điện trên không với đường sắt, chiều cao tối thiểu của dây dẫn điện tại điểm thấp nhất khi dây dẫn ở trạng thái võng |
| `LAW-DUONGBO-2024` | 68 | 4 | `sparse_sentence_rows` | 3 | 2 | 0.5 | 0 | 12 | Trường hợp điểm cao nhất trên phương tiện vận chuyển có chiều cao lớn hơn 4,5 mét thì chủ phương tiện phải liên hệ với đơn vị quản lý công trình lưới điện cao áp để |
| `LAW-DUONGBO-2024` | 69 | 1 | `sparse_sentence_rows` | 2 | 2 | 0.5 | 0 | 8 | 5a. Ở những đoạn giao chéo giữa đường dây dẫn điện trên không với đường bộ, |
| `LAW-DUONGBO-2024` | 69 | 2 | `sparse_sentence_rows` | 3 | 2 | 0.5 | 0 | 12 | Trường hợp điểm cao nhất trên phương tiện vận chuyển có chiều cao lớn hơn khoảng cách quy định tại khoản này thì chủ phương tiện phải liên hệ với đơn vị |
| `TT-47-2024-BGTVT` | 30 | 3 | `too_few_columns` | 2 | 1 | 0.0 | 0 | 24 | Nơi dán bản chà số khung (5) Nơi dán bản chà số động cơ |
| `TT-47-2024-BGTVT` | 32 | 1 | `sparse_sentence_rows` | 13 | 7 | 0.758 | 0 | 285 | TT Tên tài liệu Số hiệu Ghi chú 1 Bản sao Chứng nhận đăng ký xe |
| `TT-47-2024-BGTVT` | 32 | 2 | `wide_sparse_table` | 5 | 7 | 0.771 | 0 | 208 | TT(1) Ngày(2) Tài liệu Người cập nhật(5) Ký xác nhận(6) Ghi chú Tên(3) Số hiệu(4) |
| `TT-47-2024-BGTVT` | 33 | 2 | `too_few_columns` | 2 | 1 | 0.0 | 0 | 25 | Nơi dán bản chà số khung (6) Nơi dán bản chà số động cơ |
| `TT-47-2024-BGTVT` | 35 | 1 | `sparse_sentence_rows` | 7 | 4 | 0.429 | 0 | 174 | TT Tên tài liệu Số hiệu Ghi chú 1 Bản sao Chứng nhận đăng ký xe |
| `TT-47-2024-BGTVT` | 35 | 2 | `wide_sparse_table` | 7 | 7 | 0.837 | 0 | 280 | TT(1) Ngày(2) Tài liệu Người cập nhật(5) Ký xác nhận(6) Ghi chú Tên(3) Số hiệu(4) |
| `TT-47-2024-BGTVT` | 41 | 1 | `sparse_sentence_rows` | 14 | 4 | 0.446 | 0 | 322 | Danh mục Các lần kiểm định trong ngày Ghi chú Lần 1 Lần 2 |
| `TT-47-2024-BGTVT` | 42 | 1 | `sparse_sentence_rows` | 9 | 5 | 0.644 | 0 | 189 | Danh mục Các lần kiểm định trong ngày Ghi chú Lần 1 Lần 2 Lần 3 |
| `TT-47-2024-BGTVT` | 46 | 1 | `too_few_rows` | 1 | 2 | 0.5 | 0 | 24 | …….., ngày ….tháng... năm… Đại diện cơ sở đăng kiểm (ký tên, đóng dấu) |
| `TT-47-2024-BGTVT` | 46 | 2 | `too_few_columns` | 3 | 1 | 0.0 | 0 | 13 | …….., ngày ….tháng... năm… Đại diện cơ sở đăng kiểm |
| `TT-47-2024-BGTVT` | 47 | 1 | `too_few_rows` | 1 | 2 | 0.5 | 0 | 24 | …….., ngày ….tháng... năm… Đại diện cơ sở đăng kiểm (ký tên, đóng dấu) |
| `TT-47-2024-BGTVT` | 47 | 2 | `too_few_columns` | 3 | 1 | 0.0 | 0 | 13 | …….., ngày ….tháng... năm… Đại diện cơ sở đăng kiểm |
| `TT-47-2024-BGTVT` | 47 | 3 | `too_few_columns` | 5 | 1 | 0.0 | 0 | 10 | Địa chỉ: ………………………………………………………………… Điện thoại: ……………………… Email:……………………………… |
| `TT-47-2024-BGTVT` | 47 | 4 | `too_few_rows` | 1 | 2 | 0.5 | 0 | 24 | …….., ngày …. tháng ... năm… Đại diện cơ sở đăng kiểm (ký tên, đóng dấu) |
| `TT-47-2024-BGTVT` | 47 | 5 | `too_few_columns` | 3 | 1 | 0.0 | 0 | 13 | …….., ngày …. tháng ... năm… Đại diện cơ sở đăng kiểm |
| `TT-47-2024-BGTVT` | 50 | 2 | `sparse_sentence_rows` | 12 | 5 | 0.717 | 0 | 121 | ĐỀ NGHỊ KIỂM ĐỊNH NGOÀI CƠ SỞ ĐĂNG KIỂM Kính gửi: Cơ sở đăng kiểm (mã số) |
| `TT-47-2024-BGTVT` | 50 | 4 | `too_few_columns` | 3 | 1 | 0.0 | 0 | 13 | ……., ngày… tháng… năm .... Người đề nghị |
| `TT-47-2024-BGTVT` | 51 | 1 | `wide_sparse_table` | 20 | 11 | 0.632 | 0 | 863 | TT Tên thông số Giá trị TT Tên thông số 1 2 3 4 5 6 1 Nồng độ CO (%) 20 Lực phanh trái (N) |
| `TT-47-2024-BGTVT` | 51 | 2 | `boundary_fragments` | 2 | 2 | 0.25 | 0 | 19 | Ảnh tổng thể xe chiếm khoảng 75% diện tích của khung ảnh Ảnh biển số đăng ký của xe (1) Số phiếu kiểm định phải theo thứ tự tăng dần, phù hợp với thời gian thực hiện kiểm định phương tiện trong năm. |
| `TT-47-2024-BGTVT` | 52 | 1 | `sparse_sentence_rows` | 15 | 4 | 0.6 | 0 | 382 | TT Hạng mục kiểm tra Kết luận(1) I. THÔNG SỐ KỸ THUẬT CỦA XE |
| `TT-47-2024-BGTVT` | 55 | 2 | `too_few_rows` | 1 | 2 | 0.0 | 0 | 8 | Ảnh biển số đăng ký của xe Lãnh đạo cơ sở đăng kiểm (Ký, ghi rõ họ tên) |
| `TT-47-2024-BGTVT` | 60 | 1 | `wide_sparse_table` | 5 | 10 | 0.72 | 0 | 256 | Số TT Phân nhóm phương tiện Kiểm định lần 1 Kiểm định lần 2 Kiểm định từ lần 3 Số lượng tem kiểm định Số lượng giấy chứng nhận kiểm định Đạt Không đạt Đạt Không đạt Đạt Không đạt |
| `TT-47-2024-BGTVT` | 60 | 2 | `wide_sparse_table` | 3 | 13 | 0.615 | 0 | 182 | Cụm, hệ thống Nhận dạng Khung, ghế, thân vỏ Đ.cơ & HT liên quan Hệ thống truyền lực Hệ thống phanh Hệ thống lái Hệ thống treo Bánh lốp Hệ thống đèn, điện Khí xả Tiếng ồn Các cụm, HT khác Số PT không đạt |
| `TT-47-2024-BGTVT` | 61 | 1 | `too_many_tiny_cells` | 13 | 3 | 0.051 | 0 | 261 | TT Tên tài liệu 1. Văn bản đề nghị kiểm tra, đánh giá  |
| `TT-47-2024-BGTVT` | 62 | 1 | `wide_sparse_table` | 6 | 11 | 0.758 | 0 | 372 | Loại hồ sơ Số lượng hồ sơ tồn Số lượng hồ sơ tiếp nhận Số lượng hồ sơ đã cấp giấy chứng nhận Số lượng hồ sơ không đạt Số lượng giấy chứng nhận cấp lại Ghi chú Do mất Do hỏng Do sai thông tin Lý do khác |
| `TT-47-2024-BGTVT` | 66 | 1 | `too_many_tiny_cells` | 4 | 3 | 0.0 | 0 | 84 | 6 Tính toán liên kết của hệ thống công tác với khung, dầm chính x 7 Tính toán ổn định của xe khi di chuyển lên dốc, xuống dốc x |
| `TT-47-2024-BGTVT` | 72 | 1 | `wide_sparse_table` | 8 | 8 | 0.719 | 0 | 334 | TT Tổng thành, hệ thống Nguồn gốc Nơi sản xuất(2) Số giấy chứng nhận(3) Ghi chú Nhập khẩu Tự sản xuất Mua trong nước(1) |
| `TT-47-2024-BGTVT` | 73 | 1 | `wide_sparse_table` | 4 | 8 | 0.812 | 0 | 164 | 4. Hệ thống điện, đèn chiếu sáng và tín hiệu 4.1 Đèn chiếu sáng phía trước |
| `TT-13-2025-BCA-P1` | 11 | 1 | `too_few_rows` | 1 | 5 | 0.0 | 0 | 14 | Bỏ m ột số cụm từ tại các điểm, khoản thuộc các điều nh ư sau: |
| `TT-13-2025-BCA-P1` | 18 | 1 | `too_few_rows` | 1 | 5 | 0.0 | 0 | 14 | m ột số cụm từ tại các điểm, khoản thuộc các điều nh ư sau: |
| `TT-13-2025-BCA-P1` | 19 | 1 | `sparse_sentence_rows` | 3 | 4 | 0.583 | 0 | 16 | 1. Sửa đổi, bổ sung điểm b khoản 1 Điều 18 như sau: “ b) Gửi thông báo yêu cầu chủ phương tiện, tổ chức, cá nhân có liên quan đến |
| `TT-13-2025-BCA-P1` | 19 | 2 | `sparse_sentence_rows` | 2 | 4 | 0.375 | 0 | 16 | Việc gửi thông báo vi phạm được thực hiện bằng văn bản giấy hoặc bằng phương thức điện tử ( khi đáp ứng điều kiện về cơ sở hạ tầng, kỹ thuật, thông tin). ”. |
| `TT-13-2025-BCA-P1` | 19 | 3 | `too_few_columns` | 2 | 1 | 0.0 | 0 | 8 | 2. Bỏ một số cụm từ tại các điểm, khoản thuộc các điều như sau: a) Bỏ cụm từ “ |
| `TT-13-2025-BCA-P1` | 19 | 4 | `too_few_columns` | 3 | 1 | 0.0 | 0 | 12 | b) Bỏ cụm từ “ c) B |
| `TT-13-2025-BCA-P1` | 23 | 1 | `too_few_rows` | 1 | 2 | 0.0 | 0 | 6 | 1. Sửa đổi, bổ sung điểm b, điểm c khoản 1 Điều 24 như sau: |
| `TT-13-2025-BCA-P1` | 24 | 1 | `sparse_sentence_rows` | 6 | 3 | 0.667 | 0 | 34 | Đồng thời cập nhật thông tin của phương tiện giao thông vi phạm (loại phương tiện; biển số, màu biển số; thời gian, địa điểm vi phạm, hành vi vi phạm; đơn vị |
| `TT-13-2025-BCA-P1` | 24 | 2 | `sparse_sentence_rows` | 3 | 2 | 0.5 | 0 | 12 | “b) Giám đốc Công an cấp tỉnh quyết định huy động lực lượng khác trong Công an nhân dân thuộc quyền quản lý tham gia phối hợp với Cảnh sát giao thông |
| `TT-13-2025-BCA-P1` | 24 | 3 | `sparse_sentence_rows` | 2 | 3 | 0.5 | 0 | 10 | 3. Sửa đổi, bổ sung điểm a khoản 1 Điều 30 nh “ a) Xây dựng kế hoạch tuần tra, kiểm soát trật tự, an toàn giao thông đường bộ |
| `TT-13-2025-BCA-P1` | 24 | 4 | `sparse_sentence_rows` | 5 | 3 | 0.6 | 0 | 20 | 4. Sửa đổi, bổ sung điểm c khoản 2 Điều 30 nh “c) Trường hợp không có lực lượng Cảnh sát giao thông đi cùng thì Công an |
| `TT-13-2025-BCA-P1` | 25 | 1 | `sparse_sentence_rows` | 14 | 2 | 0.5 | 0 | 46 | khiển xe mô tô, xe gắn máy, xe thô sơ có một trong các hành vi vi phạm pháp luật sau đây thì được xử lý theo quy định: không đội mũ bảo hiểm theo quy định; chở |
| `TT-13-2025-BCA-P1` | 25 | 2 | `too_few_rows` | 1 | 5 | 0.0 | 0 | 17 | m ột số cụm từ tại các điểm, khoản thuộc các điều nh ư sau: |
| `TT-13-2025-BCA-P1` | 25 | 3 | `boundary_fragments` | 2 | 5 | 0.4 | 0 | 20 | 6. Bỏ m ột số cụm từ tại các điểm, khoản thuộc các điều nh ư sau: a) Bỏ cụm từ “ |
| `TT-13-2025-BCA-P1` | 26 | 1 | `too_few_rows` | 1 | 6 | 0.167 | 0 | 10 | 7. Bãi bỏ điểm c khoản 1 Điều 25 , đ iểm c khoản 1 Điều 29 . |
| `TT-13-2025-BCA-P1` | 31 | 1 | `wide_sparse_table` | 30 | 17 | 0.961 | 0 | 3044 | SỐ THỨ TỰ NGÀY GiỜ NHẬN TIN BÁO HỌ TÊN, ĐỊA CHỈ, SĐT CỦA NGƯỜI BÁO TIN NỘI DUNG TIN BÁO, DIỄN BIẾN VỤ TNGT HẬU QUẢ THIỆT HẠI Thuộc tuyến, địa bàn Ý KiẾN CỦA LÃNH ĐẠO XỬ LÝ TIN BÁO NGUYÊN NHÂN, KẾT QUẢ ĐiỀU TRA HÌNH THỨC GIẢI QUYẾT SỐ NGƯỜI Phương tiện Ước tính thành tiền |
| `TT-13-2025-BCA-P1` | 49 | 1 | `wide_sparse_table` | 24 | 24 | 1.0 | 0 | 2634 |  |
| `TT-13-2025-BCA-P1` | 50 | 1 | `wide_sparse_table` | 24 | 23 | 1.0 | 0 | 2530 |  |
| `TT-13-2025-BCA-P1` | 80 | 1 | `wide_sparse_table` | 8 | 17 | 0.816 | 0 | 1523 | STT Thời gian tiếp nhận Tổ chức, cá nhân cung cấp hoặc tên phương tiện thông tin đại chúng đăng tải, mạng xã hội Loại thông tin, hình ảnh Đại diện tổ chức, cá nhân ký tên (Trường hợp cung cấp trực tiếp) Cán bộ tiếp nhận (Ký tên) Kết quả xác minh, xử lý Ghi chú Tên hoặc họ và tên Địa chỉ Số biên bản, quyết định xử phạt Họ tên, địa chỉ người vi phạm Loại phương tiện thủy, biển số đăng ký hành chính  |
| `TT-13-2025-BCA-P1` | 81 | 1 | `too_few_rows` | 1 | 2 | 0.0 | 2 | 18 | BỘ CÔNG AN CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM QR Đ ộ c lập - Tự do - Hạnh phúc CODE GIẤY PHÉP LÁI XE Số: (1) Hạng: (2) Ảnh Họ và tên: 2 x 3 cm Sinh ngày: Nhóm máu: Số định danh cá nhân: Đơn vị: .....(3)...., ngày tháng năm .......(4)....... Có giá trị đến: (5) Ngày trúng tuyển: (6) QR CODE |
| `TT-13-2025-BCA-P1` | 81 | 2 | `too_few_columns` | 2 | 1 | 0.0 | 0 | 11 | NHỮNG ĐIỀU CẦN LƯU Ý 1. Cán bộ, chiến sĩ chỉ được điều khiển phương tiện phù hợp với hạng xe được phép điều khiển ghi trong giấy phép lái xe. 2. Luôn mang theo giấy phép lái xe khi điều khiển phương tiện giao thông. 3. Trước khi giấy phép lái xe hết giá trị, cán bộ, chiến sĩ phải đến Cơ quan Cảnh sát giao thông để làm thủ tục đổi giấy phép lái xe. 4. Người có giấy phép lái xe này khi không phục vụ |
| `TT-13-2025-BCA-P1` | 82 | 1 | `wide_sparse_table` | 5 | 9 | 0.733 | 0 | 403 | STT (3) Vị trí (nút) (4) Thời gian (5) Họ tên CBCS (6) Cấp bậc, chức vụ (7) Phương tiện; vũ khí, công cụ hỗ trợ; thiết bị kỹ thuật, nghiệp vụ; biểu mẫu sử dụng (8) Ký hiệu thông tin Ghi chú 1 |
| `TT-13-2025-BCA-P1` | 85 | 1 | `too_few_columns` | 2 | 1 | 0.0 | 0 | 8 | (1)........................... (2)........................... |
| `TT-13-2025-BCA-P1` | 85 | 2 | `sparse_sentence_rows` | 3 | 2 | 0.5 | 0 | 10 | ........................(5)......................... đã sử dụng phương tiện, thiết bị kỹ thuật nghiệp vụ hoặc tiếp nhận kết quả ghi thu được từ phương tiện, thiết bị kỹ thuật |
| `TT-13-2025-BCA-P1` | 85 | 3 | `sparse_sentence_rows` | 9 | 2 | 0.5 | 0 | 32 | Phương tiện (ghi rõ loại phương tiện, biển số, màu biển số):............................... Chủ phương tiện:.....................................; số định danh cá nhân/cơ quan/tổ |
| `TT-13-2025-BCA-P1` | 85 | 4 | `sparse_sentence_rows` | 7 | 2 | 0.5 | 0 | 23 | Biện pháp ngăn chặn được áp dụng (nếu có):....................................................... Yêu cầu chủ phương tiện, tổ chức, cá nhân có liên quan đến hành vi vi phạm |
| `TT-13-2025-BCA-P1` | 86 | 1 | `too_few_columns` | 2 | 1 | 0.0 | 0 | 4 | THỦ TRƯỞNG ĐƠN VỊ (Chữ ký, đóng dấu/chữ ký số) |
| `TT-13-2025-BCA-P1` | 86 | 2 | `too_few_columns` | 3 | 1 | 0.0 | 0 | 11 | - Như trên; - ..... (7)...... |
| `TT-13-2025-BCA-P1` | 86 | 3 | `sparse_sentence_rows` | 10 | 2 | 0.5 | 0 | 40 | Ghi chú (1) Cơ quan chủ quản. |
| `TT-13-2025-BCA-P1` | 87 | 1 | `too_few_columns` | 2 | 1 | 0.0 | 0 | 6 | (1)........................... (2)........................... |
| `TT-13-2025-BCA-P1` | 87 | 2 | `sparse_sentence_rows` | 7 | 2 | 0.5 | 0 | 28 | Ông (bà):......................................................................................................................... Điều khiển phương tiện (ghi rõ loại phương tiện (ô tô hoặc mô tô), biển số, màu biển |
| `TT-13-2025-BCA-P1` | 87 | 3 | `sparse_sentence_rows` | 6 | 2 | 0.5 | 0 | 20 | Số điểm bị trừ (ghi rõ số điểm của giấy phép lái xe ô tô hoặc mô tô):..........................; Số điểm còn lại (ghi rõ điểm của giấy phép lái xe ô tô hoặc mô tô):............................. |
| `TT-13-2025-BCA-P1` | 87 | 4 | `too_few_columns` | 3 | 1 | 0.0 | 0 | 10 | Nơi nhận: - Như trên; |
| `TT-13-2025-BCA-P1` | 87 | 5 | `too_few_columns` | 4 | 1 | 0.0 | 0 | 16 | Ghi chú: (1) Cơ quan chủ quản. |
| `TT-13-2025-BCA-P1` | 88 | 1 | `too_few_columns` | 2 | 1 | 0.0 | 0 | 8 | (1)........................... (2)........................... |
| `TT-13-2025-BCA-P1` | 88 | 2 | `sparse_sentence_rows` | 9 | 2 | 0.5 | 0 | 29 | Phương tiện giao thông (ghi rõ loại phương tiện, biển số, màu biển):........................... Chủ phương tiện:......................................; số định danh cá nhân/cơ quan/tổ chức |
| `TT-13-2025-BCA-P1` | 88 | 3 | `sparse_sentence_rows` | 5 | 2 | 0.5 | 0 | 17 | Ngày...../.../....,...........(2)......... đã gửi thông báo đến chủ phương tiện, tổ chức, cá nhân có liên quan đến hành vi vi phạm đến trụ sở cơ quan Công an để giải quyết vụ việc. |
| `TT-13-2025-BCA-P1` | 88 | 4 | `too_few_columns` | 3 | 1 | 0.0 | 0 | 8 | Nơi nhận: - Như trên; |
| `TT-13-2025-BCA-P1` | 88 | 5 | `too_few_columns` | 2 | 1 | 0.0 | 0 | 6 | THỦ TRƯỞNG ĐƠN VỊ (Chữ ký, đóng dấu/chữ ký số) |
| `TT-13-2025-BCA-P1` | 88 | 6 | `too_few_columns` | 5 | 1 | 0.0 | 0 | 21 | Ghi chú: (1) Cơ quan chủ quản |
| `TT-13-2025-BCA-P1` | 90 | 1 | `wide_sparse_table` | 7 | 17 | 0.664 | 0 | 1346 | Số thứ tự Thời gian tiếp nhận Cá nhân, tổ chức cung cấp hoặc tên phương tiện thông tin đại chúng đăng tải, mạng xã hội Loại thông tin, hình ảnh Đại diện tổ chức, cá nhân ký ghi rõ họ tên; số định danh cá nhân, số căn cước công dân (Trường hợp cung cấp trực tiếp) Cán bộ tiếp nhận (Ký ghi rõ họ tên) Kết quả xác minh, xử lý Ghi chú Tên hoặc họ và tên; số định danh cá nhân, số căn cước công dân Địa ch |
| `TT-13-2025-BCA-P1` | 91 | 1 | `sparse_sentence_rows` | 16 | 18 | 0.896 | 0 | 317 | Tên chủ xe (Owner’s full name): Địa chỉ (Address): Nhãn hiệu (Brand): Số loại(Model code): Loại xe (Type): Màu sơn (Color): Dung tích (Capacity): cm3 ; Công suất (Rated power): kw Số máy (Engine N0): Số khung (Chassis N0): Biển số đăng ký ( 5)..(date), ngày tháng năm (Number Plate) ... (6).... Giá trị đến ngày (Date of expiry): Ghi chú: Ký hiệu trong mẫu: |
| `TT-13-2025-BCA-P1` | 92 | 1 | `sparse_sentence_rows` | 16 | 19 | 0.898 | 0 | 294 | Ghi chú: Ký hiệu trong mẫu: Ở TRUNG ƯƠNG Ở ĐỊA PHƯƠNG |
| `TT-13-2025-BCA-P1` | 93 | 1 | `sparse_sentence_rows` | 12 | 17 | 0.877 | 0 | 287 | Ở TRUNG ƯƠNG Ở ĐỊA PHƯƠNG (1) BỘ CÔNG AN BỘ CÔNG AN |
| `TT-13-2025-BCA-P1` | 94 | 1 | `sparse_sentence_rows` | 14 | 17 | 0.887 | 0 | 286 | Ở TRUNG ƯƠNG Ở ĐỊA PHƯƠNG (1) BỘ CÔNG AN BỘ CÔNG AN |
| `TT-13-2025-BCA-P2` | 2 | 1 | `sparse_sentence_rows` | 15 | 6 | 0.711 | 0 | 290 | Ở TRUNG ƯƠNG Ở ĐỊA PHƯƠNG (1) BỘ CÔNG AN BỘ CÔNG AN |
| `TT-13-2025-BCA-P2` | 2 | 2 | `too_few_columns` | 5 | 1 | 0.0 | 0 | 28 | Mã QR chứa các trường thông tin đăng ký xe cơ bản sau: Biển số xe; màu biển số (nền màu xanh, chữ và số màu trắng được viết tắt là “Xanh”; nền màu trắng, chữ và số màu đen được |
| `TT-13-2025-BCA-P2` | 5 | 1 | `too_few_columns` | 2 | 1 | 0.0 | 0 | 8 | ... (1).... ... (2).... |
| `TT-13-2025-BCA-P2` | 5 | 2 | `sparse_sentence_rows` | 3 | 2 | 0.5 | 0 | 10 | Căn cứ Thông tư số 79/2024/TT-BCA ngày 15/11/2024 của Bộ trưởng Bộ Công an quy định cấp, thu hồi chứng nhận đăng ký xe, biển số xe cơ giới, xe máy |
| `TT-13-2025-BCA-P2` | 6 | 1 | `too_few_columns` | 2 | 1 | 0.0 | 0 | 12 | Ghi chú: (1) Ở Bộ ghi Bộ Công an; ở tỉnh, Tp trực thuộc Trung ương ghi Công an tỉnh, TP; |
| `TT-13-2025-BCA-P2` | 7 | 1 | `too_few_columns` | 2 | 1 | 0.0 | 0 | 8 | ... (1).... ... (2).... |
| `TT-13-2025-BCA-P2` | 7 | 2 | `sparse_sentence_rows` | 3 | 2 | 0.5 | 0 | 12 | - Căn cứ quy định tại điểm..... khoản..... Điều..... Thông tư số 79/2024/TT-BCA ngày 15/11/2024 của Bộ trưởng Bộ Công an quy định về cấp, thu hồi chứng nhận |
| `TT-13-2025-BCA-P2` | 9 | 1 | `too_few_columns` | 2 | 1 | 0.0 | 0 | 9 | Trọng tải:....... kg; Số chỗ ngồi:.......; đứng:......; nằm:......; Năm sản xuất:......... Khối lượng bản thân:............. kg; Khối lượng toàn bộ:............ kg; Khối lượng |
| `TT-13-2025-BCA-P2` | 10 | 1 | `too_few_columns` | 2 | 1 | 0.0 | 0 | 7 | Trọng tải:.................. kg. Số chỗ ngồi:.......... đứng................. nằm:.................... Khối lượng bản thân:... kg; Khối lượng toàn bộ:.. kg; Khối lượng kéo theo:... kg |

## Review rule

1. Open the source PDF at each accepted page and confirm visible row/column structure.
2. If the page is flowing prose or only has decorative rectangles, keep it rejected and do not emit Markdown table syntax.
3. If a rejected candidate is visibly a table, add a fixture before weakening the validator.
