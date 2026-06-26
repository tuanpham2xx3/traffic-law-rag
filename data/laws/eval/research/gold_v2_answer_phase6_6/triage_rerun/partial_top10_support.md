# Partial top-10 support candidates

Cases: `11`

## gqv2_mh_license_points_auto_restore_12_months

- Final reason: only partial expected support is in top-k; context packing or support expansion is needed
- Split: `dev`
- Domain: `license_points_recovery`
- Reasoning: `multi_hop`
- Question: Nếu GPLX chưa bị trừ hết điểm và 12 tháng không bị trừ thêm thì điểm được xử lý thế nào?
- Failure buckets: `missing_citation`
- Expected citations: `LAW-TTATGTDB-2024::dieu_58::khoan_1::0359, LAW-TTATGTDB-2024::dieu_58::khoan_2::0360`
- Expected ranks top depth: `LAW-TTATGTDB-2024::dieu_58::khoan_2::0360=1`
- Best expected rank: `1`
- Missed expected docs top10: ``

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

## gqv2_mh_tt79_transition_special_machinery_registration

- Final reason: only partial expected support is in top-k; context packing or support expansion is needed
- Split: `dev`
- Domain: `validity_transition`
- Reasoning: `multi_hop`
- Question: Luật Trật tự, an toàn giao thông đường bộ 2024 xử lý chuyển tiếp khác nhau thế nào đối với giấy đăng ký, biển số xe máy chuyên dùng đã cấp và việc đấu giá biển số ô tô đã thực hiện trước ngày Luật có hiệu lực?
- Failure buckets: `missing_fact, missing_citation`
- Expected citations: `LAW-TTATGTDB-2024::dieu_89::khoan_5::0649, LAW-TTATGTDB-2024::dieu_89::khoan_7::0651`
- Expected ranks top depth: `LAW-TTATGTDB-2024::dieu_89::khoan_5::0649=13, LAW-TTATGTDB-2024::dieu_89::khoan_7::0651=1`
- Best expected rank: `1`
- Missed expected docs top10: ``

## gqv2_new_dev_017_old_road_law_expiry

- Final reason: only partial expected support is in top-k; context packing or support expansion is needed
- Split: `dev`
- Domain: `validity_repeal`
- Reasoning: `single_hop`
- Question: Luật Giao thông đường bộ 2008 hết hiệu lực khi nào theo Luật Đường bộ 2024, và có ngoại lệ không?
- Failure buckets: `missing_citation`
- Expected citations: `LAW-DUONGBO-2024::dieu_85::khoan_1::0749, LAW-DUONGBO-2024::dieu_85::khoan_3::0751`
- Expected ranks top depth: `LAW-DUONGBO-2024::dieu_85::khoan_3::0751=2`
- Best expected rank: `2`
- Missed expected docs top10: ``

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

## gqv2_val_035_online_registration_vehicle_check

- Final reason: only partial expected support is in top-k; context packing or support expansion is needed
- Split: `validation`
- Domain: `vehicle_registration`
- Reasoning: `multi_hop`
- Question: Quy tắc chung khi cấp mới đăng ký xe là phải đưa xe đến kiểm tra, vậy công dân Việt Nam đăng ký trực tuyến toàn trình cho xe sản xuất, lắp ráp hoặc nhập khẩu có ngoại lệ gì và khi nhận kết quả phải nộp gì?
- Failure buckets: `missing_fact, missing_citation`
- Expected citations: `TT-79-2024-BCA::dieu_6::khoan_2::0041, TT-79-2024-BCA::dieu_6::khoan_3::0042`
- Expected ranks top depth: `TT-79-2024-BCA::dieu_6::khoan_3::0042=1`
- Best expected rank: `1`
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

## gqv2_val_039_effective_dates_law_exception

- Final reason: only partial expected support is in top-k; context packing or support expansion is needed
- Split: `validation`
- Domain: `validity_effective_date`
- Reasoning: `multi_hop`
- Question: Luật Trật tự, an toàn giao thông đường bộ 2024 có hiệu lực chung từ ngày nào, và quy định tại khoản 3 Điều 10 có cùng ngày hiệu lực không?
- Failure buckets: `missing_fact, missing_citation`
- Expected citations: `LAW-TTATGTDB-2024::dieu_88::khoan_1::0618, LAW-TTATGTDB-2024::dieu_88::khoan_2::0619`
- Expected ranks top depth: `LAW-TTATGTDB-2024::dieu_88::khoan_1::0618=13, LAW-TTATGTDB-2024::dieu_88::khoan_2::0619=8`
- Best expected rank: `8`
- Missed expected docs top10: ``

## gqv2_val_040_rental_driver_license_requirements

- Final reason: only partial expected support is in top-k; context packing or support expansion is needed
- Split: `validation`
- Domain: `driver_license`
- Reasoning: `multi_hop`
- Question: Với giấy phép lái xe tích hợp cả phần không thời hạn cho mô tô và phần có thời hạn cho ô tô, điểm bị trừ vào phần nào khi vi phạm bằng từng loại xe, và có trừ điểm khi phần giấy phép đó đang bị tước quyền sử dụng không?
- Failure buckets: `missing_fact, missing_citation`
- Expected citations: `ND-168-2024::dieu_50::khoan_2::diem_d::0935, ND-168-2024::dieu_50::khoan_2::diem_dd::0936`
- Expected ranks top depth: `ND-168-2024::dieu_50::khoan_2::diem_d::0935=2, ND-168-2024::dieu_50::khoan_2::diem_dd::0936=14`
- Best expected rank: `2`
- Missed expected docs top10: ``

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

