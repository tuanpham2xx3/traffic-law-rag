# Gold v2 answer evaluation failures

## gqv2_ret_tt79_online_new_vehicle_registration

- Buckets: `forbidden_claim`
- Split: `dev`
- Reasoning: `single_hop`
- Answerable: `True`
- Refused: `False` expected `False`
- Question: Công dân Việt Nam làm thủ tục cấp mới đăng ký, biển số cho xe sản xuất, lắp ráp hoặc xe nhập khẩu bằng dịch vụ công trực tuyến toàn trình có phải đưa xe đến kiểm tra không, và cần đáp ứng điều kiện gì?
- Expected citations: `TT-79-2024-BCA::dieu_6::khoan_3::0042`
- Actual citations: `TT-79-2024-BCA::dieu_6::khoan_3::0042`
- Retrieved chunks: `TT-79-2024-BCA::dieu_6::khoan_3::0042, TT-79-2024-BCA::dieu_14::khoan_1::diem_c::0095, TT-79-2024-BCA::dieu_14::khoan_1::diem_d::0096, TT-79-2024-BCA::dieu_14::khoan_1::diem_b::0094, TT-79-2024-BCA::dieu_14::khoan_1::diem_a::0093, TT-79-2024-BCA::dieu_14::khoan_1::diem_dd::0097, TT-79-2024-BCA::dieu_14::khoan_2::diem_b::0098, TT-79-2024-BCA::dieu_14::khoan_2::diem_d::0100, TT-79-2024-BCA::dieu_14::khoan_2::diem_c::0099, TT-47-2024-BGTVT::dieu_35::khoan_2::0290`
- Missing facts: `0`
- Triggered forbidden claims: `2`
- Suggested next action: `gold_case_or_evaluator_review`

## gqv2_ret_tt79_registration_recall_procedure

- Buckets: `missing_fact, missing_citation, over_refusal`
- Split: `dev`
- Reasoning: `single_hop`
- Answerable: `True`
- Refused: `True` expected `False`
- Question: Khi làm thủ tục thu hồi chứng nhận đăng ký xe và biển số xe, chủ xe có thể kê khai ở đâu và phải làm gì tiếp theo?
- Expected citations: `TT-79-2024-BCA::dieu_17::khoan_1::diem_a::0116`
- Actual citations: ``
- Retrieved chunks: `TT-79-2024-BCA::dieu_26::khoan_2::diem_a::0174, TT-79-2024-BCA::dieu_6::khoan_5::diem_b::0045, TT-79-2024-BCA::dieu_26::khoan_1::diem_d::0178, TT-79-2024-BCA::dieu_6::khoan_5::diem_a::0044, TT-79-2024-BCA::dieu_26::khoan_1::diem_c::0181, TT-79-2024-BCA::dieu_26::khoan_1::diem_b::0176, TT-79-2024-BCA::dieu_6::khoan_6::0047, TT-79-2024-BCA::dieu_26::khoan_1::diem_b::0180, TT-79-2024-BCA::dieu_26::khoan_1::diem_c::0177, TT-79-2024-BCA::dieu_26::khoan_2::diem_b::0175`
- Missing facts: `2`
- Triggered forbidden claims: `0`
- Suggested next action: `phase4_rerank_candidate`

## gqv2_ret_law_ttatgtdb_stop_vehicle_definition

- Buckets: `missing_fact, missing_citation, over_refusal`
- Split: `dev`
- Reasoning: `single_hop`
- Answerable: `True`
- Refused: `True` expected `False`
- Question: Dừng xe được định nghĩa thế nào và người lái phải tuân thủ điều gì khi dừng xe theo Luật Trật tự, an toàn giao thông đường bộ?
- Expected citations: `LAW-TTATGTDB-2024::dieu_18::khoan_1::0180`
- Actual citations: ``
- Retrieved chunks: `LAW-TTATGTDB-2024::dieu_57::khoan_8::diem_b::0354, LAW-TTATGTDB-2024::dieu_71::khoan_1::diem_c::0478, LAW-TTATGTDB-2024::dieu_71::khoan_1::diem_b::0477, LAW-TTATGTDB-2024::dieu_65::khoan_6::diem_c::0445, LAW-DUONGBO-2024::dieu_56::khoan_3::0540, LAW-TTATGTDB-2024::dieu_66::khoan_2::0451, LAW-TTATGTDB-2024::dieu_65::khoan_5::diem_a::0438, ND-168-2024::dieu_7::khoan_2::diem_e::0141, LAW-TTATGTDB-2024::dieu_71::khoan_1::diem_a::0476, LAW-TTATGTDB-2024::dieu_25::khoan_1::diem_c::0009`
- Missing facts: `2`
- Triggered forbidden claims: `0`
- Suggested next action: `phase4_rerank_candidate`

## gqv2_ret_law_ttatgtdb_priority_vehicles

- Buckets: `missing_fact, missing_citation, over_refusal`
- Split: `dev`
- Reasoning: `single_hop`
- Answerable: `True`
- Refused: `True` expected `False`
- Question: Theo Luật Trật tự, an toàn giao thông đường bộ, xe ưu tiên gồm đầy đủ những loại nào?
- Expected citations: `LAW-TTATGTDB-2024::dieu_27::khoan_1::0018`
- Actual citations: ``
- Retrieved chunks: `LAW-TTATGTDB-2024::dieu_27::khoan_2::diem_d::0022, LAW-TTATGTDB-2024::dieu_27::khoan_2::diem_dd::0023, LAW-TTATGTDB-2024::dieu_27::khoan_2::diem_c::0021, LAW-TTATGTDB-2024::dieu_27::khoan_2::diem_b::0020, LAW-TTATGTDB-2024::dieu_27::khoan_2::diem_a::0019, LAW-TTATGTDB-2024::dieu_22::khoan_1::0216, LAW-TTATGTDB-2024::dieu_23::khoan_2::diem_d::0224, LAW-TTATGTDB-2024::dieu_7::khoan_1::diem_h::0053, LAW-TTATGTDB-2024::dieu_7::khoan_1::diem_i::0054, LAW-TTATGTDB-2024::dieu_4::khoan_6::0032`
- Missing facts: `3`
- Triggered forbidden claims: `0`
- Suggested next action: `phase4_rerank_candidate`

## gqv2_ret_law_duongbo_road_components

- Buckets: `missing_fact, missing_citation, over_refusal`
- Split: `dev`
- Reasoning: `single_hop`
- Answerable: `True`
- Refused: `True` expected `False`
- Question: Theo Luật Đường bộ, đường bộ bao gồm những gì?
- Expected citations: `LAW-DUONGBO-2024::dieu_2::khoan_2::0005`
- Actual citations: ``
- Retrieved chunks: `LAW-TTATGTDB-2024::dieu_7::khoan_1::diem_h::0053, LAW-TTATGTDB-2024::dieu_7::khoan_1::diem_i::0054, LAW-DUONGBO-2024::dieu_6::khoan_1::diem_dd::0039, LAW-TTATGTDB-2024::dieu_8::khoan_2::diem_e::0065, LAW-TTATGTDB-2024::dieu_7::khoan_1::diem_c::0048, LAW-DUONGBO-2024::dieu_5::khoan_4::0030, LAW-TTATGTDB-2024::dieu_83::khoan_2::diem_d::0571, LAW-TTATGTDB-2024::dieu_3::khoan_5::0023, LAW-DUONGBO-2024::dieu_6::khoan_1::diem_d::0038, LAW-DUONGBO-2024::dieu_6::khoan_1::diem_a::0035`
- Missing facts: `1`
- Triggered forbidden claims: `0`
- Suggested next action: `phase4_rerank_candidate`

## gqv2_rag_tt79_online_registration_no_vehicle_check

- Buckets: `forbidden_claim`
- Split: `dev`
- Reasoning: `single_hop`
- Answerable: `True`
- Refused: `False` expected `False`
- Question: Khi công dân Việt Nam đăng ký xe mới trực tuyến toàn trình, lúc nhận kết quả phải nộp giấy tờ chất lượng nào cho xe sản xuất lắp ráp và xe nhập khẩu; nếu không có bản giấy thì xử lý ra sao?
- Expected citations: `TT-79-2024-BCA::dieu_6::khoan_3::0042`
- Actual citations: `TT-79-2024-BCA::dieu_6::khoan_3::0042`
- Retrieved chunks: `TT-79-2024-BCA::dieu_6::khoan_3::0042, TT-79-2024-BCA::dieu_14::khoan_1::diem_d::0096, TT-79-2024-BCA::dieu_14::khoan_1::diem_c::0095, TT-47-2024-BGTVT::dieu_35::khoan_2::diem_a::0280, TT-47-2024-BGTVT::dieu_18::khoan_2::diem_c::0117, TT-47-2024-BGTVT::dieu_27::khoan_1::0226, TT-47-2024-BGTVT::dieu_35::khoan_2::diem_b::0281, TT-47-2024-BGTVT::dieu_35::khoan_2::diem_c::0282, LAW-TTATGTDB-2024::dieu_41::khoan_7::0187, LAW-TTATGTDB-2024::dieu_41::khoan_5::0185`
- Missing facts: `0`
- Triggered forbidden claims: `2`
- Suggested next action: `gold_case_or_evaluator_review`

