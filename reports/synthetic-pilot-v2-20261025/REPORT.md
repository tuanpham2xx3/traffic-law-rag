# Kết quả pilot v2

Đối soát sau chạy: 17/17 regression test PASS. Đã rà tay 4 cặp gần nhau liên quan 6 câu, gom thành 2 nhóm intent; xem neighbor-adjudication.json. Các nhóm này phải nằm cùng split. Đặc biệt nhóm thành phần phí có khác biệt theo phiên bản nguồn, không được trộn đáp án hay tự sinh negative từ sự khác biệt đó.

PASS dưới đây chỉ áp dụng checkpoint của pilot sinh/lọc, không phải benchmark độ chính xác chatbot, chứng nhận pháp lý hay cho phép train. Kết quả được cải thiện bằng thay 9 mẫu có vấn đề trong bộ nhỏ; không dùng con số 38/38 để suy ra chất lượng khi sinh hàng nghìn câu.

Điều kiện kết thúc: PASS.
Chất lượng tự động: 38/38; đã sửa/thay: 9; giữ: 29.
Gold đã đối chiếu: 458 câu từ 70 file; 9 ô trùng family điều luật; 0 câu trùng chuẩn hóa; 0 câu có hàng xóm lexical >=0.55.
Train admitted: 0. Không được xem chất lượng tự động là độ chính xác pháp lý đã được chuyên gia xác nhận.

## Phân bổ nghiệp vụ

| Chủ đề | Đặt trước | Đạt |
|---|---:|---:|
| fees | 8 | 8 |
| road_infrastructure | 6 | 6 |
| traffic_rules | 4 | 4 |
| inspection | 6 | 6 |
| sanctions | 4 | 4 |
| license_points | 4 | 4 |
| registration | 6 | 6 |

## Còn thiếu và hành động đã khóa

Sau pilot, xây split train/validation/test theo family/intent trước khi sinh bộ lớn. Các ô trùng family Gold chỉ dùng regression, hoặc loại khỏi train nếu giữ Gold đó làm benchmark. Không cần người dùng duyệt lỗi cơ học.
Bổ sung screen embedding/ngữ nghĩa, kiểm tra bằng retriever production và hard-negative labels trước khi cho phép train.
Ô chưa đạt sau budget vòng: []. Chi tiết từng ô và lịch sử trong results.json và review.html.
Phân bổ theo văn bản không làm các chủ đề có số lượng bằng nhau. fees/registration có nhiều văn bản nên nhiều ô. Ma trận bộ train lớn phải cân bằng theo nghiệp vụ và câu người dùng thật.
Lệnh: py -m tools.data.improve_synthetic_pilot. Chỉ gọi 9router local, model ag/gemini-3.8-flash-high. Không thay production/corpus/Gold.
