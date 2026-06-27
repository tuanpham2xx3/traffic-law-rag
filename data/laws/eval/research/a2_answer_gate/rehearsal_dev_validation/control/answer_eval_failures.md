# Gold v2 answer evaluation failures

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
- Retrieved chunks: `LAW-TTATGTDB-2024::dieu_57::khoan_8::diem_b::0354, LAW-TTATGTDB-2024::dieu_71::khoan_1::diem_c::0478, LAW-TTATGTDB-2024::dieu_71::khoan_1::diem_b::0477, LAW-TTATGTDB-2024::dieu_65::khoan_6::diem_c::0445, LAW-TTATGTDB-2024::dieu_66::khoan_2::0451, LAW-TTATGTDB-2024::dieu_65::khoan_5::diem_a::0438, LAW-TTATGTDB-2024::dieu_71::khoan_1::diem_a::0476, LAW-TTATGTDB-2024::dieu_25::khoan_1::diem_c::0009, LAW-TTATGTDB-2024::dieu_55::khoan_3::diem_a::0307, LAW-TTATGTDB-2024::dieu_65::khoan_6::diem_d::0446`
- Missing facts: `2`
- Triggered forbidden claims: `0`
- Suggested next action: `phase4_rerank_candidate`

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
- Retrieved chunks: `ND-168-2024::dieu_18::khoan_4::diem_b::0394, ND-168-2024::dieu_18::khoan_2::diem_b::0387, ND-168-2024::dieu_18::khoan_2::diem_a::0386, ND-168-2024::dieu_18::khoan_1::0410, LAW-TTATGTDB-2024::dieu_56::khoan_1::diem_d::0316, LAW-TTATGTDB-2024::dieu_56::khoan_2::diem_dd::0321, ND-168-2024::dieu_6::khoan_6::diem_c::0109, ND-168-2024::dieu_8::khoan_6::diem_b::0210, ND-168-2024::dieu_47::khoan_8::diem_b::0906, ND-168-2024::dieu_47::khoan_1::diem_t::0890`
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
- Retrieved chunks: `ND-165-2024::dieu_18::khoan_2::diem_a::0142, ND-165-2024::dieu_38::khoan_2::diem_a::0390, ND-165-2024::dieu_37::khoan_3::diem_b::0383, ND-165-2024::dieu_40::khoan_3::diem_c::0407, ND-165-2024::dieu_45::khoan_1::diem_b::0451, ND-165-2024::dieu_70::khoan_2::0647, ND-165-2024::section_or_paragraph::0001, ND-165-2024::dieu_45::khoan_1::diem_d::0453, ND-165-2024::dieu_18::khoan_2::diem_a::0146, ND-165-2024::dieu_16::khoan_3::diem_a::0124`
- Missing facts: `1`
- Triggered forbidden claims: `0`
- Suggested next action: `fix_context_formatting_or_prompt`

## gqv2_val_tt79_old_registration_forms_until_2025

- Buckets: `missing_fact, missing_citation, over_refusal`
- Split: `dev`
- Reasoning: `temporal`
- Answerable: `True`
- Refused: `True` expected `False`
- Question: Chứng nhận chất lượng an toàn kỹ thuật và bảo vệ môi trường được cấp trước ngày Luật Trật tự, an toàn giao thông đường bộ 2024 có hiệu lực còn giá trị đến khi nào?
- Expected citations: `LAW-TTATGTDB-2024::dieu_89::khoan_6::0650`
- Actual citations: ``
- Retrieved chunks: `LAW-DUONGBO-2024::dieu_83::khoan_2::0739, LAW-DUONGBO-2024::dieu_77::khoan_2::0702, LAW-DUONGBO-2024::dieu_20::khoan_3::diem_a::0191, LAW-DUONGBO-2024::dieu_35::khoan_7::diem_a::0384, LAW-DUONGBO-2024::dieu_19::khoan_2::0176, LAW-DUONGBO-2024::dieu_23::khoan_8::diem_b::0249, LAW-DUONGBO-2024::dieu_35::khoan_7::diem_b::0385, LAW-DUONGBO-2024::dieu_20::khoan_4::diem_c::0197, LAW-DUONGBO-2024::dieu_20::khoan_4::diem_d::0198, LAW-DUONGBO-2024::dieu_2::khoan_5::0008`
- Missing facts: `1`
- Triggered forbidden claims: `0`
- Suggested next action: `phase5_graph_validity_candidate`