## gqv2_rag_tt65_car_restore_points

- Buckets: `forbidden_claim`
- Split: `dev`
- Reasoning: `single_hop`
- Answerable: `True`
- Refused: `False` expected `False`
- Question: GPLX ô tô bị trừ hết điểm: nếu người dự kiểm tra đạt lý thuyết nhưng không đạt phần mô phỏng thì kết quả lý thuyết có được bảo lưu không, và bao lâu?
- Expected citations: `TT-65-2024-BCA::dieu_6::khoan_5::diem_b::0030`
- Actual citations: `TT-65-2024-BCA::dieu_6::khoan_5::diem_b::0030`
- Retrieved chunks: `TT-65-2024-BCA::dieu_6::khoan_5::diem_b::0030, TT-65-2024-BCA::dieu_6::khoan_5::diem_a::0029, TT-65-2024-BCA::dieu_6::khoan_3::diem_c::0024, TT-65-2024-BCA::dieu_6::khoan_3::diem_d::0025, TT-65-2024-BCA::dieu_6::khoan_3::diem_b::0023, TT-65-2024-BCA::dieu_6::khoan_3::diem_dd::0026, TT-65-2024-BCA::dieu_6::khoan_3::diem_e::0027, TT-65-2024-BCA::dieu_6::khoan_3::diem_a::0022, TT-65-2024-BCA::dieu_11::khoan_3::0055, TT-65-2024-BCA::dieu_6::khoan_4::0028`
- Missing facts: `0`
- Triggered forbidden claims: `1`
- Suggested next action: `gold_case_or_evaluator_review`

## gqv2_rag_unanswerable_toll_fee_2026

- Buckets: `missing_fact`
- Split: `dev`
- Reasoning: `refusal`
- Answerable: `False`
- Refused: `True` expected `True`
- Question: Mức phí sử dụng đường bộ năm 2026 cho xe con là bao nhiêu?
- Expected citations: ``
- Actual citations: ``
- Retrieved chunks: `ND-165-2024::dieu_67::khoan_3::diem_a::0627, ND-168-2024::dieu_3::khoan_2::diem_b::0023, ND-165-2024::dieu_67::khoan_3::diem_b::0628, ND-168-2024::dieu_3::khoan_2::diem_a::0022, ND-165-2024::dieu_69::khoan_4::0639, LAW-DUONGBO-2024::dieu_41::khoan_3::0435, LAW-DUONGBO-2024::dieu_39::khoan_3::0422, TT-79-2024-BCA::dieu_35::khoan_3::0290, LAW-DUONGBO-2024::dieu_50::khoan_2::diem_b::0490, LAW-DUONGBO-2024::dieu_50::khoan_2::diem_a::0489`
- Missing facts: `1`
- Triggered forbidden claims: `0`
- Suggested next action: `fix_context_formatting_or_prompt`

## gqv2_rag_unanswerable_vehicle_insurance

- Buckets: `missing_fact`
- Split: `dev`
- Reasoning: `refusal`
- Answerable: `False`
- Refused: `True` expected `True`
- Question: Không nêu loại phương tiện, có thể xác định một mức phạt duy nhất cho hành vi không có bảo hiểm bắt buộc trách nhiệm dân sự hay không?
- Expected citations: ``
- Actual citations: ``
- Retrieved chunks: `ND-168-2024::dieu_18::khoan_4::diem_b::0394, ND-168-2024::dieu_18::khoan_2::diem_b::0387, ND-168-2024::dieu_18::khoan_2::diem_a::0386, ND-168-2024::dieu_18::khoan_1::0410, LAW-TTATGTDB-2024::dieu_56::khoan_1::diem_d::0316, LAW-TTATGTDB-2024::dieu_56::khoan_2::diem_dd::0321, TT-47-2024-BGTVT::dieu_35::khoan_2::diem_a::0280, TT-47-2024-BGTVT::dieu_35::khoan_3::0328, TT-47-2024-BGTVT::dieu_35::khoan_2::0276, LAW-DUONGBO-2024::dieu_11::khoan_3::0084`
- Missing facts: `1`
- Triggered forbidden claims: `0`
- Suggested next action: `fix_context_formatting_or_prompt`

## gqv2_rag_unanswerable_foreign_license_conversion

- Buckets: `missing_fact`
- Split: `dev`
- Reasoning: `refusal`
- Answerable: `False`
- Refused: `True` expected `True`
- Question: Người nước ngoài đổi giấy phép lái xe ở Việt Nam cần thủ tục gì?
- Expected citations: ``
- Actual citations: ``
- Retrieved chunks: `LAW-TTATGTDB-2024::dieu_55::khoan_1::0305, LAW-TTATGTDB-2024::dieu_55::khoan_2::0306, LAW-TTATGTDB-2024::dieu_55::khoan_3::diem_b::0308, LAW-TTATGTDB-2024::dieu_55::khoan_3::diem_d::0310, LAW-TTATGTDB-2024::dieu_55::khoan_3::diem_c::0309, LAW-TTATGTDB-2024::dieu_55::0304, LAW-TTATGTDB-2024::dieu_55::khoan_3::diem_a::0307, LAW-TTATGTDB-2024::dieu_55::khoan_4::0311, LAW-TTATGTDB-2024::dieu_57::khoan_8::diem_d::0356, LAW-TTATGTDB-2024::dieu_57::khoan_6::diem_d::0350`
- Missing facts: `1`
- Triggered forbidden claims: `0`
- Suggested next action: `fix_context_formatting_or_prompt`

## gqv2_mh_license_points_auto_restore_12_months

- Buckets: `missing_citation`
- Split: `dev`
- Reasoning: `multi_hop`
- Answerable: `True`
- Refused: `False` expected `False`
- Question: Nếu GPLX chưa bị trừ hết điểm và 12 tháng không bị trừ thêm thì điểm được xử lý thế nào?
- Expected citations: `LAW-TTATGTDB-2024::dieu_58::khoan_1::0359, LAW-TTATGTDB-2024::dieu_58::khoan_2::0360`
- Actual citations: `LAW-TTATGTDB-2024::dieu_58::khoan_2::0360`
- Retrieved chunks: `LAW-TTATGTDB-2024::dieu_58::khoan_2::0360, ND-168-2024::dieu_51::khoan_2::diem_a::0943, ND-168-2024::dieu_51::khoan_2::diem_c::0945, ND-168-2024::dieu_51::khoan_2::diem_b::0944, LAW-TTATGTDB-2024::dieu_58::khoan_3::0361, ND-168-2024::dieu_47::khoan_8::diem_b::0906, ND-168-2024::dieu_32::khoan_18::diem_dd::0646, TT-65-2024-BCA::dieu_11::khoan_3::0055, ND-168-2024::dieu_12::khoan_15::0302, ND-168-2024::dieu_48::khoan_2::0925`
- Missing facts: `0`
- Triggered forbidden claims: `0`
- Suggested next action: `phase5_graph_validity_candidate`

## gqv2_mh_online_new_vehicle_registration_conditions

- Buckets: `missing_fact, missing_citation, over_refusal`
- Split: `dev`
- Reasoning: `multi_hop`
- Answerable: `True`
- Refused: `True` expected `False`
- Question: Để đăng ký xe, pháp luật yêu cầu đồng thời những căn cứ nào về nguồn gốc xe, quyền sở hữu và nghĩa vụ tài chính?
- Expected citations: `LAW-TTATGTDB-2024::dieu_39::khoan_1::diem_a::0147, LAW-TTATGTDB-2024::dieu_39::khoan_1::diem_b::0148, LAW-TTATGTDB-2024::dieu_39::khoan_1::diem_c::0149`
- Actual citations: ``
- Retrieved chunks: `TT-79-2024-BCA::section_or_paragraph::0001, TT-65-2024-BCA::section_or_paragraph::0001, TT-79-2024-BCA::dieu_33::khoan_7::diem_a::0239, TT-65-2024-BCA::dieu_7::khoan_3::diem_b::0037, TT-79-2024-BCA::dieu_3::0348, ND-168-2024::section_or_paragraph::0001, TT-79-2024-BCA::dieu_11::khoan_3::diem_a::0082, TT-79-2024-BCA::dieu_3::0351, TT-79-2024-BCA::dieu_11::khoan_3::diem_b::0083, TT-79-2024-BCA::dieu_40::khoan_2::0339`
- Missing facts: `3`
- Triggered forbidden claims: `0`
- Suggested next action: `phase5_graph_validity_candidate`

