# Reconciliation V72 + merged100

Kết quả: `PENDING_NOT_TRAIN_READY`. Có 66 quyết định TRAIN hiện hành trong V72 và 100 câu source-relative candidate không trùng ID; đây là 166 ID trước tái xác nhận, không phải 166 câu đã được nhận TRAIN.

V72 còn 2 mapping cần sửa fact và 2 gap trong bounded ledger. Với merged100, ledger 613-unit chỉ được dùng làm crosswalk: chunk/quote trùng là dấu nối để rà, không tự chứng minh fact mapping. Chi tiết từng ID nằm trong JSONL, không chép lại nội dung protected.

Validation40 qua preflight nguồn, nhưng baseline conditional nDCG@10 là 0.9815465; ngưỡng đã khóa +0.02 đòi 1.0015465, cao hơn tối đa 1.0. Vì vậy chưa có headroom cho chọn model. Không tìm thấy artifact độc lập tên `independent-test40` trong thư mục reports; chỉ kiểm tên đường dẫn. Không mở câu hỏi Gold/test.

Không nhận thêm câu nào vào TRAIN. Việc kế tiếp là lập revision mapping có nguồn cho các gap, thiết kế validation40 khó hơn và test40 độc lập theo source group, rồi mới tái xét quota TRAIN 200.
