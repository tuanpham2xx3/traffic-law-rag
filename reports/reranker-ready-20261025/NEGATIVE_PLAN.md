# Kiểm chứng negative và preflight evaluation — 2026-10-25

Phạm vi được yêu cầu: hoàn thiện dữ liệu trước Colab, không tự train/deploy. Tiếp nối PLAN.md.

1. Khóa 500 positive và manifest source group. Lấy negative từ các source train đã được lọc phạm vi đường bộ, không dùng source validation/test/Gold làm training negative. Render passage bằng hàm runtime và giới hạn 384 pair tokens; không dùng quote sau vùng token model thấy để dán nhãn.
2. Mỗi query chọn 2 candidate hard theo TF-IDF local và 1 candidate easy khác topic, đều là văn bản gốc; không sửa tiền/đối tượng trong luật để tạo giả negative. TF-IDF chỉ mining, không giả là truy hồi production.
3. Judge từng query–candidate: required facts được hỗ trợ, mức support none/partial/full/uncertain, có cần nguồn ngoài không, lý do. Chỉ nhận label=0 nếu support=none, supported_fact_indices=[], uncertain=false, needs_external_context=false và có reason. Partial/full/uncertain không nhận label 0; full có thể là positive mới nhưng không tự nhập positive vì chưa kiểm positive visibility riêng.
4. Tối thiểu 2 negative kiểm chứng/query để qua gate local draft. Đích lý tưởng 4–6/câu chưa làm trong nhánh này; không bịa nhãn để đạt. Response raw/cache, prompt hash, packet hash, passage, query, label verdict phải lưu.
5. Budget theo plan trước: tối đa 180 request cho refill/negative; refill đã dùng 44, tối đa 136 request còn lại. Batch 12 cặp, tối đa 3 worker. Chỉ retry/bổ sung trong phần budget còn lại. Không tăng quota provider để che lỗi.
6. Audit group splits/nguồn/số fact/candidate evidence/label/duplicate, mọi query có số negative thực. Nếu thiếu >=2 negative, xuất danh sách; STOP_NOT_MET, không admission train.
7. Kiểm dung lượng validation/test từ nhóm dành riêng, loại domain sai, boilerplate và nguồn trùng. Target 200 mỗi split là mục tiêu dự kiến, không tự nhận đủ chỉ vì sinh được paraphrase. Khóa pool/coverage trước khi gọi sinh; nếu dung lượng không đủ thì ghi capacity gap, không chiếm nguồn train hoặc Gold cũ.

PASS local draft chỉ khi đủ 500 query x2 negative và integrity pass. Train-ready vẫn khóa nếu chưa có validation/test độc lập mới và live input contract. STOP_NOT_MET khi budget hết, 3 provider failures liên tiếp, capacity không đủ hoặc labels còn thiếu. Các lỗi code thường lệ sửa regression rồi tiếp tục.

Lệnh/artifact và gate thực tế cập nhật tại NEGATIVE_REPORT.md, negative-summary.json và eval-capacity.json. Không gọi classifier same-model là chuyên gia độc lập, không tuyên bố nhãn đúng 100%.