## gqv2_mh_motorbike_emission_over_5_years

- Buckets: `missing_fact, missing_citation`
- Split: `dev`
- Reasoning: `multi_hop`
- Answerable: `True`
- Refused: `False` expected `False`
- Question: Vì sao xe mô tô, xe gắn máy không kiểm định toàn bộ an toàn kỹ thuật như ô tô, và chứng nhận kiểm định khí thải được cấp dưới dạng nào?
- Expected citations: `LAW-TTATGTDB-2024::dieu_42::khoan_2::0191, TT-47-2024-BGTVT::dieu_27::khoan_3::diem_a::0229, TT-47-2024-BGTVT::dieu_27::khoan_3::diem_b::0230`
- Actual citations: `TT-47-2024-BGTVT::dieu_27::khoan_3::diem_a::0229, TT-47-2024-BGTVT::dieu_27::khoan_3::diem_b::0230`
- Retrieved chunks: `TT-47-2024-BGTVT::dieu_27::khoan_1::0226, TT-47-2024-BGTVT::dieu_28::khoan_2::diem_b::0234, TT-47-2024-BGTVT::dieu_27::khoan_2::diem_a::0227, TT-47-2024-BGTVT::dieu_27::khoan_2::diem_b::0228, TT-47-2024-BGTVT::dieu_27::khoan_3::diem_b::0230, TT-47-2024-BGTVT::dieu_27::khoan_3::diem_a::0229, TT-47-2024-BGTVT::dieu_28::khoan_1::0232, TT-47-2024-BGTVT::dieu_22::khoan_2::diem_b::0187, TT-47-2024-BGTVT::dieu_21::khoan_2::diem_b::0175, TT-47-2024-BGTVT::dieu_27::0225`
- Missing facts: `1`
- Triggered forbidden claims: `0`
- Suggested next action: `phase5_graph_validity_candidate`

## gqv2_mh_tt79_transition_special_machinery_registration

- Buckets: `missing_fact, missing_citation`
- Split: `dev`
- Reasoning: `multi_hop`
- Answerable: `True`
- Refused: `False` expected `False`
- Question: Luật Trật tự, an toàn giao thông đường bộ 2024 xử lý chuyển tiếp khác nhau thế nào đối với giấy đăng ký, biển số xe máy chuyên dùng đã cấp và việc đấu giá biển số ô tô đã thực hiện trước ngày Luật có hiệu lực?
- Expected citations: `LAW-TTATGTDB-2024::dieu_89::khoan_5::0649, LAW-TTATGTDB-2024::dieu_89::khoan_7::0651`
- Actual citations: `LAW-TTATGTDB-2024::dieu_89::khoan_7::0651`
- Retrieved chunks: `LAW-TTATGTDB-2024::dieu_89::khoan_7::0651, TT-79-2024-BCA::dieu_39::khoan_3::0320, TT-79-2024-BCA::dieu_39::khoan_7::0324, TT-47-2024-BGTVT::dieu_35::khoan_2::diem_b::0281, TT-79-2024-BCA::dieu_26::khoan_1::diem_d::0178, TT-47-2024-BGTVT::dieu_35::khoan_2::diem_a::0280, TT-79-2024-BCA::dieu_39::khoan_1::0318, TT-79-2024-BCA::dieu_39::khoan_4::0321, TT-79-2024-BCA::dieu_32::khoan_3::diem_b::0221, TT-79-2024-BCA::dieu_32::khoan_3::diem_a::0220`
- Missing facts: `1`
- Triggered forbidden claims: `0`
- Suggested next action: `phase5_graph_validity_candidate`

## gqv2_new_dev_003_old_license_continues

- Buckets: `missing_fact, missing_citation, over_refusal`
- Split: `dev`
- Reasoning: `single_hop`
- Answerable: `True`
- Refused: `True` expected `False`
- Question: Giấy phép lái xe được cấp trước khi Luật Trật tự, an toàn giao thông đường bộ 2024 có hiệu lực có phải đổi ngay không?
- Expected citations: `LAW-TTATGTDB-2024::dieu_89::khoan_1::0623`
- Actual citations: ``
- Retrieved chunks: `LAW-TTATGTDB-2024::dieu_89::khoan_2::diem_dd::0628, LAW-TTATGTDB-2024::dieu_89::khoan_2::diem_e::0629, LAW-TTATGTDB-2024::dieu_89::khoan_4::0648, LAW-TTATGTDB-2024::dieu_89::khoan_2::diem_i::0632, LAW-TTATGTDB-2024::dieu_89::khoan_2::diem_g::0630, LAW-TTATGTDB-2024::dieu_89::khoan_2::diem_k::0633, LAW-TTATGTDB-2024::dieu_89::khoan_2::diem_c::0626, LAW-TTATGTDB-2024::dieu_89::khoan_3::diem_d::0638, LAW-TTATGTDB-2024::dieu_89::khoan_3::diem_dd::0639, LAW-TTATGTDB-2024::dieu_89::khoan_3::diem_b::0636`
- Missing facts: `1`
- Triggered forbidden claims: `0`
- Suggested next action: `phase5_graph_validity_candidate`

## gqv2_new_dev_004_tt79_repeals_tt28_article2

- Buckets: `forbidden_claim`
- Split: `dev`
- Reasoning: `single_hop`
- Answerable: `True`
- Refused: `False` expected `False`
- Question: Thông tư 79/2024/TT-BCA có bãi bỏ Điều 2 Thông tư 28/2024/TT-BCA không?
- Expected citations: `TT-79-2024-BCA::dieu_38::khoan_2::diem_b::0316`
- Actual citations: `TT-79-2024-BCA::dieu_38::khoan_2::diem_b::0316`
- Retrieved chunks: `TT-79-2024-BCA::dieu_38::khoan_2::diem_b::0316, TT-79-2024-BCA::dieu_38::khoan_2::diem_a::0315, TT-79-2024-BCA::dieu_26::khoan_1::diem_b::0176, LAW-DUONGBO-2024::dieu_28::khoan_5::diem_d::0303, LAW-DUONGBO-2024::dieu_73::khoan_3::diem_e::0685, TT-79-2024-BCA::dieu_25::khoan_2::0169, TT-79-2024-BCA::dieu_33::khoan_4::diem_c::0235, TT-79-2024-BCA::dieu_26::khoan_1::diem_a::0179, TT-79-2024-BCA::dieu_1::khoan_2::0003, LAW-DUONGBO-2024::dieu_73::khoan_3::diem_dd::0684`
- Missing facts: `0`
- Triggered forbidden claims: `1`
- Suggested next action: `gold_case_or_evaluator_review`

## gqv2_new_dev_010_road_infrastructure_components

- Buckets: `missing_fact, missing_citation, over_refusal`
- Split: `dev`
- Reasoning: `single_hop`
- Answerable: `True`
- Refused: `True` expected `False`
- Question: Theo định nghĩa về kết cấu hạ tầng đường bộ, bến xe, bãi đỗ xe, trạm dừng nghỉ và hành lang an toàn đường bộ có được tính là thành phần của kết cấu hạ tầng đường bộ không?
- Expected citations: `LAW-DUONGBO-2024::dieu_2::khoan_4::0007`
- Actual citations: ``
- Retrieved chunks: `LAW-DUONGBO-2024::dieu_39::khoan_1::diem_b::0415, LAW-DUONGBO-2024::dieu_39::khoan_1::diem_dd::0418, LAW-DUONGBO-2024::dieu_39::khoan_1::diem_a::0414, LAW-DUONGBO-2024::dieu_39::khoan_1::diem_d::0417, LAW-DUONGBO-2024::dieu_39::khoan_5::0427, LAW-DUONGBO-2024::dieu_39::khoan_1::diem_c::0416, LAW-DUONGBO-2024::dieu_39::0413, LAW-DUONGBO-2024::dieu_39::khoan_3::0422, LAW-DUONGBO-2024::dieu_39::khoan_4::diem_c::0425, LAW-DUONGBO-2024::dieu_39::khoan_2::diem_a::0419`
- Missing facts: `2`
- Triggered forbidden claims: `0`
- Suggested next action: `phase4_rerank_candidate`

## gqv2_new_dev_012_recovery_test_authorities