## gqv2_val_driver_license_expired_not_effective

- Buckets: `missing_fact, missing_citation, over_refusal`
- Split: `dev`
- Reasoning: `temporal`
- Answerable: `True`
- Refused: `True` expected `False`
- Question: GPLX hạng A3 cấp trước ngày Luật Trật tự, an toàn giao thông đường bộ 2024 có hiệu lực, nếu chưa đổi hoặc cấp lại, được tiếp tục điều khiển những xe nào?
- Expected citations: `LAW-TTATGTDB-2024::dieu_89::khoan_2::diem_c::0626`
- Actual citations: ``
- Retrieved chunks: `LAW-DUONGBO-2024::dieu_86::khoan_1::0753, LAW-DUONGBO-2024::dieu_86::khoan_2::0754, LAW-DUONGBO-2024::dieu_84::khoan_3::diem_b::0745, LAW-DUONGBO-2024::dieu_85::khoan_3::0751, LAW-DUONGBO-2024::dieu_84::khoan_4::0747, LAW-DUONGBO-2024::dieu_84::khoan_3::diem_a::0744, LAW-DUONGBO-2024::dieu_44::khoan_1::0451, LAW-DUONGBO-2024::dieu_6::khoan_2::0040, LAW-DUONGBO-2024::dieu_83::khoan_2::0739, LAW-DUONGBO-2024::dieu_84::khoan_1::0742`
- Missing facts: `1`
- Triggered forbidden claims: `0`
- Suggested next action: `phase5_graph_validity_candidate`

## gqv2_val_vehicle_registration_expired_exchange

- Buckets: `missing_fact, missing_citation, over_refusal`
- Split: `dev`
- Reasoning: `temporal`
- Answerable: `True`
- Refused: `True` expected `False`
- Question: Khi xe hết niên hạn, hư hỏng không sử dụng được hoặc chuyển quyền sở hữu, chủ xe được giữ số biển số định danh trong bao lâu và quá hạn thì xử lý thế nào?
- Expected citations: `LAW-TTATGTDB-2024::dieu_36::khoan_3::diem_b::0125`
- Actual citations: ``
- Retrieved chunks: `TT-79-2024-BCA::dieu_3::khoan_3::diem_c::0013, TT-79-2024-BCA::dieu_26::khoan_1::diem_b::0176, TT-79-2024-BCA::dieu_6::khoan_6::0047, TT-79-2024-BCA::dieu_26::khoan_1::diem_c::0177, TT-79-2024-BCA::dieu_26::khoan_1::diem_b::0180, TT-79-2024-BCA::dieu_6::khoan_5::diem_b::0045, TT-79-2024-BCA::dieu_26::khoan_1::diem_c::0181, TT-79-2024-BCA::dieu_3::0350, TT-79-2024-BCA::dieu_25::khoan_2::0169, TT-79-2024-BCA::dieu_26::khoan_1::diem_d::0178`
- Missing facts: `2`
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
- Retrieved chunks: `TT-79-2024-BCA::section_or_paragraph::0001, TT-79-2024-BCA::dieu_33::khoan_7::diem_a::0239, TT-79-2024-BCA::dieu_3::0348, TT-79-2024-BCA::dieu_11::khoan_3::diem_a::0082, TT-79-2024-BCA::dieu_3::0351, TT-79-2024-BCA::dieu_11::khoan_3::diem_b::0083, TT-79-2024-BCA::dieu_40::khoan_2::0339, TT-79-2024-BCA::dieu_6::khoan_5::diem_b::0045, TT-79-2024-BCA::dieu_22::khoan_3::diem_c::0153, TT-79-2024-BCA::dieu_26::khoan_1::diem_c::0177`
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

