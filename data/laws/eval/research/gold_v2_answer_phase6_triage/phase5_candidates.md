# Phase 5 graph/validity candidates

Cases: `9`

## gqv2_mh_online_new_vehicle_registration_conditions

- Final reason: complex reasoning or validity case is missing support/context
- Split: `dev`
- Domain: `vehicle_registration`
- Reasoning: `multi_hop`
- Question: Để đăng ký xe, pháp luật yêu cầu đồng thời những căn cứ nào về nguồn gốc xe, quyền sở hữu và nghĩa vụ tài chính?
- Failure buckets: `missing_fact, missing_citation, over_refusal`
- Expected citations: `LAW-TTATGTDB-2024::dieu_39::khoan_1::diem_a::0147, LAW-TTATGTDB-2024::dieu_39::khoan_1::diem_b::0148, LAW-TTATGTDB-2024::dieu_39::khoan_1::diem_c::0149`
- Expected ranks top depth: ``
- Best expected rank: `None`
- Missed expected docs top10: `LAW-TTATGTDB-2024`

## gqv2_new_dev_003_old_license_continues

- Final reason: complex reasoning or validity case is missing support/context
- Split: `dev`
- Domain: `validity_license`
- Reasoning: `single_hop`
- Question: Giấy phép lái xe được cấp trước khi Luật Trật tự, an toàn giao thông đường bộ 2024 có hiệu lực có phải đổi ngay không?
- Failure buckets: `missing_fact, missing_citation, over_refusal`
- Expected citations: `LAW-TTATGTDB-2024::dieu_89::khoan_1::0623`
- Expected ranks top depth: `LAW-TTATGTDB-2024::dieu_89::khoan_1::0623=28`
- Best expected rank: `28`
- Missed expected docs top10: ``

## gqv2_new_dev_012_recovery_test_authorities

- Final reason: complex reasoning or validity case is missing support/context
- Split: `dev`
- Domain: `license_points_recovery`
- Reasoning: `single_hop`
- Question: Cơ quan nào có thẩm quyền kiểm tra kiến thức để phục hồi điểm GPLX?
- Failure buckets: `missing_fact, missing_citation, over_refusal`
- Expected citations: `TT-65-2024-BCA::dieu_4::khoan_1::0010, TT-65-2024-BCA::dieu_4::khoan_2::0011`
- Expected ranks top depth: `TT-65-2024-BCA::dieu_4::khoan_1::0010=24, TT-65-2024-BCA::dieu_4::khoan_2::0011=28`
- Best expected rank: `24`
- Missed expected docs top10: ``

## gqv2_new_dev_013_road_law_effective_date

- Final reason: complex reasoning or validity case is missing support/context
- Split: `dev`
- Domain: `validity_effective_date`
- Reasoning: `single_hop`
- Question: Luật Đường bộ 2024 nhìn chung có hiệu lực từ ngày nào?
- Failure buckets: `missing_fact, missing_citation, over_refusal`
- Expected citations: `LAW-DUONGBO-2024::dieu_85::khoan_1::0749`
- Expected ranks top depth: `LAW-DUONGBO-2024::dieu_85::khoan_1::0749=15`
- Best expected rank: `15`
- Missed expected docs top10: ``

## gqv2_new_dev_027_self_drive_rental_and_road_eligibility

- Final reason: complex reasoning or validity case is missing support/context
- Split: `dev`
- Domain: `driver_license`
- Reasoning: `multi_hop`
- Question: Khi doanh nghiệp giao ô tô tự lái cho khách, điều kiện GPLX nào vừa ràng buộc bên cho thuê vừa bảo đảm khách đủ điều kiện lái xe tham gia giao thông?
- Failure buckets: `missing_fact, missing_citation, over_refusal`
- Expected citations: `LAW-DUONGBO-2024::dieu_78::khoan_2::diem_a::0708, LAW-TTATGTDB-2024::dieu_56::khoan_1::diem_a::0313`
- Expected ranks top depth: ``
- Best expected rank: `None`
- Missed expected docs top10: ``

## gqv2_val_042_license_expired_or_withdrawn

- Final reason: complex reasoning or validity case is missing support/context
- Split: `validation`
- Domain: `validity_license`
- Reasoning: `multi_hop`
- Question: Giấy phép lái xe hết hạn hoặc bị thu hồi còn hiệu lực không, và người lái xe tham gia giao thông có được dùng một trong các giấy phép đó chỉ vì vẫn còn điểm không?
- Failure buckets: `missing_fact, missing_citation, over_refusal`
- Expected citations: `LAW-TTATGTDB-2024::dieu_57::khoan_7::diem_a::0351, LAW-TTATGTDB-2024::dieu_57::khoan_7::diem_b::0352, LAW-TTATGTDB-2024::dieu_56::khoan_1::diem_a::0313`
- Expected ranks top depth: `LAW-TTATGTDB-2024::dieu_56::khoan_1::diem_a::0313=22, LAW-TTATGTDB-2024::dieu_57::khoan_7::diem_a::0351=37, LAW-TTATGTDB-2024::dieu_57::khoan_7::diem_b::0352=45`
- Best expected rank: `22`
- Missed expected docs top10: ``

## gqv2_val_046_delayed_traffic_rule

- Final reason: complex reasoning or validity case is missing support/context
- Split: `validation`
- Domain: `traffic_rules`
- Reasoning: `temporal`
- Question: Tại ngày 01/06/2025, có thể viện dẫn khoản 3 Điều 10 Luật Trật tự, an toàn giao thông đường bộ 2024 như một quy định đã có hiệu lực hay chưa?
- Failure buckets: `missing_fact, missing_citation, over_refusal`
- Expected citations: `LAW-TTATGTDB-2024::dieu_88::khoan_1::0618, LAW-TTATGTDB-2024::dieu_88::khoan_2::0619`
- Expected ranks top depth: `LAW-TTATGTDB-2024::dieu_88::khoan_1::0618=19, LAW-TTATGTDB-2024::dieu_88::khoan_2::0619=48`
- Best expected rank: `19`
- Missed expected docs top10: ``

## gqv2_slot_052

- Final reason: complex reasoning or validity case is missing support/context
- Split: `test`
- Domain: `validity_effective_date`
- Reasoning: `temporal`
- Question: Nghị định 165/2024/NĐ-CP về hoạt động đường bộ bắt đầu có hiệu lực từ ngày nào; có thể áp dụng nghị định này cho một quyết định ban hành ngày 20/12/2024 như văn bản đã có hiệu lực hay không?
- Failure buckets: `missing_fact, missing_citation, over_refusal`
- Expected citations: `ND-165-2024::dieu_68::khoan_1::0631`
- Expected ranks top depth: `ND-165-2024::dieu_68::khoan_1::0631=28`
- Best expected rank: `28`
- Missed expected docs top10: ``

## gqv2_slot_073

- Final reason: complex reasoning or validity case is missing support/context
- Split: `test`
- Domain: `validity_transition`
- Reasoning: `adversarial`
- Question: Mọi biển 5 số đăng ký trước năm 2025 đều tự động trở thành biển số định danh của chủ xe, đúng không?
- Failure buckets: `missing_fact, missing_citation, over_refusal`
- Expected citations: `TT-79-2024-BCA::dieu_39::khoan_1::0318`
- Expected ranks top depth: `TT-79-2024-BCA::dieu_39::khoan_1::0318=34`
- Best expected rank: `34`
- Missed expected docs top10: ``