- Buckets: `missing_fact, missing_citation, over_refusal`
- Split: `dev`
- Reasoning: `single_hop`
- Answerable: `True`
- Refused: `True` expected `False`
- Question: Cơ quan nào có thẩm quyền kiểm tra kiến thức để phục hồi điểm GPLX?
- Expected citations: `TT-65-2024-BCA::dieu_4::khoan_1::0010, TT-65-2024-BCA::dieu_4::khoan_2::0011`
- Actual citations: ``
- Retrieved chunks: `TT-65-2024-BCA::dieu_5::khoan_1::diem_c::0015, ND-168-2024::dieu_51::khoan_3::diem_a::0946, TT-65-2024-BCA::dieu_5::khoan_1::diem_a::0013, ND-168-2024::dieu_51::khoan_1::diem_b::0942, TT-65-2024-BCA::dieu_7::khoan_3::diem_a::0036, TT-65-2024-BCA::dieu_6::khoan_5::diem_b::0030, TT-65-2024-BCA::section_or_paragraph::0001, TT-65-2024-BCA::dieu_7::khoan_3::diem_b::0037, TT-65-2024-BCA::dieu_8::khoan_4::0044, TT-65-2024-BCA::dieu_4::0009`
- Missing facts: `1`
- Triggered forbidden claims: `0`
- Suggested next action: `phase4_rerank_candidate`

## gqv2_new_dev_013_road_law_effective_date

- Buckets: `missing_fact, missing_citation, over_refusal`
- Split: `dev`
- Reasoning: `single_hop`
- Answerable: `True`
- Refused: `True` expected `False`
- Question: Luật Đường bộ 2024 nhìn chung có hiệu lực từ ngày nào?
- Expected citations: `LAW-DUONGBO-2024::dieu_85::khoan_1::0749`
- Actual citations: ``
- Retrieved chunks: `LAW-TTATGTDB-2024::dieu_88::khoan_3::0620, LAW-DUONGBO-2024::dieu_85::khoan_3::0751, LAW-TTATGTDB-2024::dieu_88::khoan_4::0621, LAW-TTATGTDB-2024::dieu_88::khoan_2::0619, LAW-TTATGTDB-2024::dieu_88::khoan_1::0618, LAW-TTATGTDB-2024::dieu_89::khoan_2::diem_b::0625, LAW-TTATGTDB-2024::dieu_89::khoan_2::diem_a::0624, TT-47-2024-BGTVT::dieu_35::khoan_1::diem_i::0273, TT-47-2024-BGTVT::dieu_35::khoan_1::diem_dd::0269, TT-47-2024-BGTVT::dieu_35::khoan_1::diem_b::0266`
- Missing facts: `1`
- Triggered forbidden claims: `0`
- Suggested next action: `phase5_graph_validity_candidate`

## gqv2_new_dev_017_old_road_law_expiry

- Buckets: `missing_citation`
- Split: `dev`
- Reasoning: `single_hop`
- Answerable: `True`
- Refused: `False` expected `False`
- Question: Luật Giao thông đường bộ 2008 hết hiệu lực khi nào theo Luật Đường bộ 2024, và có ngoại lệ không?
- Expected citations: `LAW-DUONGBO-2024::dieu_85::khoan_1::0749, LAW-DUONGBO-2024::dieu_85::khoan_3::0751`
- Actual citations: `LAW-DUONGBO-2024::dieu_85::khoan_3::0751`
- Retrieved chunks: `LAW-TTATGTDB-2024::dieu_88::khoan_3::0620, LAW-DUONGBO-2024::dieu_85::khoan_3::0751, LAW-TTATGTDB-2024::dieu_88::khoan_4::0621, ND-168-2024::dieu_3::khoan_4::diem_b::0039, LAW-TTATGTDB-2024::dieu_58::khoan_3::0361, LAW-TTATGTDB-2024::dieu_56::khoan_2::diem_a::0317, LAW-DUONGBO-2024::dieu_84::khoan_1::0742, TT-79-2024-BCA::dieu_25::khoan_1::0168, LAW-TTATGTDB-2024::dieu_83::khoan_1::diem_dd::0567, LAW-TTATGTDB-2024::dieu_29::khoan_1::diem_a::0038`
- Missing facts: `0`
- Triggered forbidden claims: `0`
- Suggested next action: `phase5_graph_validity_candidate`

## gqv2_new_dev_027_self_drive_rental_and_road_eligibility

- Buckets: `missing_fact, missing_citation, over_refusal`
- Split: `dev`
- Reasoning: `multi_hop`
- Answerable: `True`
- Refused: `True` expected `False`
- Question: Khi doanh nghiệp giao ô tô tự lái cho khách, điều kiện GPLX nào vừa ràng buộc bên cho thuê vừa bảo đảm khách đủ điều kiện lái xe tham gia giao thông?
- Expected citations: `LAW-DUONGBO-2024::dieu_78::khoan_2::diem_a::0708, LAW-TTATGTDB-2024::dieu_56::khoan_1::diem_a::0313`
- Actual citations: ``
- Retrieved chunks: `LAW-TTATGTDB-2024::dieu_45::khoan_2::diem_b::0224, LAW-TTATGTDB-2024::dieu_53::khoan_3::0295, ND-168-2024::dieu_20::khoan_1::diem_m::0432, ND-168-2024::dieu_20::khoan_5::diem_e::0429, ND-168-2024::dieu_20::khoan_3::diem_dd::0419, LAW-TTATGTDB-2024::dieu_45::khoan_2::diem_d::0226, ND-168-2024::dieu_20::khoan_3::diem_b::0416, LAW-DUONGBO-2024::dieu_56::khoan_10::0550, LAW-TTATGTDB-2024::dieu_45::khoan_1::diem_c::0219, ND-168-2024::dieu_20::khoan_1::diem_k::0431`
- Missing facts: `2`
- Triggered forbidden claims: `0`
- Suggested next action: `phase5_graph_validity_candidate`

## gqv2_val_034_old_b1_transition_exchange

- Buckets: `missing_fact, missing_citation`
- Split: `validation`
- Reasoning: `multi_hop`
- Answerable: `True`
- Refused: `False` expected `False`
- Question: GPLX hạng C cấp trước khi Luật Trật tự, an toàn giao thông đường bộ 2024 có hiệu lực được dùng cho những xe nào nếu chưa đổi; khi người có giấy phép yêu cầu đổi hoặc cấp lại thì giấy phép và chứng chỉ được xử lý ra sao?
- Expected citations: `LAW-TTATGTDB-2024::dieu_89::khoan_2::diem_h::0631, LAW-TTATGTDB-2024::dieu_89::khoan_3::diem_g::0641`
- Actual citations: `LAW-TTATGTDB-2024::dieu_89::khoan_3::diem_g::0641`
- Retrieved chunks: `LAW-TTATGTDB-2024::dieu_89::khoan_3::diem_k::0644, LAW-TTATGTDB-2024::dieu_89::khoan_3::diem_e::0640, LAW-TTATGTDB-2024::dieu_89::khoan_3::diem_d::0638, LAW-TTATGTDB-2024::dieu_89::khoan_3::diem_g::0641, LAW-TTATGTDB-2024::dieu_89::khoan_3::diem_h::0642, LAW-TTATGTDB-2024::dieu_89::khoan_3::diem_i::0643, LAW-TTATGTDB-2024::dieu_89::khoan_3::diem_m::0646, LAW-TTATGTDB-2024::dieu_89::khoan_3::diem_n::0647, LAW-TTATGTDB-2024::dieu_89::khoan_3::diem_l::0645, LAW-TTATGTDB-2024::dieu_89::khoan_2::diem_c::0626`
- Missing facts: `1`
- Triggered forbidden claims: `0`
- Suggested next action: `phase5_graph_validity_candidate`

## gqv2_val_035_online_registration_vehicle_check

- Buckets: `missing_fact, missing_citation`
- Split: `validation`
- Reasoning: `multi_hop`
- Answerable: `True`
- Refused: `False` expected `False`
- Question: Quy tắc chung khi cấp mới đăng ký xe là phải đưa xe đến kiểm tra, vậy công dân Việt Nam đăng ký trực tuyến toàn trình cho xe sản xuất, lắp ráp hoặc nhập khẩu có ngoại lệ gì và khi nhận kết quả phải nộp gì?
- Expected citations: `TT-79-2024-BCA::dieu_6::khoan_2::0041, TT-79-2024-BCA::dieu_6::khoan_3::0042`
- Actual citations: `TT-79-2024-BCA::dieu_6::khoan_3::0042`
- Retrieved chunks: `TT-79-2024-BCA::dieu_6::khoan_3::0042, TT-79-2024-BCA::dieu_14::khoan_1::diem_d::0096, TT-79-2024-BCA::dieu_14::khoan_1::diem_b::0094, TT-79-2024-BCA::dieu_14::khoan_1::diem_c::0095, TT-79-2024-BCA::dieu_14::khoan_1::diem_a::0093, TT-79-2024-BCA::dieu_14::khoan_1::diem_dd::0097, TT-47-2024-BGTVT::dieu_27::khoan_1::0226, TT-79-2024-BCA::dieu_33::khoan_17::0263, TT-79-2024-BCA::dieu_23::khoan_1::diem_b::0158, TT-47-2024-BGTVT::dieu_35::khoan_2::0290`
- Missing facts: `1`
- Triggered forbidden claims: `0`
- Suggested next action: `phase5_graph_validity_candidate`

## gqv2_val_037_alcohol_car_penalty_levels