## gqv2_new_dev_002_mortgaged_vehicle_registration_copy

- Buckets: `missing_fact, missing_citation, over_refusal`
- Split: `dev`
- Reasoning: `single_hop`
- Answerable: `True`
- Refused: `True` expected `False`
- Question: Xe đang được thế chấp tại ngân hàng thì người lái có được mang bản sao chứng nhận đăng ký xe thay bản gốc không, và phải kèm giấy tờ gì?
- Expected citations: `LAW-TTATGTDB-2024::dieu_56::khoan_1::diem_a::0313`
- Actual citations: ``
- Retrieved chunks: `TT-79-2024-BCA::dieu_33::khoan_7::diem_c::0241, TT-79-2024-BCA::dieu_33::khoan_6::0238, TT-79-2024-BCA::dieu_22::khoan_3::diem_c::0153, TT-79-2024-BCA::dieu_3::0350, TT-79-2024-BCA::dieu_33::khoan_13::0253, TT-79-2024-BCA::dieu_10::khoan_3::diem_a::0072, TT-79-2024-BCA::dieu_32::khoan_3::diem_b::0221, TT-79-2024-BCA::dieu_33::khoan_7::diem_b::0240, TT-79-2024-BCA::dieu_17::khoan_1::diem_a::0116, TT-79-2024-BCA::dieu_40::khoan_2::0339`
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
- Retrieved chunks: `LAW-DUONGBO-2024::dieu_84::khoan_4::0747, LAW-DUONGBO-2024::dieu_83::khoan_2::0739, LAW-DUONGBO-2024::dieu_85::khoan_3::0751, LAW-DUONGBO-2024::dieu_78::khoan_2::diem_a::0708, LAW-DUONGBO-2024::dieu_86::khoan_1::0753, LAW-DUONGBO-2024::dieu_63::khoan_1::diem_a::0618, LAW-DUONGBO-2024::dieu_84::khoan_3::diem_a::0744, LAW-DUONGBO-2024::dieu_61::khoan_3::0604, LAW-DUONGBO-2024::dieu_84::khoan_3::diem_b::0745, LAW-DUONGBO-2024::dieu_8::khoan_4::diem_a::0059`
- Missing facts: `1`
- Triggered forbidden claims: `0`
- Suggested next action: `phase5_graph_validity_candidate`

## gqv2_new_dev_006_inspection_any_center

- Buckets: `missing_fact, missing_citation, over_refusal`
- Split: `dev`
- Reasoning: `single_hop`
- Answerable: `True`
- Refused: `True` expected `False`
- Question: Xe cơ giới có bắt buộc kiểm định tại cơ sở đăng kiểm ở nơi đăng ký xe không?
- Expected citations: `TT-47-2024-BGTVT::dieu_4::khoan_1::0024`
- Actual citations: ``
- Retrieved chunks: `TT-79-2024-BCA::dieu_33::khoan_19::0265, TT-79-2024-BCA::dieu_24::khoan_1::0162, TT-79-2024-BCA::dieu_26::khoan_1::diem_b::0180, TT-79-2024-BCA::dieu_40::khoan_2::0339, TT-79-2024-BCA::dieu_3::khoan_2::0010, TT-79-2024-BCA::dieu_26::khoan_1::diem_b::0173, TT-79-2024-BCA::dieu_14::khoan_2::diem_b::0098, TT-79-2024-BCA::dieu_3::0348, TT-79-2024-BCA::dieu_3::khoan_2::diem_a::0024, TT-79-2024-BCA::dieu_17::khoan_1::diem_a::0116`
- Missing facts: `1`
- Triggered forbidden claims: `0`
- Suggested next action: `phase4_rerank_candidate`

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
- Retrieved chunks: `TT-65-2024-BCA::dieu_5::khoan_1::diem_c::0015, TT-65-2024-BCA::dieu_5::khoan_1::diem_a::0013, TT-65-2024-BCA::dieu_7::khoan_3::diem_a::0036, TT-65-2024-BCA::dieu_6::khoan_5::diem_b::0030, TT-65-2024-BCA::section_or_paragraph::0001, TT-65-2024-BCA::dieu_7::khoan_3::diem_b::0037, TT-65-2024-BCA::dieu_8::khoan_4::0044, TT-65-2024-BCA::dieu_4::0009, TT-65-2024-BCA::dieu_11::khoan_3::0055, TT-65-2024-BCA::dieu_8::khoan_7::0046`
- Missing facts: `1`
- Triggered forbidden claims: `0`
- Suggested next action: `phase4_rerank_candidate`

