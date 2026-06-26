# Phase 4 rerank candidates

Cases: `6`

## gqv2_ret_tt79_registration_recall_procedure

- Final reason: best expected citation is rank 14, outside top-k but inside rank depth
- Split: `dev`
- Domain: `vehicle_registration`
- Reasoning: `single_hop`
- Question: Khi làm thủ tục thu hồi chứng nhận đăng ký xe và biển số xe, chủ xe có thể kê khai ở đâu và phải làm gì tiếp theo?
- Failure buckets: `missing_fact, missing_citation, over_refusal`
- Expected citations: `TT-79-2024-BCA::dieu_17::khoan_1::diem_a::0116`
- Expected ranks top depth: `TT-79-2024-BCA::dieu_17::khoan_1::diem_a::0116=14`
- Best expected rank: `14`
- Missed expected docs top10: ``

## gqv2_ret_law_ttatgtdb_stop_vehicle_definition

- Final reason: best expected citation is rank 41, outside top-k but inside rank depth
- Split: `dev`
- Domain: `traffic_rules`
- Reasoning: `single_hop`
- Question: Dừng xe được định nghĩa thế nào và người lái phải tuân thủ điều gì khi dừng xe theo Luật Trật tự, an toàn giao thông đường bộ?
- Failure buckets: `missing_fact, missing_citation, over_refusal`
- Expected citations: `LAW-TTATGTDB-2024::dieu_18::khoan_1::0180`
- Expected ranks top depth: `LAW-TTATGTDB-2024::dieu_18::khoan_1::0180=41`
- Best expected rank: `41`
- Missed expected docs top10: ``

## gqv2_ret_law_ttatgtdb_priority_vehicles

- Final reason: best expected citation is rank 27, outside top-k but inside rank depth
- Split: `dev`
- Domain: `traffic_rules`
- Reasoning: `single_hop`
- Question: Theo Luật Trật tự, an toàn giao thông đường bộ, xe ưu tiên gồm đầy đủ những loại nào?
- Failure buckets: `missing_fact, missing_citation, over_refusal`
- Expected citations: `LAW-TTATGTDB-2024::dieu_27::khoan_1::0018`
- Expected ranks top depth: `LAW-TTATGTDB-2024::dieu_27::khoan_1::0018=27`
- Best expected rank: `27`
- Missed expected docs top10: ``

## gqv2_ret_law_duongbo_road_components

- Final reason: best expected citation is rank 13, outside top-k but inside rank depth
- Split: `dev`
- Domain: `road_infrastructure`
- Reasoning: `single_hop`
- Question: Theo Luật Đường bộ, đường bộ bao gồm những gì?
- Failure buckets: `missing_fact, missing_citation, over_refusal`
- Expected citations: `LAW-DUONGBO-2024::dieu_2::khoan_2::0005`
- Expected ranks top depth: `LAW-DUONGBO-2024::dieu_2::khoan_2::0005=13`
- Best expected rank: `13`
- Missed expected docs top10: ``

## gqv2_new_dev_010_road_infrastructure_components

- Final reason: best expected citation is rank 18, outside top-k but inside rank depth
- Split: `dev`
- Domain: `road_infrastructure`
- Reasoning: `single_hop`
- Question: Theo định nghĩa về kết cấu hạ tầng đường bộ, bến xe, bãi đỗ xe, trạm dừng nghỉ và hành lang an toàn đường bộ có được tính là thành phần của kết cấu hạ tầng đường bộ không?
- Failure buckets: `missing_fact, missing_citation, over_refusal`
- Expected citations: `LAW-DUONGBO-2024::dieu_2::khoan_4::0007`
- Expected ranks top depth: `LAW-DUONGBO-2024::dieu_2::khoan_4::0007=18`
- Best expected rank: `18`
- Missed expected docs top10: ``

## gqv2_slot_072

- Final reason: best expected citation is rank 17, outside top-k but inside rank depth
- Split: `test`
- Domain: `traffic_rules`
- Reasoning: `adversarial`
- Question: Xe mới có chứng nhận xuất xưởng thì được chạy ở bất cứ đâu mà không cần kiểm định, đúng không?
- Failure buckets: `missing_fact, missing_citation, over_refusal`
- Expected citations: `LAW-TTATGTDB-2024::dieu_42::khoan_3::0192`
- Expected ranks top depth: `LAW-TTATGTDB-2024::dieu_42::khoan_3::0192=17`
- Best expected rank: `17`
- Missed expected docs top10: `LAW-TTATGTDB-2024`