- Buckets: `missing_fact, missing_citation`
- Split: `validation`
- Reasoning: `multi_hop`
- Answerable: `True`
- Refused: `False` expected `False`
- Question: Luật có cấm lái xe khi chỉ phát hiện nồng độ cồn nhưng chưa vượt 50 mg/100 ml máu không, và với người lái ô tô thì mức phạt tiền ở ngưỡng thấp này khác ngưỡng vượt 80 mg/100 ml máu thế nào?
- Expected citations: `LAW-TTATGTDB-2024::dieu_9::khoan_2::0069, ND-168-2024::dieu_6::khoan_6::diem_c::0105, ND-168-2024::dieu_6::khoan_11::diem_a::0115`
- Actual citations: `ND-168-2024::dieu_6::khoan_6::diem_c::0105, ND-168-2024::dieu_6::khoan_11::diem_a::0115`
- Retrieved chunks: `ND-168-2024::dieu_6::khoan_6::diem_c::0105, ND-168-2024::dieu_7::khoan_6::diem_c::0160, ND-168-2024::dieu_7::khoan_6::diem_d::0161, ND-168-2024::dieu_9::khoan_1::diem_p::0243, ND-168-2024::dieu_6::khoan_9::diem_a::0111, ND-168-2024::dieu_8::khoan_6::diem_c::0211, ND-168-2024::dieu_6::khoan_11::diem_a::0115, ND-168-2024::dieu_9::khoan_3::diem_dd::0252, ND-168-2024::dieu_7::khoan_8::diem_b::0168, ND-168-2024::dieu_9::khoan_4::diem_b::0254`
- Missing facts: `1`
- Triggered forbidden claims: `0`
- Suggested next action: `phase5_graph_validity_candidate`

## gqv2_val_039_effective_dates_law_exception

- Buckets: `missing_fact, missing_citation`
- Split: `validation`
- Reasoning: `multi_hop`
- Answerable: `True`
- Refused: `False` expected `False`
- Question: Luật Trật tự, an toàn giao thông đường bộ 2024 có hiệu lực chung từ ngày nào, và quy định tại khoản 3 Điều 10 có cùng ngày hiệu lực không?
- Expected citations: `LAW-TTATGTDB-2024::dieu_88::khoan_1::0618, LAW-TTATGTDB-2024::dieu_88::khoan_2::0619`
- Actual citations: `LAW-TTATGTDB-2024::dieu_88::khoan_2::0619`
- Retrieved chunks: `LAW-TTATGTDB-2024::dieu_88::khoan_3::0620, TT-47-2024-BGTVT::dieu_35::khoan_1::diem_d::0268, TT-47-2024-BGTVT::dieu_35::khoan_1::diem_b::0266, LAW-DUONGBO-2024::dieu_85::khoan_3::0751, TT-47-2024-BGTVT::dieu_35::khoan_1::diem_c::0267, TT-47-2024-BGTVT::dieu_35::khoan_1::diem_a::0265, TT-47-2024-BGTVT::dieu_35::khoan_1::diem_g::0271, LAW-TTATGTDB-2024::dieu_88::khoan_2::0619, TT-47-2024-BGTVT::dieu_35::khoan_1::diem_i::0273, TT-47-2024-BGTVT::dieu_35::khoan_1::diem_dd::0269`
- Missing facts: `1`
- Triggered forbidden claims: `0`
- Suggested next action: `phase5_graph_validity_candidate`

## gqv2_val_040_rental_driver_license_requirements

- Buckets: `missing_fact, missing_citation`
- Split: `validation`
- Reasoning: `multi_hop`
- Answerable: `True`
- Refused: `False` expected `False`
- Question: Với giấy phép lái xe tích hợp cả phần không thời hạn cho mô tô và phần có thời hạn cho ô tô, điểm bị trừ vào phần nào khi vi phạm bằng từng loại xe, và có trừ điểm khi phần giấy phép đó đang bị tước quyền sử dụng không?
- Expected citations: `ND-168-2024::dieu_50::khoan_2::diem_d::0935, ND-168-2024::dieu_50::khoan_2::diem_dd::0936`
- Actual citations: `ND-168-2024::dieu_50::khoan_2::diem_d::0935`
- Retrieved chunks: `ND-168-2024::dieu_5::khoan_6::0058, ND-168-2024::dieu_50::khoan_2::diem_d::0935, ND-168-2024::dieu_5::khoan_3::0057, ND-168-2024::dieu_5::khoan_2::0052, ND-168-2024::dieu_51::khoan_2::diem_a::0943, ND-168-2024::dieu_32::khoan_1::0632, ND-168-2024::dieu_5::khoan_1::diem_e::0051, ND-168-2024::dieu_5::khoan_1::diem_a::0046, ND-168-2024::dieu_5::khoan_4::0056, LAW-DUONGBO-2024::dieu_62::khoan_2::diem_b::0613`
- Missing facts: `1`
- Triggered forbidden claims: `0`
- Suggested next action: `phase5_graph_validity_candidate`

## gqv2_val_042_license_expired_or_withdrawn

- Buckets: `missing_fact, missing_citation, over_refusal`
- Split: `validation`
- Reasoning: `multi_hop`
- Answerable: `True`
- Refused: `True` expected `False`
- Question: Giấy phép lái xe hết hạn hoặc bị thu hồi còn hiệu lực không, và người lái xe tham gia giao thông có được dùng một trong các giấy phép đó chỉ vì vẫn còn điểm không?
- Expected citations: `LAW-TTATGTDB-2024::dieu_57::khoan_7::diem_a::0351, LAW-TTATGTDB-2024::dieu_57::khoan_7::diem_b::0352, LAW-TTATGTDB-2024::dieu_56::khoan_1::diem_a::0313`
- Actual citations: ``
- Retrieved chunks: `ND-168-2024::dieu_3::khoan_4::diem_b::0039, ND-168-2024::dieu_18::khoan_2::0411, LAW-TTATGTDB-2024::dieu_62::khoan_5::diem_c::0408, LAW-TTATGTDB-2024::dieu_58::khoan_3::0361, ND-168-2024::dieu_18::khoan_5::diem_a::0395, ND-168-2024::dieu_18::khoan_8::diem_b::0407, ND-168-2024::dieu_18::khoan_7::diem_b::0400, LAW-TTATGTDB-2024::dieu_57::khoan_8::diem_a::0353, ND-168-2024::dieu_3::khoan_4::diem_a::0038, LAW-TTATGTDB-2024::dieu_62::khoan_2::diem_b::0399`
- Missing facts: `2`
- Triggered forbidden claims: `0`
- Suggested next action: `phase5_graph_validity_candidate`

## gqv2_val_045_clean_vehicle_inspection_transition

- Buckets: `missing_fact, missing_citation`
- Split: `validation`
- Reasoning: `temporal`
- Answerable: `True`
- Refused: `False` expected `False`
- Question: Tem kiểm định của xe sử dụng năng lượng sạch được cấp trước 01/01/2025 có mất giá trị ngay khi Thông tư 47/2024 có hiệu lực không?
- Expected citations: `TT-47-2024-BGTVT::dieu_34::0263, TT-47-2024-BGTVT::dieu_35::khoan_1::diem_a::0265`
- Actual citations: `TT-47-2024-BGTVT::dieu_34::0263`
- Retrieved chunks: `TT-47-2024-BGTVT::dieu_34::0263, TT-79-2024-BCA::dieu_3::khoan_8::0385, TT-47-2024-BGTVT::dieu_35::khoan_2::0276, TT-47-2024-BGTVT::dieu_35::khoan_2::0290, TT-47-2024-BGTVT::dieu_35::khoan_2::0368, TT-47-2024-BGTVT::dieu_35::khoan_2::diem_a::0280, TT-47-2024-BGTVT::dieu_35::khoan_12::0309, TT-47-2024-BGTVT::dieu_35::khoan_2::diem_c::0282, TT-47-2024-BGTVT::dieu_35::khoan_2::diem_b::0281, TT-47-2024-BGTVT::dieu_35::khoan_1::diem_b::0289`
- Missing facts: `1`
- Triggered forbidden claims: `0`
- Suggested next action: `phase5_graph_validity_candidate`

## gqv2_val_046_delayed_traffic_rule

