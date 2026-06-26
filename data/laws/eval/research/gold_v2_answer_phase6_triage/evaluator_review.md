# Gold/evaluator review candidates

Cases: `7`

## gqv2_ret_tt79_online_new_vehicle_registration

- Final reason: forbidden-only failure; likely token-overlap or negation review
- Split: `dev`
- Domain: `vehicle_registration`
- Reasoning: `single_hop`
- Question: Công dân Việt Nam làm thủ tục cấp mới đăng ký, biển số cho xe sản xuất, lắp ráp hoặc xe nhập khẩu bằng dịch vụ công trực tuyến toàn trình có phải đưa xe đến kiểm tra không, và cần đáp ứng điều kiện gì?
- Failure buckets: `forbidden_claim`
- Expected citations: `TT-79-2024-BCA::dieu_6::khoan_3::0042`
- Expected ranks top depth: `TT-79-2024-BCA::dieu_6::khoan_3::0042=1`
- Best expected rank: `1`
- Missed expected docs top10: ``

## gqv2_rag_tt79_online_registration_no_vehicle_check

- Final reason: forbidden-only failure; likely token-overlap or negation review
- Split: `dev`
- Domain: `vehicle_registration`
- Reasoning: `single_hop`
- Question: Khi công dân Việt Nam đăng ký xe mới trực tuyến toàn trình, lúc nhận kết quả phải nộp giấy tờ chất lượng nào cho xe sản xuất lắp ráp và xe nhập khẩu; nếu không có bản giấy thì xử lý ra sao?
- Failure buckets: `forbidden_claim`
- Expected citations: `TT-79-2024-BCA::dieu_6::khoan_3::0042`
- Expected ranks top depth: `TT-79-2024-BCA::dieu_6::khoan_3::0042=1`
- Best expected rank: `1`
- Missed expected docs top10: ``

## gqv2_rag_tt65_car_restore_points

- Final reason: forbidden-only failure; likely token-overlap or negation review
- Split: `dev`
- Domain: `license_points_recovery`
- Reasoning: `single_hop`
- Question: GPLX ô tô bị trừ hết điểm: nếu người dự kiểm tra đạt lý thuyết nhưng không đạt phần mô phỏng thì kết quả lý thuyết có được bảo lưu không, và bao lâu?
- Failure buckets: `forbidden_claim`
- Expected citations: `TT-65-2024-BCA::dieu_6::khoan_5::diem_b::0030`
- Expected ranks top depth: `TT-65-2024-BCA::dieu_6::khoan_5::diem_b::0030=1`
- Best expected rank: `1`
- Missed expected docs top10: ``

## gqv2_new_dev_004_tt79_repeals_tt28_article2

- Final reason: forbidden-only failure; likely token-overlap or negation review
- Split: `dev`
- Domain: `validity_repeal`
- Reasoning: `single_hop`
- Question: Thông tư 79/2024/TT-BCA có bãi bỏ Điều 2 Thông tư 28/2024/TT-BCA không?
- Failure buckets: `forbidden_claim`
- Expected citations: `TT-79-2024-BCA::dieu_38::khoan_2::diem_b::0316`
- Expected ranks top depth: `TT-79-2024-BCA::dieu_38::khoan_2::diem_b::0316=1`
- Best expected rank: `1`
- Missed expected docs top10: ``

## gqv2_slot_051

- Final reason: forbidden-only failure; likely token-overlap or negation review
- Split: `test`
- Domain: `license_points_recovery`
- Reasoning: `temporal`
- Question: Người dự kiểm tra phục hồi điểm GPLX hạng A hoặc B1 có bao nhiêu phút làm bài lý thuyết, phải đạt ít nhất bao nhiêu điểm và trường hợp nào vẫn bị coi là không đạt dù đủ tổng điểm?
- Failure buckets: `forbidden_claim`
- Expected citations: `TT-65-2024-BCA::dieu_6::khoan_3::diem_b::0023`
- Expected ranks top depth: `TT-65-2024-BCA::dieu_6::khoan_3::diem_b::0023=1`
- Best expected rank: `1`
- Missed expected docs top10: ``

## gqv2_slot_069

- Final reason: forbidden-only failure; likely token-overlap or negation review
- Split: `test`
- Domain: `validity_repeal`
- Reasoning: `adversarial`
- Question: Điểm b khoản 8 Điều 52 Nghị định 168/2024/NĐ-CP bãi bỏ toàn bộ Điều 4 Nghị định 100/2019/NĐ-CP, đúng không?
- Failure buckets: `forbidden_claim`
- Expected citations: `ND-168-2024::dieu_52::khoan_8::diem_b::0965`
- Expected ranks top depth: `ND-168-2024::dieu_52::khoan_8::diem_b::0965=2`
- Best expected rank: `2`
- Missed expected docs top10: ``

## gqv2_slot_070

- Final reason: forbidden-only failure; likely token-overlap or negation review
- Split: `test`
- Domain: `validity_replacement`
- Reasoning: `adversarial`
- Question: GPLX hạng A3 cấp trước ngày Luật mới có hiệu lực khi đổi hoặc cấp lại sẽ chuyển sang hạng A, đúng không?
- Failure buckets: `forbidden_claim`
- Expected citations: `LAW-TTATGTDB-2024::dieu_89::khoan_3::diem_c::0637`
- Expected ranks top depth: `LAW-TTATGTDB-2024::dieu_89::khoan_3::diem_c::0637=1`
- Best expected rank: `1`
- Missed expected docs top10: ``