## gqv2_new_dev_014_driver_documents_and_eligibility

- Buckets: `missing_fact, missing_citation, over_refusal`
- Split: `dev`
- Reasoning: `single_hop`
- Answerable: `True`
- Refused: `True` expected `False`
- Question: Người lái ô tô cần đáp ứng điều kiện chung nào về tuổi, sức khỏe, GPLX và phải mang giấy đăng ký xe ra sao?
- Expected citations: `LAW-TTATGTDB-2024::dieu_56::khoan_1::diem_a::0313`
- Actual citations: ``
- Retrieved chunks: `TT-79-2024-BCA::dieu_3::0350, TT-79-2024-BCA::dieu_3::0351, TT-79-2024-BCA::dieu_37::khoan_5::diem_e::0306, TT-79-2024-BCA::dieu_40::khoan_2::0339, TT-79-2024-BCA::dieu_3::khoan_1::0353, TT-79-2024-BCA::dieu_3::0349, TT-79-2024-BCA::dieu_3::0348, TT-79-2024-BCA::dieu_3::0347, TT-79-2024-BCA::dieu_26::khoan_1::diem_b::0180, TT-79-2024-BCA::dieu_3::khoan_3::0380`
- Missing facts: `2`
- Triggered forbidden claims: `0`
- Suggested next action: `phase4_rerank_candidate`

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

## gqv2_val_028_effective_action_roads

- Buckets: `missing_fact, missing_citation, over_refusal`
- Split: `validation`
- Reasoning: `multi_hop`
- Answerable: `True`
- Refused: `True` expected `False`
- Question: Nếu người trúng đấu giá biển số xe chết trước khi được cấp quyết định xác nhận và nếu họ chết sau khi đã được cấp quyết định nhưng chưa đăng ký xe thì điều kiện thời gian và cách xử lý tiền đã nộp khác nhau thế nào?
- Expected citations: `LAW-TTATGTDB-2024::dieu_38::khoan_1::diem_d::0140, LAW-TTATGTDB-2024::dieu_38::khoan_1::diem_dd::0141`
- Actual citations: ``
- Retrieved chunks: `TT-79-2024-BCA::dieu_33::khoan_7::diem_b::0240, TT-79-2024-BCA::dieu_32::khoan_3::diem_b::0221, TT-79-2024-BCA::dieu_33::khoan_7::diem_c::0241, TT-79-2024-BCA::dieu_3::0350, TT-79-2024-BCA::dieu_33::khoan_13::0253, TT-79-2024-BCA::dieu_31::khoan_2::0214, TT-79-2024-BCA::dieu_33::khoan_7::diem_a::0239, TT-79-2024-BCA::dieu_3::khoan_3::diem_c::0013, TT-79-2024-BCA::dieu_33::khoan_12::diem_b::0252, TT-79-2024-BCA::dieu_28::khoan_2::diem_c::0187`
- Missing facts: `2`
- Triggered forbidden claims: `0`
- Suggested next action: `phase5_graph_validity_candidate`

## gqv2_val_034_old_b1_transition_exchange