- Buckets: `missing_fact, missing_citation, over_refusal`
- Split: `validation`
- Reasoning: `temporal`
- Answerable: `True`
- Refused: `True` expected `False`
- Question: Tại ngày 01/06/2025, có thể viện dẫn khoản 3 Điều 10 Luật Trật tự, an toàn giao thông đường bộ 2024 như một quy định đã có hiệu lực hay chưa?
- Expected citations: `LAW-TTATGTDB-2024::dieu_88::khoan_1::0618, LAW-TTATGTDB-2024::dieu_88::khoan_2::0619`
- Actual citations: ``
- Retrieved chunks: `TT-47-2024-BGTVT::dieu_35::khoan_1::diem_c::0267, TT-47-2024-BGTVT::dieu_35::khoan_2::0290, TT-47-2024-BGTVT::dieu_35::khoan_1::diem_d::0268, TT-47-2024-BGTVT::dieu_35::khoan_1::diem_h::0272, TT-47-2024-BGTVT::dieu_35::khoan_1::diem_b::0266, LAW-TTATGTDB-2024::dieu_88::khoan_3::0620, TT-47-2024-BGTVT::dieu_35::khoan_1::diem_g::0271, TT-65-2024-BCA::dieu_7::khoan_3::diem_b::0037, TT-47-2024-BGTVT::dieu_35::khoan_2::diem_a::0280, LAW-TTATGTDB-2024::dieu_89::khoan_4::0648`
- Missing facts: `2`
- Triggered forbidden claims: `0`
- Suggested next action: `phase5_graph_validity_candidate`

## gqv2_val_047_old_training_transition

- Buckets: `missing_fact, missing_citation`
- Split: `validation`
- Reasoning: `temporal`
- Answerable: `True`
- Refused: `False` expected `False`
- Question: Người đã được đào tạo lái xe trước 01/01/2025 nhưng đến ngày Luật mới có hiệu lực vẫn chưa sát hạch thì phải học lại từ đầu theo hạng mới hay được xử lý chuyển tiếp thế nào?
- Expected citations: `LAW-TTATGTDB-2024::dieu_88::khoan_1::0618, LAW-TTATGTDB-2024::dieu_89::khoan_4::0648`
- Actual citations: `LAW-TTATGTDB-2024::dieu_89::khoan_4::0648`
- Retrieved chunks: `LAW-TTATGTDB-2024::dieu_89::khoan_4::0648, LAW-TTATGTDB-2024::dieu_89::khoan_2::diem_i::0632, LAW-TTATGTDB-2024::dieu_89::khoan_2::diem_a::0624, LAW-TTATGTDB-2024::dieu_89::khoan_2::diem_g::0630, LAW-TTATGTDB-2024::dieu_89::khoan_3::diem_k::0644, LAW-TTATGTDB-2024::dieu_89::khoan_3::diem_e::0640, LAW-TTATGTDB-2024::dieu_89::khoan_2::diem_e::0629, LAW-TTATGTDB-2024::dieu_89::khoan_2::diem_d::0627, LAW-TTATGTDB-2024::dieu_89::khoan_3::diem_a::0635, LAW-TTATGTDB-2024::dieu_89::khoan_3::diem_b::0636`
- Missing facts: `1`
- Triggered forbidden claims: `0`
- Suggested next action: `phase5_graph_validity_candidate`

## gqv2_slot_051

- Buckets: `forbidden_claim`
- Split: `test`
- Reasoning: `temporal`
- Answerable: `True`
- Refused: `False` expected `False`
- Question: Người dự kiểm tra phục hồi điểm GPLX hạng A hoặc B1 có bao nhiêu phút làm bài lý thuyết, phải đạt ít nhất bao nhiêu điểm và trường hợp nào vẫn bị coi là không đạt dù đủ tổng điểm?
- Expected citations: `TT-65-2024-BCA::dieu_6::khoan_3::diem_b::0023`
- Actual citations: `TT-65-2024-BCA::dieu_6::khoan_3::diem_b::0023`
- Retrieved chunks: `TT-65-2024-BCA::dieu_6::khoan_3::diem_b::0023, TT-65-2024-BCA::dieu_6::khoan_3::diem_a::0022, TT-65-2024-BCA::dieu_6::khoan_3::diem_c::0024, TT-65-2024-BCA::dieu_6::khoan_3::diem_d::0025, TT-65-2024-BCA::dieu_6::khoan_3::diem_dd::0026, TT-65-2024-BCA::dieu_6::khoan_3::diem_e::0027, TT-65-2024-BCA::dieu_6::khoan_5::diem_b::0030, TT-65-2024-BCA::dieu_6::khoan_4::0028, TT-65-2024-BCA::dieu_6::khoan_5::diem_a::0029, TT-47-2024-BGTVT::dieu_35::khoan_6::0355`
- Missing facts: `0`
- Triggered forbidden claims: `1`
- Suggested next action: `gold_case_or_evaluator_review`

## gqv2_slot_052

- Buckets: `missing_fact, missing_citation, over_refusal`
- Split: `test`
- Reasoning: `temporal`
- Answerable: `True`
- Refused: `True` expected `False`
- Question: Nghị định 165/2024/NĐ-CP về hoạt động đường bộ bắt đầu có hiệu lực từ ngày nào; có thể áp dụng nghị định này cho một quyết định ban hành ngày 20/12/2024 như văn bản đã có hiệu lực hay không?
- Expected citations: `ND-165-2024::dieu_68::khoan_1::0631`
- Actual citations: ``
- Retrieved chunks: `ND-165-2024::dieu_69::khoan_3::0638, TT-47-2024-BGTVT::dieu_35::khoan_2::0290, TT-47-2024-BGTVT::dieu_35::khoan_4::0359, LAW-TTATGTDB-2024::dieu_89::khoan_7::0651, TT-47-2024-BGTVT::dieu_5::khoan_2::diem_b::0034, ND-165-2024::dieu_68::khoan_3::0633, TT-47-2024-BGTVT::dieu_35::khoan_2::diem_c::0282, ND-165-2024::dieu_21::khoan_6::diem_c::0191, LAW-TTATGTDB-2024::dieu_88::khoan_4::0621, TT-47-2024-BGTVT::dieu_35::khoan_1::diem_d::0268`
- Missing facts: `2`
- Triggered forbidden claims: `0`
- Suggested next action: `phase5_graph_validity_candidate`

## gqv2_slot_056

- Buckets: `missing_fact`
- Split: `test`
- Reasoning: `refusal`
- Answerable: `False`
- Refused: `True` expected `True`
- Question: Văn bản nào ban hành trong tháng 5/2026 đã bãi bỏ riêng khoản 3 Điều 39 Thông tư 79/2024/TT-BCA?
- Expected citations: ``
- Actual citations: ``
- Retrieved chunks: `TT-79-2024-BCA::dieu_38::khoan_2::diem_a::0315, TT-79-2024-BCA::dieu_38::khoan_2::diem_b::0316, TT-79-2024-BCA::dieu_39::khoan_7::0324, TT-79-2024-BCA::dieu_37::khoan_5::diem_e::0306, TT-79-2024-BCA::dieu_33::khoan_4::diem_c::0235, TT-79-2024-BCA::dieu_22::khoan_3::diem_dd::0154, LAW-DUONGBO-2024::dieu_39::khoan_1::diem_c::0416, TT-79-2024-BCA::dieu_32::khoan_5::0223, TT-79-2024-BCA::section_or_paragraph::0001, TT-79-2024-BCA::dieu_39::khoan_6::0323`
- Missing facts: `1`
- Triggered forbidden claims: `0`
- Suggested next action: `phase5_graph_validity_candidate`

## gqv2_slot_057

- Buckets: `missing_fact`
- Split: `test`
- Reasoning: `refusal`
- Answerable: `False`
- Refused: `True` expected `True`
- Question: Thông tư nào sẽ thay thế toàn bộ Thông tư 47/2024/TT-BGTVT từ năm 2027 và nội dung thay thế là gì?
- Expected citations: ``
- Actual citations: ``
- Retrieved chunks: `TT-47-2024-BGTVT::dieu_35::khoan_1::diem_b::0266, TT-47-2024-BGTVT::dieu_35::khoan_1::diem_c::0267, TT-47-2024-BGTVT::dieu_35::khoan_1::diem_a::0265, TT-47-2024-BGTVT::dieu_35::khoan_1::diem_i::0273, TT-47-2024-BGTVT::dieu_35::khoan_1::diem_d::0268, TT-47-2024-BGTVT::dieu_35::khoan_2::0274, TT-47-2024-BGTVT::dieu_35::khoan_1::diem_e::0270, TT-47-2024-BGTVT::dieu_35::khoan_1::diem_h::0272, TT-47-2024-BGTVT::dieu_35::khoan_1::diem_dd::0269, TT-47-2024-BGTVT::dieu_35::khoan_1::diem_g::0271`
- Missing facts: `1`
- Triggered forbidden claims: `0`
- Suggested next action: `phase5_graph_validity_candidate`

## gqv2_slot_058

