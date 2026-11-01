# Nghiệm thu gộp hai lô100 câu

Gate: `PASS_MERGE100_SOURCE_RELATIVE_AUDIT`.

100 câu được giữ,100 positive +388 negative; max376/384 tokens. Ba câu sửa phạm vi/fact đã rejudge; năm metadata được sửa từ query/fact nguyên vẹn. Không phát hiện duplicate hoàn toàn trong93 cặp triage đã duyệt;20 cặp chồng thành phần vẫn khác chủ thể/điều kiện.

Nguồn/split:488 cặp đầu vào qua audit; không phát hiện overlap Gold283 hoặc validation40. Mọi candidate mới vẫn `train_admitted:false`.

Độ phủ: chỉ6/9 nhóm có câu; các nhóm còn trống: quy tắc đường bộ, xử phạt/điểm, hạ tầng/khai thác đường. Có positive từ13/33 văn bản theo registry; đây không phải phần trăm độ phủ nội dung.

Git provenance CRLF đã được khôi phục từ bytes local khớp manifest và khóa -text. Bản next50-v1 vẫn bị loại khỏi sử dụng.

Trong 280 mục tiêu hiện hành, V72 có66 ID TRAIN và batch này thêm100 ID không trùng ID; nếu cả166 được revalidate/nhận TRAIN thì còn34 chỗ TRAIN, không phải100. Hiện100 câu này chưa được nhận TRAIN. Chưa mở train: còn freeze validation40/test40 và baseline cùng protocol; không dùng validation cũ bão hòa để tuyên bố model mới tốt hơn.