- Buckets: `missing_fact, missing_citation, over_refusal`
- Split: `validation`
- Reasoning: `multi_hop`
- Answerable: `True`
- Refused: `True` expected `False`
- Question: GPLX hạng C cấp trước khi Luật Trật tự, an toàn giao thông đường bộ 2024 có hiệu lực được dùng cho những xe nào nếu chưa đổi; khi người có giấy phép yêu cầu đổi hoặc cấp lại thì giấy phép và chứng chỉ được xử lý ra sao?
- Expected citations: `LAW-TTATGTDB-2024::dieu_89::khoan_2::diem_h::0631, LAW-TTATGTDB-2024::dieu_89::khoan_3::diem_g::0641`
- Actual citations: ``
- Retrieved chunks: `LAW-DUONGBO-2024::dieu_86::khoan_1::0753, LAW-DUONGBO-2024::dieu_78::khoan_2::diem_a::0708, LAW-DUONGBO-2024::dieu_21::khoan_3::diem_c::0207, LAW-DUONGBO-2024::dieu_84::khoan_3::diem_b::0745, LAW-DUONGBO-2024::dieu_64::khoan_2::diem_b::0626, LAW-DUONGBO-2024::dieu_83::khoan_2::0739, LAW-DUONGBO-2024::dieu_63::khoan_1::diem_a::0618, LAW-DUONGBO-2024::dieu_84::khoan_4::0747, LAW-DUONGBO-2024::dieu_33::khoan_2::diem_c::0356, LAW-DUONGBO-2024::dieu_8::khoan_4::diem_a::0059`
- Missing facts: `2`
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

## gqv2_val_038_zero_points_recovery_process

- Buckets: `missing_fact, missing_citation, over_refusal`
- Split: `validation`
- Reasoning: `multi_hop`
- Answerable: `True`
- Refused: `True` expected `False`
- Question: Người bị trừ hết điểm giấy phép lái xe phải chờ bao lâu mới được kiểm tra, điều kiện nào để phục hồi đủ 12 điểm và dữ liệu được cập nhật ra sao?
- Expected citations: `LAW-TTATGTDB-2024::dieu_58::khoan_3::0361, ND-168-2024::dieu_51::khoan_3::diem_a::0946`
- Actual citations: ``
- Retrieved chunks: `TT-65-2024-BCA::dieu_5::khoan_1::diem_a::0013, TT-65-2024-BCA::dieu_6::khoan_5::diem_a::0029, TT-65-2024-BCA::dieu_6::khoan_5::diem_b::0030, TT-65-2024-BCA::dieu_1::0002, TT-65-2024-BCA::dieu_11::khoan_3::0055, TT-65-2024-BCA::dieu_5::khoan_1::diem_b::0014, TT-65-2024-BCA::section_or_paragraph::0001, TT-65-2024-BCA::dieu_3::0008, TT-65-2024-BCA::dieu_8::khoan_7::0046, TT-65-2024-BCA::dieu_7::khoan_3::diem_b::0037`
- Missing facts: `2`
- Triggered forbidden claims: `0`
- Suggested next action: `phase5_graph_validity_candidate`

## gqv2_val_039_effective_dates_law_exception

- Buckets: `missing_fact, missing_citation, over_refusal`
- Split: `validation`
- Reasoning: `multi_hop`
- Answerable: `True`
- Refused: `True` expected `False`
- Question: Luật Trật tự, an toàn giao thông đường bộ 2024 có hiệu lực chung từ ngày nào, và quy định tại khoản 3 Điều 10 có cùng ngày hiệu lực không?
- Expected citations: `LAW-TTATGTDB-2024::dieu_88::khoan_1::0618, LAW-TTATGTDB-2024::dieu_88::khoan_2::0619`
- Actual citations: ``
- Retrieved chunks: `LAW-DUONGBO-2024::dieu_85::khoan_3::0751, LAW-DUONGBO-2024::dieu_85::khoan_2::0750, LAW-DUONGBO-2024::dieu_85::khoan_1::0749, LAW-DUONGBO-2024::dieu_86::khoan_2::0754, LAW-DUONGBO-2024::dieu_23::khoan_8::diem_b::0249, LAW-DUONGBO-2024::dieu_86::khoan_1::0753, LAW-DUONGBO-2024::dieu_10::khoan_3::0078, LAW-DUONGBO-2024::dieu_56::khoan_3::0540, LAW-DUONGBO-2024::dieu_84::khoan_4::0747, LAW-DUONGBO-2024::dieu_44::khoan_1::0451`
- Missing facts: `2`
- Triggered forbidden claims: `0`
- Suggested next action: `phase5_graph_validity_candidate`