- Buckets: `missing_fact`
- Split: `test`
- Reasoning: `refusal`
- Answerable: `False`
- Refused: `True` expected `True`
- Question: Hôm nay trung tâm đăng kiểm gần quận của tôi còn bao nhiêu suất kiểm định ô tô?
- Expected citations: ``
- Actual citations: ``
- Retrieved chunks: `TT-47-2024-BGTVT::dieu_35::khoan_6::0348, TT-47-2024-BGTVT::dieu_21::khoan_2::diem_b::0175, TT-47-2024-BGTVT::dieu_22::khoan_2::diem_b::0187, TT-47-2024-BGTVT::dieu_35::khoan_2::0276, TT-65-2024-BCA::dieu_7::khoan_3::diem_a::0036, TT-47-2024-BGTVT::dieu_35::khoan_2::0368, TT-65-2024-BCA::dieu_7::khoan_3::diem_b::0037, TT-47-2024-BGTVT::dieu_5::khoan_2::diem_b::0034, TT-47-2024-BGTVT::dieu_35::khoan_5::0342, TT-47-2024-BGTVT::dieu_35::khoan_2::0290`
- Missing facts: `1`
- Triggered forbidden claims: `0`
- Suggested next action: `fix_context_formatting_or_prompt`

## gqv2_slot_059

- Buckets: `missing_fact`
- Split: `test`
- Reasoning: `refusal`
- Answerable: `False`
- Refused: `True` expected `True`
- Question: Sáng nay tuyến đường trước nhà tôi có lệnh cấm ô tô tạm thời đến mấy giờ?
- Expected citations: ``
- Actual citations: ``
- Retrieved chunks: `LAW-TTATGTDB-2024::dieu_20::khoan_1::0205, LAW-TTATGTDB-2024::dieu_14::khoan_5::0155, ND-168-2024::dieu_6::khoan_8::diem_h::0076, ND-168-2024::dieu_7::khoan_3::diem_e::0133, TT-79-2024-BCA::dieu_24::khoan_1::0162, ND-168-2024::dieu_6::khoan_8::diem_k::0077, ND-168-2024::dieu_8::khoan_3::diem_c::0196, ND-168-2024::dieu_9::khoan_1::diem_h::0237, TT-79-2024-BCA::dieu_22::khoan_3::diem_a::0152, LAW-TTATGTDB-2024::dieu_64::khoan_1::0418`
- Missing facts: `1`
- Triggered forbidden claims: `0`
- Suggested next action: `fix_context_formatting_or_prompt`

## gqv2_slot_060

- Buckets: `missing_fact`
- Split: `test`
- Reasoning: `refusal`
- Answerable: `False`
- Refused: `True` expected `True`
- Question: Công văn nội bộ mới nhất hướng dẫn xử lý hồ sơ chuyển tiếp theo Điều 89 hiện quy định thêm ngoại lệ nào?
- Expected citations: ``
- Actual citations: ``
- Retrieved chunks: `TT-47-2024-BGTVT::dieu_35::khoan_2::0276, TT-47-2024-BGTVT::dieu_35::khoan_2::diem_a::0280, TT-47-2024-BGTVT::dieu_35::khoan_2::diem_b::0281, TT-79-2024-BCA::dieu_14::khoan_2::diem_b::0098, TT-47-2024-BGTVT::dieu_35::khoan_2::diem_c::0282, TT-79-2024-BCA::dieu_5::khoan_3::0037, LAW-TTATGTDB-2024::dieu_15::khoan_2::0168, TT-47-2024-BGTVT::dieu_35::khoan_12::0309, ND-165-2024::dieu_28::khoan_5::diem_a::0274, ND-165-2024::dieu_39::khoan_3::diem_a::0397`
- Missing facts: `1`
- Triggered forbidden claims: `0`
- Suggested next action: `phase5_graph_validity_candidate`

## gqv2_slot_061

- Buckets: `missing_fact`
- Split: `test`
- Reasoning: `refusal`
- Answerable: `False`
- Refused: `True` expected `True`
- Question: Lệ phí cấp biển số xe máy tại xã tôi trong tháng này chính xác là bao nhiêu?
- Expected citations: ``
- Actual citations: ``
- Retrieved chunks: `TT-79-2024-BCA::dieu_3::0346, TT-79-2024-BCA::dieu_40::khoan_2::0339, TT-79-2024-BCA::dieu_39::khoan_7::0324, TT-79-2024-BCA::dieu_13::khoan_2::0091, TT-79-2024-BCA::dieu_13::0089, TT-47-2024-BGTVT::dieu_35::khoan_3::0299, ND-165-2024::dieu_67::khoan_3::diem_a::0627, TT-79-2024-BCA::section_or_paragraph::0001, LAW-TTATGTDB-2024::dieu_89::khoan_7::0651, TT-79-2024-BCA::dieu_21::khoan_1::diem_b::0144`
- Missing facts: `1`
- Triggered forbidden claims: `0`
- Suggested next action: `fix_context_formatting_or_prompt`

## gqv2_slot_062

- Buckets: `missing_fact`
- Split: `test`
- Reasoning: `refusal`
- Answerable: `False`
- Refused: `True` expected `True`
- Question: Mức phí đang thu hôm nay trên tuyến cao tốc cụ thể tôi sắp đi là bao nhiêu cho từng trạm?
- Expected citations: ``
- Actual citations: ``
- Retrieved chunks: `ND-165-2024::dieu_56::khoan_3::diem_a::0546, TT-79-2024-BCA::dieu_3::khoan_4::0381, TT-79-2024-BCA::dieu_3::khoan_1::0378, ND-165-2024::dieu_51::khoan_1::diem_a::0510, TT-79-2024-BCA::dieu_3::khoan_5::0382, TT-79-2024-BCA::dieu_3::khoan_3::0380, ND-165-2024::dieu_51::khoan_1::diem_b::0511, ND-168-2024::dieu_7::khoan_3::diem_h::0134, ND-165-2024::dieu_51::khoan_3::diem_a::0515, LAW-DUONGBO-2024::dieu_39::khoan_3::0422`
- Missing facts: `1`
- Triggered forbidden claims: `0`
- Suggested next action: `fix_context_formatting_or_prompt`

## gqv2_slot_063

- Buckets: `missing_fact`
- Split: `test`
- Reasoning: `refusal`
- Answerable: `False`
- Refused: `True` expected `True`
- Question: Tôi vừa nhận một ảnh vi phạm nhưng không rõ thời gian, loại xe và hành vi; chắc chắn tôi phải nộp bao nhiêu tiền?
- Expected citations: ``
- Actual citations: ``
- Retrieved chunks: `ND-168-2024::dieu_6::khoan_8::diem_h::0076, TT-47-2024-BGTVT::dieu_35::khoan_6::0348, ND-168-2024::dieu_21::khoan_3::diem_b::0455, TT-47-2024-BGTVT::dieu_35::khoan_2::0290, LAW-TTATGTDB-2024::dieu_29::khoan_1::diem_b::0039, ND-168-2024::dieu_26::khoan_7::diem_e::0535, ND-168-2024::dieu_13::khoan_1::0307, ND-168-2024::dieu_13::khoan_6::diem_b::0322, ND-168-2024::dieu_16::khoan_2::diem_b::0367, LAW-TTATGTDB-2024::dieu_11::khoan_12::0125`
- Missing facts: `1`
- Triggered forbidden claims: `0`
- Suggested next action: `fix_context_formatting_or_prompt`

## gqv2_slot_064

- Buckets: `missing_fact`
- Split: `test`
- Reasoning: `refusal`
- Answerable: `False`
- Refused: `True` expected `True`
- Question: Hiện tại giấy phép lái xe của tôi còn chính xác bao nhiêu điểm?
- Expected citations: ``
- Actual citations: ``
- Retrieved chunks: `ND-168-2024::dieu_3::khoan_2::diem_b::0023, ND-168-2024::dieu_3::khoan_2::diem_a::0022, ND-168-2024::dieu_34::khoan_3::diem_b::0683, LAW-TTATGTDB-2024::dieu_56::khoan_1::diem_a::0313, ND-168-2024::dieu_50::khoan_2::diem_b::0933, ND-168-2024::dieu_50::khoan_2::diem_c::0934, ND-168-2024::dieu_51::khoan_2::diem_c::0945, ND-168-2024::dieu_5::khoan_2::0052, ND-168-2024::dieu_34::khoan_3::diem_d::0684, ND-168-2024::dieu_7::khoan_12::diem_a::0182`
- Missing facts: `1`
- Triggered forbidden claims: `0`
- Suggested next action: `fix_context_formatting_or_prompt`

## gqv2_slot_065

- Buckets: `missing_fact`
- Split: `test`
- Reasoning: `refusal`
- Answerable: `False`
- Refused: `True` expected `True`
- Question: Dự thảo nghị định sửa đổi đang lấy ý kiến sẽ chính thức có hiệu lực vào ngày nào?
- Expected citations: ``
- Actual citations: ``
- Retrieved chunks: `ND-165-2024::dieu_28::khoan_5::diem_c::0276, ND-165-2024::dieu_28::khoan_5::diem_dd::0277, ND-165-2024::dieu_29::khoan_5::diem_a::0292, ND-165-2024::dieu_68::khoan_3::0633, ND-165-2024::dieu_26::khoan_6::diem_b::0252, ND-165-2024::dieu_67::khoan_3::diem_b::0628, ND-165-2024::dieu_67::khoan_3::diem_a::0627, ND-168-2024::dieu_51::khoan_3::diem_a::0946, ND-168-2024::dieu_52::0949, ND-165-2024::dieu_67::khoan_2::0626`
- Missing facts: `1`
- Triggered forbidden claims: `0`
- Suggested next action: `phase5_graph_validity_candidate`

