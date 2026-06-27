# Partial top-10 support candidates

Cases: `5`

## gqv2_mh_motorbike_emission_over_5_years

- Final reason: only partial expected support is in top-k; context packing or support expansion is needed
- Split: `dev`
- Domain: `inspection`
- Reasoning: `multi_hop`
- Question: Vì sao xe mô tô, xe gắn máy không kiểm định toàn bộ an toàn kỹ thuật như ô tô, và chứng nhận kiểm định khí thải được cấp dưới dạng nào?
- Failure buckets: `missing_fact, missing_citation`
- Expected citations: `LAW-TTATGTDB-2024::dieu_42::khoan_2::0191, TT-47-2024-BGTVT::dieu_27::khoan_3::diem_a::0229, TT-47-2024-BGTVT::dieu_27::khoan_3::diem_b::0230`
- Expected ranks top depth: `LAW-TTATGTDB-2024::dieu_42::khoan_2::0191=19, TT-47-2024-BGTVT::dieu_27::khoan_3::diem_a::0229=6, TT-47-2024-BGTVT::dieu_27::khoan_3::diem_b::0230=5`
- Best expected rank: `5`
- Missed expected docs top10: `LAW-TTATGTDB-2024`

## gqv2_val_034_old_b1_transition_exchange

- Final reason: only partial expected support is in top-k; context packing or support expansion is needed
- Split: `validation`
- Domain: `validity_transition`
- Reasoning: `multi_hop`
- Question: GPLX hạng C cấp trước khi Luật Trật tự, an toàn giao thông đường bộ 2024 có hiệu lực được dùng cho những xe nào nếu chưa đổi; khi người có giấy phép yêu cầu đổi hoặc cấp lại thì giấy phép và chứng chỉ được xử lý ra sao?
- Failure buckets: `missing_fact, missing_citation`
- Expected citations: `LAW-TTATGTDB-2024::dieu_89::khoan_2::diem_h::0631, LAW-TTATGTDB-2024::dieu_89::khoan_3::diem_g::0641`
- Expected ranks top depth: `LAW-TTATGTDB-2024::dieu_89::khoan_2::diem_h::0631=16, LAW-TTATGTDB-2024::dieu_89::khoan_3::diem_g::0641=4`
- Best expected rank: `4`
- Missed expected docs top10: ``

## gqv2_val_037_alcohol_car_penalty_levels

- Final reason: only partial expected support is in top-k; context packing or support expansion is needed
- Split: `validation`
- Domain: `sanctions`
- Reasoning: `multi_hop`
- Question: Luật có cấm lái xe khi chỉ phát hiện nồng độ cồn nhưng chưa vượt 50 mg/100 ml máu không, và với người lái ô tô thì mức phạt tiền ở ngưỡng thấp này khác ngưỡng vượt 80 mg/100 ml máu thế nào?
- Failure buckets: `missing_fact, missing_citation`
- Expected citations: `LAW-TTATGTDB-2024::dieu_9::khoan_2::0069, ND-168-2024::dieu_6::khoan_6::diem_c::0105, ND-168-2024::dieu_6::khoan_11::diem_a::0115`
- Expected ranks top depth: `LAW-TTATGTDB-2024::dieu_9::khoan_2::0069=18, ND-168-2024::dieu_6::khoan_11::diem_a::0115=7, ND-168-2024::dieu_6::khoan_6::diem_c::0105=1`
- Best expected rank: `1`
- Missed expected docs top10: `LAW-TTATGTDB-2024`

## gqv2_val_045_clean_vehicle_inspection_transition

- Final reason: only partial expected support is in top-k; context packing or support expansion is needed
- Split: `validation`
- Domain: `inspection`
- Reasoning: `temporal`
- Question: Tem kiểm định của xe sử dụng năng lượng sạch được cấp trước 01/01/2025 có mất giá trị ngay khi Thông tư 47/2024 có hiệu lực không?
- Failure buckets: `missing_fact, missing_citation`
- Expected citations: `TT-47-2024-BGTVT::dieu_34::0263, TT-47-2024-BGTVT::dieu_35::khoan_1::diem_a::0265`
- Expected ranks top depth: `TT-47-2024-BGTVT::dieu_34::0263=1, TT-47-2024-BGTVT::dieu_35::khoan_1::diem_a::0265=20`
- Best expected rank: `1`
- Missed expected docs top10: ``

## gqv2_val_047_old_training_transition

- Final reason: only partial expected support is in top-k; context packing or support expansion is needed
- Split: `validation`
- Domain: `validity_transition`
- Reasoning: `temporal`
- Question: Người đã được đào tạo lái xe trước 01/01/2025 nhưng đến ngày Luật mới có hiệu lực vẫn chưa sát hạch thì phải học lại từ đầu theo hạng mới hay được xử lý chuyển tiếp thế nào?
- Failure buckets: `missing_fact, missing_citation`
- Expected citations: `LAW-TTATGTDB-2024::dieu_88::khoan_1::0618, LAW-TTATGTDB-2024::dieu_89::khoan_4::0648`
- Expected ranks top depth: `LAW-TTATGTDB-2024::dieu_89::khoan_4::0648=1`
- Best expected rank: `1`
- Missed expected docs top10: ``