## gqv2_val_041_old_a1_optional_exchange

- Buckets: `missing_fact, missing_citation, over_refusal`
- Split: `validation`
- Reasoning: `multi_hop`
- Answerable: `True`
- Refused: `True` expected `False`
- Question: Hai mốc 30 ngày đối với việc thay đổi thông tin hoặc cải tạo xe và việc chuyển quyền sở hữu xe được tính từ đâu, và chủ xe phải thực hiện thủ tục gì trong từng trường hợp?
- Expected citations: `TT-79-2024-BCA::dieu_6::khoan_4::0043, TT-79-2024-BCA::dieu_6::khoan_5::diem_b::0045`
- Actual citations: ``
- Retrieved chunks: `ND-165-2024::dieu_28::khoan_5::diem_c::0276, ND-165-2024::dieu_28::khoan_5::diem_dd::0277, ND-165-2024::dieu_29::khoan_7::0298, ND-165-2024::dieu_37::khoan_4::diem_b::0385, ND-165-2024::dieu_56::khoan_3::diem_a::0546, ND-165-2024::dieu_37::khoan_4::diem_c::0386, ND-165-2024::dieu_21::khoan_6::diem_b::0190, ND-165-2024::dieu_69::khoan_1::0636, ND-165-2024::dieu_29::khoan_5::diem_a::0292, ND-165-2024::dieu_29::khoan_5::diem_c::0294`
- Missing facts: `2`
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
- Retrieved chunks: `TT-47-2024-BGTVT::dieu_34::0263, TT-47-2024-BGTVT::dieu_35::khoan_2::0276, TT-47-2024-BGTVT::dieu_35::khoan_2::0290, TT-47-2024-BGTVT::dieu_35::khoan_2::0368, TT-47-2024-BGTVT::dieu_35::khoan_2::diem_a::0280, TT-47-2024-BGTVT::dieu_35::khoan_12::0309, TT-47-2024-BGTVT::dieu_35::khoan_2::diem_c::0282, TT-47-2024-BGTVT::dieu_35::khoan_2::diem_b::0281, TT-47-2024-BGTVT::dieu_35::khoan_1::diem_b::0289, TT-47-2024-BGTVT::dieu_35::khoan_3::0362`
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
- Retrieved chunks: `LAW-DUONGBO-2024::dieu_85::khoan_3::0751, LAW-DUONGBO-2024::dieu_84::khoan_4::0747, LAW-DUONGBO-2024::dieu_84::khoan_3::diem_b::0745, LAW-DUONGBO-2024::dieu_85::khoan_1::0749, LAW-DUONGBO-2024::dieu_86::khoan_1::0753, LAW-DUONGBO-2024::dieu_23::khoan_8::diem_b::0249, LAW-DUONGBO-2024::dieu_23::khoan_3::diem_b::0234, LAW-DUONGBO-2024::dieu_86::khoan_2::0754, LAW-DUONGBO-2024::dieu_84::khoan_2::0743, LAW-DUONGBO-2024::dieu_8::khoan_4::diem_a::0059`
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
- Retrieved chunks: `LAW-TTATGTDB-2024::dieu_89::khoan_4::0648, LAW-TTATGTDB-2024::dieu_89::khoan_2::diem_i::0632, LAW-TTATGTDB-2024::dieu_89::khoan_2::diem_a::0624, LAW-TTATGTDB-2024::dieu_89::khoan_2::diem_g::0630, LAW-TTATGTDB-2024::dieu_89::khoan_2::diem_d::0627, LAW-TTATGTDB-2024::dieu_89::khoan_2::diem_e::0629, LAW-TTATGTDB-2024::dieu_89::khoan_3::diem_k::0644, LAW-TTATGTDB-2024::dieu_89::khoan_3::diem_e::0640, LAW-TTATGTDB-2024::dieu_89::khoan_7::0651, LAW-TTATGTDB-2024::dieu_89::khoan_3::diem_b::0636`
- Missing facts: `1`
- Triggered forbidden claims: `0`
- Suggested next action: `phase5_graph_validity_candidate`