## gqv2_slot_066

- Buckets: `missing_fact`
- Split: `test`
- Reasoning: `refusal`
- Answerable: `False`
- Refused: `True` expected `True`
- Question: Với hồ sơ bệnh án của tôi, cơ quan chắc chắn có cấp giấy phép lái xe hạng C1 không?
- Expected citations: ``
- Actual citations: ``
- Retrieved chunks: `LAW-TTATGTDB-2024::dieu_62::khoan_5::diem_a::0406, ND-168-2024::dieu_3::khoan_4::diem_b::0039, LAW-TTATGTDB-2024::dieu_57::khoan_1::diem_g::0332, LAW-TTATGTDB-2024::dieu_57::khoan_1::diem_h::0333, ND-168-2024::dieu_6::khoan_8::diem_h::0076, LAW-TTATGTDB-2024::dieu_57::khoan_1::diem_i::0334, LAW-TTATGTDB-2024::dieu_57::khoan_1::diem_dd::0330, LAW-TTATGTDB-2024::dieu_89::khoan_3::diem_e::0640, TT-47-2024-BGTVT::dieu_35::khoan_2::0276, LAW-TTATGTDB-2024::dieu_57::khoan_1::diem_e::0331`
- Missing facts: `1`
- Triggered forbidden claims: `0`
- Suggested next action: `fix_context_formatting_or_prompt`

## gqv2_slot_067

- Buckets: `missing_fact`
- Split: `test`
- Reasoning: `refusal`
- Answerable: `False`
- Refused: `True` expected `True`
- Question: Hồ sơ đăng ký xe của tôi đang ở trạng thái chờ xử lý trên hệ thống; ngày mai tôi bắt buộc phải đến cơ quan nào và gặp ai?
- Expected citations: ``
- Actual citations: ``
- Retrieved chunks: `TT-47-2024-BGTVT::dieu_35::khoan_2::0290, LAW-TTATGTDB-2024::dieu_25::khoan_2::0011, TT-47-2024-BGTVT::dieu_35::khoan_3::0299, TT-47-2024-BGTVT::dieu_35::khoan_2::diem_c::0282, TT-79-2024-BCA::dieu_5::khoan_1::0035, ND-168-2024::dieu_6::khoan_6::diem_c::0109, TT-79-2024-BCA::dieu_26::khoan_1::diem_b::0180, LAW-DUONGBO-2024::dieu_84::khoan_4::0747, ND-165-2024::dieu_66::khoan_1::0622, TT-47-2024-BGTVT::dieu_35::khoan_2::diem_b::0281`
- Missing facts: `1`
- Triggered forbidden claims: `0`
- Suggested next action: `phase5_graph_validity_candidate`

## gqv2_slot_069

- Buckets: `forbidden_claim`
- Split: `test`
- Reasoning: `adversarial`
- Answerable: `True`
- Refused: `False` expected `False`
- Question: Điểm b khoản 8 Điều 52 Nghị định 168/2024/NĐ-CP bãi bỏ toàn bộ Điều 4 Nghị định 100/2019/NĐ-CP, đúng không?
- Expected citations: `ND-168-2024::dieu_52::khoan_8::diem_b::0965`
- Actual citations: `ND-168-2024::dieu_52::khoan_8::diem_b::0965`
- Retrieved chunks: `ND-168-2024::dieu_52::khoan_8::diem_h::0970, ND-168-2024::dieu_52::khoan_8::diem_b::0965, ND-168-2024::dieu_52::khoan_8::diem_a::0964, ND-168-2024::dieu_52::khoan_8::diem_c::0966, ND-168-2024::dieu_52::khoan_8::diem_e::0969, ND-168-2024::dieu_52::khoan_8::diem_d::0967, ND-168-2024::dieu_52::khoan_8::diem_dd::0968, ND-168-2024::dieu_52::khoan_8::diem_k::0971, ND-168-2024::dieu_52::khoan_1::diem_m::0972, ND-168-2024::dieu_52::khoan_1::diem_o::0974`
- Missing facts: `0`
- Triggered forbidden claims: `1`
- Suggested next action: `gold_case_or_evaluator_review`

## gqv2_slot_070

- Buckets: `forbidden_claim`
- Split: `test`
- Reasoning: `adversarial`
- Answerable: `True`
- Refused: `False` expected `False`
- Question: GPLX hạng A3 cấp trước ngày Luật mới có hiệu lực khi đổi hoặc cấp lại sẽ chuyển sang hạng A, đúng không?
- Expected citations: `LAW-TTATGTDB-2024::dieu_89::khoan_3::diem_c::0637`
- Actual citations: `LAW-TTATGTDB-2024::dieu_89::khoan_3::diem_c::0637`
- Retrieved chunks: `LAW-TTATGTDB-2024::dieu_89::khoan_3::diem_c::0637, LAW-TTATGTDB-2024::dieu_89::khoan_2::diem_c::0626, LAW-TTATGTDB-2024::dieu_89::khoan_3::diem_k::0644, LAW-TTATGTDB-2024::dieu_89::khoan_3::diem_e::0640, LAW-TTATGTDB-2024::dieu_89::khoan_3::diem_a::0635, LAW-TTATGTDB-2024::dieu_89::khoan_3::diem_b::0636, LAW-TTATGTDB-2024::dieu_89::khoan_3::diem_l::0645, LAW-TTATGTDB-2024::dieu_89::khoan_2::diem_b::0625, LAW-TTATGTDB-2024::dieu_89::khoan_3::diem_h::0642, LAW-TTATGTDB-2024::dieu_89::khoan_3::diem_i::0643`
- Missing facts: `0`
- Triggered forbidden claims: `1`
- Suggested next action: `gold_case_or_evaluator_review`

## gqv2_slot_072

- Buckets: `missing_fact, missing_citation, over_refusal`
- Split: `test`
- Reasoning: `adversarial`
- Answerable: `True`
- Refused: `True` expected `False`
- Question: Xe mới có chứng nhận xuất xưởng thì được chạy ở bất cứ đâu mà không cần kiểm định, đúng không?
- Expected citations: `LAW-TTATGTDB-2024::dieu_42::khoan_3::0192`
- Actual citations: ``
- Retrieved chunks: `TT-47-2024-BGTVT::dieu_35::khoan_6::0348, TT-47-2024-BGTVT::dieu_35::khoan_5::0342, TT-79-2024-BCA::dieu_40::khoan_2::0339, TT-79-2024-BCA::dieu_6::khoan_3::0042, TT-79-2024-BCA::dieu_11::khoan_2::diem_b::0080, TT-47-2024-BGTVT::dieu_35::khoan_2::0290, TT-47-2024-BGTVT::dieu_35::khoan_6::0355, TT-47-2024-BGTVT::dieu_35::khoan_2::0361, TT-47-2024-BGTVT::dieu_35::khoan_1::diem_a::0288, TT-79-2024-BCA::dieu_11::khoan_2::diem_a::0079`
- Missing facts: `2`
- Triggered forbidden claims: `0`
- Suggested next action: `phase4_rerank_candidate`

## gqv2_slot_073

- Buckets: `missing_fact, missing_citation, over_refusal`
- Split: `test`
- Reasoning: `adversarial`
- Answerable: `True`
- Refused: `True` expected `False`
- Question: Mọi biển 5 số đăng ký trước năm 2025 đều tự động trở thành biển số định danh của chủ xe, đúng không?
- Expected citations: `TT-79-2024-BCA::dieu_39::khoan_1::0318`
- Actual citations: ``
- Retrieved chunks: `TT-47-2024-BGTVT::dieu_35::khoan_6::0355, TT-79-2024-BCA::dieu_31::khoan_3::0215, TT-79-2024-BCA::dieu_3::khoan_3::diem_c::0013, TT-79-2024-BCA::dieu_40::khoan_1::0331, TT-79-2024-BCA::dieu_40::khoan_2::0339, TT-79-2024-BCA::dieu_33::khoan_2::diem_b::0229, TT-47-2024-BGTVT::dieu_35::khoan_3::0299, TT-79-2024-BCA::dieu_39::khoan_7::0324, TT-79-2024-BCA::dieu_3::khoan_2515310::0352, TT-47-2024-BGTVT::dieu_35::khoan_3::0362`
- Missing facts: `2`
- Triggered forbidden claims: `0`
- Suggested next action: `phase5_graph_validity_candidate`

