# Phase 4 reranker/graph failures

Best variant: `bm25_baseline`

## dev::gqv2_ret_tt79_registration_recall_procedure

- Category: `uncategorized`
- Query: `Khi làm thủ tục thu hồi chứng nhận đăng ký xe và biển số xe, chủ xe có thể kê khai ở đâu và phải làm gì tiếp theo?`
- Expected docs: `TT-79-2024-BCA`
- Relevant chunks: `TT-79-2024-BCA::dieu_17::khoan_1::diem_a::0116`
- Matched docs: `TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA`
- Matched chunks: `TT-79-2024-BCA::dieu_26::khoan_2::diem_a::0174, TT-79-2024-BCA::dieu_6::khoan_5::diem_b::0045, TT-79-2024-BCA::dieu_26::khoan_1::diem_d::0178, TT-79-2024-BCA::dieu_26::khoan_1::diem_c::0181, TT-79-2024-BCA::dieu_26::khoan_1::diem_b::0176, TT-79-2024-BCA::dieu_6::khoan_5::diem_a::0044, TT-79-2024-BCA::dieu_26::khoan_1::diem_b::0180, TT-79-2024-BCA::dieu_26::khoan_1::diem_c::0177, TT-79-2024-BCA::dieu_6::khoan_4::0043, TT-79-2024-BCA::dieu_26::khoan_1::diem_a::0179`
- Relevant chunk recall: `0.000`

## dev::gqv2_ret_tt65_car_restore_points

- Category: `uncategorized`
- Query: `GPLX ô tô bị trừ hết điểm phải đạt những nội dung kiểm tra nào để phục hồi điểm, và các mốc đạt lý thuyết/mô phỏng được quy định ra sao?`
- Expected docs: `TT-65-2024-BCA`
- Relevant chunks: `TT-65-2024-BCA::dieu_6::khoan_3::diem_c::0024, TT-65-2024-BCA::dieu_6::khoan_3::diem_d::0025, TT-65-2024-BCA::dieu_6::khoan_3::diem_dd::0026, TT-65-2024-BCA::dieu_6::khoan_3::diem_e::0027, TT-65-2024-BCA::dieu_6::khoan_4::0028, TT-65-2024-BCA::dieu_6::khoan_5::diem_b::0030`
- Matched docs: `TT-65-2024-BCA, TT-65-2024-BCA, TT-65-2024-BCA, TT-65-2024-BCA, TT-65-2024-BCA, TT-65-2024-BCA, TT-65-2024-BCA, TT-65-2024-BCA, TT-65-2024-BCA, TT-65-2024-BCA`
- Matched chunks: `TT-65-2024-BCA::dieu_6::khoan_5::diem_b::0030, TT-65-2024-BCA::dieu_6::khoan_5::diem_a::0029, TT-65-2024-BCA::dieu_11::khoan_3::0055, TT-65-2024-BCA::dieu_6::khoan_4::0028, TT-65-2024-BCA::dieu_6::khoan_1::diem_a::0018, TT-65-2024-BCA::dieu_6::khoan_2::diem_b::0021, TT-65-2024-BCA::dieu_6::khoan_3::diem_e::0027, TT-65-2024-BCA::dieu_6::khoan_3::diem_c::0024, TT-65-2024-BCA::dieu_6::khoan_3::diem_d::0025, TT-65-2024-BCA::dieu_6::khoan_3::diem_b::0023`
- Relevant chunk recall: `0.833`

## dev::gqv2_ret_law_ttatgtdb_stop_vehicle_definition

- Category: `uncategorized`
- Query: `Dừng xe được định nghĩa thế nào và người lái phải tuân thủ điều gì khi dừng xe theo Luật Trật tự, an toàn giao thông đường bộ?`
- Expected docs: `LAW-TTATGTDB-2024`
- Relevant chunks: `LAW-TTATGTDB-2024::dieu_18::khoan_1::0180`
- Matched docs: `LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, ND-168-2024, LAW-TTATGTDB-2024, ND-168-2024, ND-168-2024, ND-168-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, ND-168-2024`
- Matched chunks: `LAW-TTATGTDB-2024::dieu_57::khoan_8::diem_b::0354, LAW-TTATGTDB-2024::dieu_71::khoan_1::diem_b::0477, ND-168-2024::dieu_7::khoan_2::diem_e::0141, LAW-TTATGTDB-2024::dieu_71::khoan_1::diem_c::0478, ND-168-2024::dieu_6::khoan_2::diem_dd::0070, ND-168-2024::dieu_8::khoan_2::diem_c::0191, ND-168-2024::dieu_6::khoan_5::diem_d::0094, LAW-TTATGTDB-2024::dieu_3::khoan_1::0019, LAW-TTATGTDB-2024::dieu_25::khoan_1::diem_c::0009, ND-168-2024::dieu_6::khoan_3::diem_dd::0074`
- Relevant chunk recall: `0.000`

## dev::gqv2_ret_law_ttatgtdb_priority_vehicles

- Category: `uncategorized`
- Query: `Theo Luật Trật tự, an toàn giao thông đường bộ, xe ưu tiên gồm đầy đủ những loại nào?`
- Expected docs: `LAW-TTATGTDB-2024`
- Relevant chunks: `LAW-TTATGTDB-2024::dieu_27::khoan_1::0018`
- Matched docs: `LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024`
- Matched chunks: `LAW-TTATGTDB-2024::dieu_27::khoan_2::diem_d::0022, LAW-TTATGTDB-2024::dieu_27::khoan_2::diem_dd::0023, LAW-TTATGTDB-2024::dieu_27::khoan_2::diem_b::0020, LAW-TTATGTDB-2024::dieu_27::khoan_2::diem_c::0021, LAW-TTATGTDB-2024::dieu_27::khoan_2::diem_a::0019, LAW-TTATGTDB-2024::dieu_22::khoan_1::0216, LAW-TTATGTDB-2024::dieu_23::khoan_2::diem_d::0224, LAW-TTATGTDB-2024::dieu_4::khoan_6::0032, LAW-TTATGTDB-2024::dieu_7::khoan_1::diem_h::0053, LAW-TTATGTDB-2024::dieu_7::khoan_1::diem_i::0054`
- Relevant chunk recall: `0.000`

## dev::gqv2_mh_license_points_auto_restore_12_months

- Category: `uncategorized`
- Query: `Nếu GPLX chưa bị trừ hết điểm và 12 tháng không bị trừ thêm thì điểm được xử lý thế nào?`
- Expected docs: `LAW-TTATGTDB-2024`
- Relevant chunks: `LAW-TTATGTDB-2024::dieu_58::khoan_1::0359, LAW-TTATGTDB-2024::dieu_58::khoan_2::0360`
- Matched docs: `LAW-TTATGTDB-2024, ND-168-2024, ND-168-2024, ND-168-2024, ND-168-2024, ND-168-2024, LAW-TTATGTDB-2024, ND-168-2024, TT-65-2024-BCA, ND-168-2024`
- Matched chunks: `LAW-TTATGTDB-2024::dieu_58::khoan_2::0360, ND-168-2024::dieu_51::khoan_2::diem_a::0943, ND-168-2024::dieu_51::khoan_2::diem_c::0945, ND-168-2024::dieu_51::khoan_2::diem_b::0944, ND-168-2024::dieu_32::khoan_18::diem_dd::0646, ND-168-2024::dieu_12::khoan_15::0302, LAW-TTATGTDB-2024::dieu_58::khoan_3::0361, ND-168-2024::dieu_3::khoan_3::diem_e::0029, TT-65-2024-BCA::dieu_11::khoan_3::0055, ND-168-2024::dieu_26::khoan_12::0544`
- Relevant chunk recall: `0.500`

## dev::gqv2_mh_online_new_vehicle_registration_conditions

- Category: `uncategorized`
- Query: `Để đăng ký xe, pháp luật yêu cầu đồng thời những căn cứ nào về nguồn gốc xe, quyền sở hữu và nghĩa vụ tài chính?`
- Expected docs: `LAW-TTATGTDB-2024`
- Relevant chunks: `LAW-TTATGTDB-2024::dieu_39::khoan_1::diem_a::0147, LAW-TTATGTDB-2024::dieu_39::khoan_1::diem_b::0148, LAW-TTATGTDB-2024::dieu_39::khoan_1::diem_c::0149`
- Matched docs: `TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-65-2024-BCA, TT-79-2024-BCA, TT-65-2024-BCA, ND-168-2024, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA`
- Matched chunks: `TT-79-2024-BCA::section_or_paragraph::0001, TT-79-2024-BCA::dieu_3::0348, TT-79-2024-BCA::dieu_3::0351, TT-65-2024-BCA::dieu_7::khoan_3::diem_b::0037, TT-79-2024-BCA::dieu_33::khoan_7::diem_a::0239, TT-65-2024-BCA::section_or_paragraph::0001, ND-168-2024::section_or_paragraph::0001, TT-79-2024-BCA::dieu_40::khoan_2::0339, TT-79-2024-BCA::dieu_11::khoan_3::diem_a::0082, TT-79-2024-BCA::dieu_3::0350`
- Relevant chunk recall: `0.000`

## dev::gqv2_mh_motorbike_emission_over_5_years

- Category: `uncategorized`
- Query: `Vì sao xe mô tô, xe gắn máy không kiểm định toàn bộ an toàn kỹ thuật như ô tô, và chứng nhận kiểm định khí thải được cấp dưới dạng nào?`
- Expected docs: `LAW-TTATGTDB-2024, TT-47-2024-BGTVT`
- Relevant chunks: `LAW-TTATGTDB-2024::dieu_42::khoan_2::0191, TT-47-2024-BGTVT::dieu_27::khoan_3::diem_a::0229, TT-47-2024-BGTVT::dieu_27::khoan_3::diem_b::0230`
- Matched docs: `TT-47-2024-BGTVT, TT-47-2024-BGTVT, TT-47-2024-BGTVT, TT-47-2024-BGTVT, TT-47-2024-BGTVT, TT-47-2024-BGTVT, TT-47-2024-BGTVT, TT-47-2024-BGTVT, TT-47-2024-BGTVT, TT-47-2024-BGTVT`
- Matched chunks: `TT-47-2024-BGTVT::dieu_27::khoan_1::0226, TT-47-2024-BGTVT::dieu_28::khoan_2::diem_b::0234, TT-47-2024-BGTVT::dieu_27::khoan_2::diem_a::0227, TT-47-2024-BGTVT::dieu_27::khoan_2::diem_b::0228, TT-47-2024-BGTVT::dieu_27::khoan_3::diem_b::0230, TT-47-2024-BGTVT::dieu_27::khoan_3::diem_a::0229, TT-47-2024-BGTVT::dieu_28::khoan_1::0232, TT-47-2024-BGTVT::dieu_22::khoan_2::diem_b::0187, TT-47-2024-BGTVT::dieu_21::khoan_2::diem_b::0175, TT-47-2024-BGTVT::dieu_27::0225`
- Relevant chunk recall: `0.667`

## dev::gqv2_mh_tt79_transition_special_machinery_registration

- Category: `uncategorized`
- Query: `Luật Trật tự, an toàn giao thông đường bộ 2024 xử lý chuyển tiếp khác nhau thế nào đối với giấy đăng ký, biển số xe máy chuyên dùng đã cấp và việc đấu giá biển số ô tô đã thực hiện trước ngày Luật có hiệu lực?`
- Expected docs: `LAW-TTATGTDB-2024`
- Relevant chunks: `LAW-TTATGTDB-2024::dieu_89::khoan_5::0649, LAW-TTATGTDB-2024::dieu_89::khoan_7::0651`
- Matched docs: `TT-79-2024-BCA, LAW-TTATGTDB-2024, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA`
- Matched chunks: `TT-79-2024-BCA::dieu_39::khoan_7::0324, LAW-TTATGTDB-2024::dieu_89::khoan_7::0651, TT-79-2024-BCA::dieu_39::khoan_3::0320, TT-79-2024-BCA::dieu_26::khoan_1::diem_d::0178, TT-79-2024-BCA::dieu_28::khoan_2::diem_d::0188, TT-79-2024-BCA::dieu_32::khoan_3::diem_b::0221, TT-79-2024-BCA::dieu_32::khoan_3::diem_a::0220, TT-79-2024-BCA::dieu_39::khoan_2::0319, TT-79-2024-BCA::dieu_3::khoan_5::0382, TT-79-2024-BCA::dieu_33::khoan_2::diem_a::0228`
- Relevant chunk recall: `0.500`

## dev::gqv2_new_dev_003_old_license_continues

- Category: `uncategorized`
- Query: `Giấy phép lái xe được cấp trước khi Luật Trật tự, an toàn giao thông đường bộ 2024 có hiệu lực có phải đổi ngay không?`
- Expected docs: `LAW-TTATGTDB-2024`
- Relevant chunks: `LAW-TTATGTDB-2024::dieu_89::khoan_1::0623`
- Matched docs: `LAW-TTATGTDB-2024, ND-168-2024, ND-168-2024, LAW-TTATGTDB-2024, ND-168-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, ND-168-2024, LAW-TTATGTDB-2024`
- Matched chunks: `LAW-TTATGTDB-2024::dieu_89::khoan_2::diem_dd::0628, ND-168-2024::dieu_47::khoan_10::diem_c::0910, ND-168-2024::dieu_32::khoan_1::0632, LAW-TTATGTDB-2024::dieu_89::khoan_2::diem_e::0629, ND-168-2024::dieu_47::khoan_10::diem_b::0909, LAW-TTATGTDB-2024::dieu_89::khoan_2::diem_i::0632, LAW-TTATGTDB-2024::dieu_89::khoan_3::diem_dd::0639, LAW-TTATGTDB-2024::dieu_89::khoan_3::diem_d::0638, ND-168-2024::dieu_51::khoan_3::diem_a::0946, LAW-TTATGTDB-2024::dieu_89::khoan_2::diem_g::0630`
- Relevant chunk recall: `0.000`

## dev::gqv2_new_dev_010_road_infrastructure_components

- Category: `uncategorized`
- Query: `Theo định nghĩa về kết cấu hạ tầng đường bộ, bến xe, bãi đỗ xe, trạm dừng nghỉ và hành lang an toàn đường bộ có được tính là thành phần của kết cấu hạ tầng đường bộ không?`
- Expected docs: `LAW-DUONGBO-2024`
- Relevant chunks: `LAW-DUONGBO-2024::dieu_2::khoan_4::0007`
- Matched docs: `LAW-DUONGBO-2024, LAW-DUONGBO-2024, LAW-DUONGBO-2024, LAW-DUONGBO-2024, LAW-DUONGBO-2024, LAW-DUONGBO-2024, LAW-DUONGBO-2024, LAW-DUONGBO-2024, LAW-DUONGBO-2024, LAW-DUONGBO-2024`
- Matched chunks: `LAW-DUONGBO-2024::dieu_39::khoan_1::diem_b::0415, LAW-DUONGBO-2024::dieu_39::khoan_1::diem_dd::0418, LAW-DUONGBO-2024::dieu_39::khoan_1::diem_a::0414, LAW-DUONGBO-2024::dieu_39::khoan_1::diem_d::0417, LAW-DUONGBO-2024::dieu_39::khoan_5::0427, LAW-DUONGBO-2024::dieu_39::khoan_1::diem_c::0416, LAW-DUONGBO-2024::dieu_39::0413, LAW-DUONGBO-2024::dieu_39::khoan_3::0422, LAW-DUONGBO-2024::dieu_39::khoan_4::diem_c::0425, LAW-DUONGBO-2024::dieu_39::khoan_2::diem_a::0419`
- Relevant chunk recall: `0.000`

## dev::gqv2_new_dev_012_recovery_test_authorities

- Category: `uncategorized`
- Query: `Cơ quan nào có thẩm quyền kiểm tra kiến thức để phục hồi điểm GPLX?`
- Expected docs: `TT-65-2024-BCA`
- Relevant chunks: `TT-65-2024-BCA::dieu_4::khoan_1::0010, TT-65-2024-BCA::dieu_4::khoan_2::0011`
- Matched docs: `TT-65-2024-BCA, TT-65-2024-BCA, ND-168-2024, TT-65-2024-BCA, TT-65-2024-BCA, TT-65-2024-BCA, ND-168-2024, TT-65-2024-BCA, TT-65-2024-BCA, TT-65-2024-BCA`
- Matched chunks: `TT-65-2024-BCA::dieu_5::khoan_1::diem_c::0015, TT-65-2024-BCA::dieu_5::khoan_1::diem_a::0013, ND-168-2024::dieu_51::khoan_3::diem_a::0946, TT-65-2024-BCA::section_or_paragraph::0001, TT-65-2024-BCA::dieu_7::khoan_3::diem_a::0036, TT-65-2024-BCA::dieu_6::khoan_5::diem_b::0030, ND-168-2024::dieu_51::khoan_1::diem_b::0942, TT-65-2024-BCA::dieu_7::khoan_3::diem_b::0037, TT-65-2024-BCA::dieu_8::khoan_4::0044, TT-65-2024-BCA::dieu_4::0009`
- Relevant chunk recall: `0.000`

## dev::gqv2_new_dev_013_road_law_effective_date

- Category: `uncategorized`
- Query: `Luật Đường bộ 2024 nhìn chung có hiệu lực từ ngày nào?`
- Expected docs: `LAW-DUONGBO-2024`
- Relevant chunks: `LAW-DUONGBO-2024::dieu_85::khoan_1::0749`
- Matched docs: `TT-79-2024-BCA, ND-168-2024, ND-168-2024, ND-168-2024, ND-168-2024, LAW-TTATGTDB-2024, TT-79-2024-BCA, ND-168-2024, ND-168-2024, ND-168-2024`
- Matched chunks: `TT-79-2024-BCA::dieu_3::khoan_2::0010, ND-168-2024::dieu_8::khoan_3::diem_c::0196, ND-168-2024::dieu_6::khoan_8::diem_k::0077, ND-168-2024::dieu_8::khoan_4::diem_e::0202, ND-168-2024::dieu_7::khoan_3::diem_e::0133, LAW-TTATGTDB-2024::dieu_27::khoan_2::diem_b::0020, TT-79-2024-BCA::dieu_37::khoan_5::diem_e::0306, ND-168-2024::dieu_8::khoan_4::diem_d::0201, ND-168-2024::dieu_6::khoan_4::diem_e::0087, ND-168-2024::dieu_6::khoan_1::diem_j::0090`
- Relevant chunk recall: `0.000`

## dev::gqv2_new_dev_017_old_road_law_expiry

- Category: `uncategorized`
- Query: `Luật Giao thông đường bộ 2008 hết hiệu lực khi nào theo Luật Đường bộ 2024, và có ngoại lệ không?`
- Expected docs: `LAW-DUONGBO-2024`
- Relevant chunks: `LAW-DUONGBO-2024::dieu_85::khoan_1::0749, LAW-DUONGBO-2024::dieu_85::khoan_3::0751`
- Matched docs: `LAW-TTATGTDB-2024, LAW-DUONGBO-2024, ND-168-2024, TT-79-2024-BCA, ND-168-2024, ND-168-2024, ND-168-2024, ND-168-2024, TT-79-2024-BCA, ND-168-2024`
- Matched chunks: `LAW-TTATGTDB-2024::dieu_88::khoan_3::0620, LAW-DUONGBO-2024::dieu_85::khoan_3::0751, ND-168-2024::dieu_3::khoan_4::diem_b::0039, TT-79-2024-BCA::dieu_25::khoan_1::0168, ND-168-2024::dieu_53::khoan_2::0982, ND-168-2024::dieu_8::khoan_2::diem_d::0192, ND-168-2024::dieu_8::khoan_2::diem_dd::0193, ND-168-2024::dieu_6::khoan_2::diem_d::0069, TT-79-2024-BCA::dieu_33::khoan_2::diem_c::0230, ND-168-2024::dieu_32::khoan_12::diem_a::0618`
- Relevant chunk recall: `0.500`

## dev::gqv2_new_dev_026_road_law_early_effective_provisions

- Category: `uncategorized`
- Query: `Những quy định nào của Luật Đường bộ 2024 có hiệu lực sớm từ ngày 01/10/2024?`
- Expected docs: `LAW-DUONGBO-2024`
- Relevant chunks: `LAW-DUONGBO-2024::dieu_85::khoan_2::0750`
- Matched docs: `ND-168-2024, TT-79-2024-BCA, TT-79-2024-BCA, ND-168-2024, LAW-TTATGTDB-2024, ND-168-2024, ND-168-2024, LAW-TTATGTDB-2024, ND-168-2024, LAW-TTATGTDB-2024`
- Matched chunks: `ND-168-2024::section_or_paragraph::0001, TT-79-2024-BCA::dieu_3::khoan_2::0010, TT-79-2024-BCA::dieu_37::khoan_5::diem_e::0306, ND-168-2024::dieu_32::khoan_10::0613, LAW-TTATGTDB-2024::dieu_27::khoan_2::diem_b::0020, ND-168-2024::dieu_6::khoan_5::diem_a::0091, ND-168-2024::dieu_3::khoan_3::diem_e::0029, LAW-TTATGTDB-2024::dieu_27::khoan_2::diem_d::0022, ND-168-2024::dieu_7::khoan_10::diem_c::0181, LAW-TTATGTDB-2024::dieu_27::khoan_2::diem_a::0019`
- Relevant chunk recall: `0.000`

## dev::gqv2_new_dev_027_self_drive_rental_and_road_eligibility

- Category: `uncategorized`
- Query: `Khi doanh nghiệp giao ô tô tự lái cho khách, điều kiện GPLX nào vừa ràng buộc bên cho thuê vừa bảo đảm khách đủ điều kiện lái xe tham gia giao thông?`
- Expected docs: `LAW-DUONGBO-2024, LAW-TTATGTDB-2024`
- Relevant chunks: `LAW-DUONGBO-2024::dieu_78::khoan_2::diem_a::0708, LAW-TTATGTDB-2024::dieu_56::khoan_1::diem_a::0313`
- Matched docs: `LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, ND-168-2024, ND-168-2024, LAW-TTATGTDB-2024, LAW-DUONGBO-2024, LAW-TTATGTDB-2024, ND-168-2024, ND-168-2024, ND-168-2024`
- Matched chunks: `LAW-TTATGTDB-2024::dieu_45::khoan_2::diem_b::0224, LAW-TTATGTDB-2024::dieu_53::khoan_3::0295, ND-168-2024::dieu_20::khoan_1::diem_m::0432, ND-168-2024::dieu_20::khoan_5::diem_e::0429, LAW-TTATGTDB-2024::dieu_45::khoan_2::diem_d::0226, LAW-DUONGBO-2024::dieu_56::khoan_10::0550, LAW-TTATGTDB-2024::dieu_45::khoan_1::diem_c::0219, ND-168-2024::dieu_20::khoan_3::diem_dd::0419, ND-168-2024::dieu_20::0412, ND-168-2024::dieu_20::khoan_1::diem_k::0431`
- Relevant chunk recall: `0.000`

## validation::gqv2_val_034_old_b1_transition_exchange

- Category: `uncategorized`
- Query: `GPLX hạng C cấp trước khi Luật Trật tự, an toàn giao thông đường bộ 2024 có hiệu lực được dùng cho những xe nào nếu chưa đổi; khi người có giấy phép yêu cầu đổi hoặc cấp lại thì giấy phép và chứng chỉ được xử lý ra sao?`
- Expected docs: `LAW-TTATGTDB-2024`
- Relevant chunks: `LAW-TTATGTDB-2024::dieu_89::khoan_2::diem_h::0631, LAW-TTATGTDB-2024::dieu_89::khoan_3::diem_g::0641`
- Matched docs: `LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024`
- Matched chunks: `LAW-TTATGTDB-2024::dieu_89::khoan_3::diem_k::0644, LAW-TTATGTDB-2024::dieu_89::khoan_3::diem_e::0640, LAW-TTATGTDB-2024::dieu_89::khoan_3::diem_d::0638, LAW-TTATGTDB-2024::dieu_89::khoan_3::diem_g::0641, LAW-TTATGTDB-2024::dieu_89::khoan_3::diem_h::0642, LAW-TTATGTDB-2024::dieu_89::khoan_3::diem_i::0643, LAW-TTATGTDB-2024::dieu_89::khoan_3::diem_m::0646, LAW-TTATGTDB-2024::dieu_89::khoan_3::diem_n::0647, LAW-TTATGTDB-2024::dieu_89::khoan_3::diem_l::0645, LAW-TTATGTDB-2024::dieu_89::khoan_3::diem_a::0635`
- Relevant chunk recall: `0.500`

## validation::gqv2_val_035_online_registration_vehicle_check

- Category: `uncategorized`
- Query: `Quy tắc chung khi cấp mới đăng ký xe là phải đưa xe đến kiểm tra, vậy công dân Việt Nam đăng ký trực tuyến toàn trình cho xe sản xuất, lắp ráp hoặc nhập khẩu có ngoại lệ gì và khi nhận kết quả phải nộp gì?`
- Expected docs: `TT-79-2024-BCA`
- Relevant chunks: `TT-79-2024-BCA::dieu_6::khoan_2::0041, TT-79-2024-BCA::dieu_6::khoan_3::0042`
- Matched docs: `TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-47-2024-BGTVT, TT-47-2024-BGTVT, TT-79-2024-BCA, TT-47-2024-BGTVT`
- Matched chunks: `TT-79-2024-BCA::dieu_6::khoan_3::0042, TT-79-2024-BCA::dieu_14::khoan_1::diem_d::0096, TT-79-2024-BCA::dieu_14::khoan_1::diem_b::0094, TT-79-2024-BCA::dieu_14::khoan_1::diem_c::0095, TT-79-2024-BCA::dieu_14::khoan_1::diem_a::0093, TT-79-2024-BCA::dieu_14::khoan_1::diem_dd::0097, TT-47-2024-BGTVT::dieu_27::khoan_1::0226, TT-47-2024-BGTVT::dieu_35::khoan_2::0290, TT-79-2024-BCA::dieu_23::khoan_1::diem_b::0158, TT-47-2024-BGTVT::dieu_4::khoan_3::0029`
- Relevant chunk recall: `0.500`

## validation::gqv2_val_037_alcohol_car_penalty_levels

- Category: `uncategorized`
- Query: `Luật có cấm lái xe khi chỉ phát hiện nồng độ cồn nhưng chưa vượt 50 mg/100 ml máu không, và với người lái ô tô thì mức phạt tiền ở ngưỡng thấp này khác ngưỡng vượt 80 mg/100 ml máu thế nào?`
- Expected docs: `LAW-TTATGTDB-2024, ND-168-2024`
- Relevant chunks: `LAW-TTATGTDB-2024::dieu_9::khoan_2::0069, ND-168-2024::dieu_6::khoan_11::diem_a::0115, ND-168-2024::dieu_6::khoan_6::diem_c::0105`
- Matched docs: `ND-168-2024, ND-168-2024, ND-168-2024, ND-168-2024, ND-168-2024, ND-168-2024, ND-168-2024, ND-168-2024, ND-168-2024, ND-168-2024`
- Matched chunks: `ND-168-2024::dieu_7::khoan_6::diem_c::0160, ND-168-2024::dieu_6::khoan_6::diem_c::0105, ND-168-2024::dieu_7::khoan_6::diem_d::0161, ND-168-2024::dieu_9::khoan_1::diem_p::0243, ND-168-2024::dieu_6::khoan_9::diem_a::0111, ND-168-2024::dieu_6::khoan_11::diem_a::0115, ND-168-2024::dieu_9::khoan_3::diem_dd::0252, ND-168-2024::dieu_8::khoan_6::diem_c::0211, ND-168-2024::dieu_7::khoan_8::diem_b::0168, ND-168-2024::dieu_9::khoan_4::diem_b::0254`
- Relevant chunk recall: `0.667`

## validation::gqv2_val_039_effective_dates_law_exception

- Category: `uncategorized`
- Query: `Luật Trật tự, an toàn giao thông đường bộ 2024 có hiệu lực chung từ ngày nào, và quy định tại khoản 3 Điều 10 có cùng ngày hiệu lực không?`
- Expected docs: `LAW-TTATGTDB-2024`
- Relevant chunks: `LAW-TTATGTDB-2024::dieu_88::khoan_1::0618, LAW-TTATGTDB-2024::dieu_88::khoan_2::0619`
- Matched docs: `ND-168-2024, ND-168-2024, ND-168-2024, ND-168-2024, ND-168-2024, TT-79-2024-BCA, ND-168-2024, ND-168-2024, ND-168-2024, ND-168-2024`
- Matched chunks: `ND-168-2024::dieu_32::khoan_10::0613, ND-168-2024::dieu_26::khoan_7::diem_a::0530, ND-168-2024::dieu_26::khoan_7::diem_h::0536, ND-168-2024::dieu_26::khoan_10::diem_a::0541, ND-168-2024::dieu_26::khoan_10::diem_b::0542, TT-79-2024-BCA::dieu_3::khoan_10::0022, ND-168-2024::dieu_36::khoan_2::diem_d::0697, ND-168-2024::dieu_34::khoan_3::diem_b::0673, ND-168-2024::dieu_37::khoan_4::diem_b::0706, ND-168-2024::dieu_26::khoan_8::0524`
- Relevant chunk recall: `0.000`

## validation::gqv2_val_040_rental_driver_license_requirements

- Category: `uncategorized`
- Query: `Với giấy phép lái xe tích hợp cả phần không thời hạn cho mô tô và phần có thời hạn cho ô tô, điểm bị trừ vào phần nào khi vi phạm bằng từng loại xe, và có trừ điểm khi phần giấy phép đó đang bị tước quyền sử dụng không?`
- Expected docs: `ND-168-2024`
- Relevant chunks: `ND-168-2024::dieu_50::khoan_2::diem_d::0935, ND-168-2024::dieu_50::khoan_2::diem_dd::0936`
- Matched docs: `ND-168-2024, ND-168-2024, ND-168-2024, ND-168-2024, ND-168-2024, ND-168-2024, LAW-DUONGBO-2024, LAW-DUONGBO-2024, ND-168-2024, ND-168-2024`
- Matched chunks: `ND-168-2024::dieu_5::khoan_6::0058, ND-168-2024::dieu_5::khoan_3::0057, ND-168-2024::dieu_50::khoan_2::diem_d::0935, ND-168-2024::dieu_5::khoan_2::0052, ND-168-2024::dieu_32::khoan_1::0632, ND-168-2024::dieu_51::khoan_2::diem_a::0943, LAW-DUONGBO-2024::dieu_62::khoan_2::diem_b::0613, LAW-DUONGBO-2024::dieu_58::khoan_2::diem_g::0576, ND-168-2024::dieu_5::khoan_1::diem_e::0051, ND-168-2024::dieu_5::khoan_4::0056`
- Relevant chunk recall: `0.500`

## validation::gqv2_val_042_license_expired_or_withdrawn

- Category: `uncategorized`
- Query: `Giấy phép lái xe hết hạn hoặc bị thu hồi còn hiệu lực không, và người lái xe tham gia giao thông có được dùng một trong các giấy phép đó chỉ vì vẫn còn điểm không?`
- Expected docs: `LAW-TTATGTDB-2024`
- Relevant chunks: `LAW-TTATGTDB-2024::dieu_56::khoan_1::diem_a::0313, LAW-TTATGTDB-2024::dieu_57::khoan_7::diem_a::0351, LAW-TTATGTDB-2024::dieu_57::khoan_7::diem_b::0352`
- Matched docs: `ND-168-2024, ND-168-2024, ND-168-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, ND-168-2024, ND-168-2024, ND-168-2024, ND-168-2024, ND-168-2024`
- Matched chunks: `ND-168-2024::dieu_3::khoan_4::diem_b::0039, ND-168-2024::dieu_18::khoan_2::0411, ND-168-2024::dieu_3::khoan_4::diem_a::0038, LAW-TTATGTDB-2024::dieu_62::khoan_5::diem_c::0408, LAW-TTATGTDB-2024::dieu_58::khoan_3::0361, ND-168-2024::dieu_18::khoan_5::diem_a::0395, ND-168-2024::dieu_5::khoan_3::0057, ND-168-2024::dieu_18::khoan_8::diem_b::0407, ND-168-2024::dieu_18::khoan_7::diem_b::0400, ND-168-2024::dieu_51::khoan_2::diem_c::0945`
- Relevant chunk recall: `0.000`

## validation::gqv2_val_045_clean_vehicle_inspection_transition

- Category: `uncategorized`
- Query: `Tem kiểm định của xe sử dụng năng lượng sạch được cấp trước 01/01/2025 có mất giá trị ngay khi Thông tư 47/2024 có hiệu lực không?`
- Expected docs: `TT-47-2024-BGTVT`
- Relevant chunks: `TT-47-2024-BGTVT::dieu_34::0263, TT-47-2024-BGTVT::dieu_35::khoan_1::diem_a::0265`
- Matched docs: `TT-47-2024-BGTVT, TT-79-2024-BCA, TT-47-2024-BGTVT, TT-79-2024-BCA, TT-47-2024-BGTVT, TT-79-2024-BCA, TT-79-2024-BCA, TT-47-2024-BGTVT, TT-79-2024-BCA, TT-47-2024-BGTVT`
- Matched chunks: `TT-47-2024-BGTVT::dieu_34::0263, TT-79-2024-BCA::dieu_3::khoan_8::0385, TT-47-2024-BGTVT::dieu_35::khoan_2::0276, TT-79-2024-BCA::dieu_34::khoan_1::diem_t::0282, TT-47-2024-BGTVT::dieu_35::khoan_2::0290, TT-79-2024-BCA::dieu_40::khoan_1::0331, TT-79-2024-BCA::dieu_37::khoan_5::diem_e::0306, TT-47-2024-BGTVT::dieu_35::khoan_2::0368, TT-79-2024-BCA::dieu_40::khoan_2::0337, TT-47-2024-BGTVT::dieu_35::khoan_2::diem_a::0280`
- Relevant chunk recall: `0.500`

## validation::gqv2_val_046_delayed_traffic_rule

- Category: `uncategorized`
- Query: `Tại ngày 01/06/2025, có thể viện dẫn khoản 3 Điều 10 Luật Trật tự, an toàn giao thông đường bộ 2024 như một quy định đã có hiệu lực hay chưa?`
- Expected docs: `LAW-TTATGTDB-2024`
- Relevant chunks: `LAW-TTATGTDB-2024::dieu_88::khoan_1::0618, LAW-TTATGTDB-2024::dieu_88::khoan_2::0619`
- Matched docs: `ND-168-2024, ND-168-2024, ND-168-2024, ND-168-2024, ND-168-2024, ND-168-2024, ND-168-2024, ND-168-2024, ND-168-2024, ND-168-2024`
- Matched chunks: `ND-168-2024::dieu_52::khoan_1::0950, ND-168-2024::dieu_26::khoan_4::diem_b::0519, ND-168-2024::dieu_41::khoan_3::diem_dd::0791, ND-168-2024::dieu_47::khoan_12::0911, ND-168-2024::dieu_20::khoan_10::diem_c::0444, ND-168-2024::dieu_41::khoan_3::diem_e::0792, ND-168-2024::dieu_3::khoan_3::diem_h::0030, ND-168-2024::dieu_47::khoan_6::diem_e::0902, ND-168-2024::dieu_1::khoan_1::diem_a::0003, ND-168-2024::dieu_37::khoan_4::diem_b::0706`
- Relevant chunk recall: `0.000`

## validation::gqv2_val_047_old_training_transition

- Category: `uncategorized`
- Query: `Người đã được đào tạo lái xe trước 01/01/2025 nhưng đến ngày Luật mới có hiệu lực vẫn chưa sát hạch thì phải học lại từ đầu theo hạng mới hay được xử lý chuyển tiếp thế nào?`
- Expected docs: `LAW-TTATGTDB-2024`
- Relevant chunks: `LAW-TTATGTDB-2024::dieu_88::khoan_1::0618, LAW-TTATGTDB-2024::dieu_89::khoan_4::0648`
- Matched docs: `LAW-TTATGTDB-2024, ND-168-2024, ND-168-2024, ND-168-2024, ND-168-2024, ND-168-2024, ND-168-2024, ND-168-2024, ND-168-2024, ND-168-2024`
- Matched chunks: `LAW-TTATGTDB-2024::dieu_89::khoan_4::0648, ND-168-2024::dieu_39::khoan_2::diem_b::0725, ND-168-2024::dieu_39::khoan_4::diem_h::0741, ND-168-2024::dieu_39::khoan_1::diem_k::0734, ND-168-2024::dieu_39::khoan_3::diem_d::0730, ND-168-2024::dieu_39::khoan_4::diem_dd::0739, ND-168-2024::dieu_39::khoan_5::diem_c::0745, ND-168-2024::dieu_39::khoan_5::diem_dd::0746, ND-168-2024::dieu_39::khoan_5::diem_a::0743, ND-168-2024::dieu_39::khoan_1::diem_a::0719`
- Relevant chunk recall: `0.500`

## test::gqv2_slot_052

- Category: `uncategorized`
- Query: `Nghị định 165/2024/NĐ-CP về hoạt động đường bộ bắt đầu có hiệu lực từ ngày nào; có thể áp dụng nghị định này cho một quyết định ban hành ngày 20/12/2024 như văn bản đã có hiệu lực hay không?`
- Expected docs: `ND-165-2024`
- Relevant chunks: `ND-165-2024::dieu_68::khoan_1::0631`
- Matched docs: `TT-47-2024-BGTVT, ND-165-2024, ND-168-2024, ND-168-2024, ND-168-2024, ND-168-2024, TT-47-2024-BGTVT, ND-168-2024, ND-165-2024, ND-168-2024`
- Matched chunks: `TT-47-2024-BGTVT::dieu_35::khoan_2::0290, ND-165-2024::dieu_69::khoan_3::0638, ND-168-2024::dieu_5::khoan_3::diem_a::0053, ND-168-2024::dieu_54::khoan_1::0984, ND-168-2024::dieu_3::khoan_2::diem_b::0023, ND-168-2024::dieu_5::khoan_3::diem_b::0054, TT-47-2024-BGTVT::dieu_35::khoan_4::0359, ND-168-2024::dieu_5::khoan_3::diem_c::0055, ND-165-2024::dieu_21::khoan_6::diem_c::0191, ND-168-2024::dieu_2::khoan_2::diem_h::0014`
- Relevant chunk recall: `0.000`

## test::gqv2_slot_072

- Category: `uncategorized`
- Query: `Xe mới có chứng nhận xuất xưởng thì được chạy ở bất cứ đâu mà không cần kiểm định, đúng không?`
- Expected docs: `LAW-TTATGTDB-2024`
- Relevant chunks: `LAW-TTATGTDB-2024::dieu_42::khoan_3::0192`
- Matched docs: `TT-47-2024-BGTVT, TT-47-2024-BGTVT, TT-79-2024-BCA, TT-47-2024-BGTVT, TT-79-2024-BCA, TT-79-2024-BCA, TT-47-2024-BGTVT, TT-47-2024-BGTVT, TT-47-2024-BGTVT, TT-47-2024-BGTVT`
- Matched chunks: `TT-47-2024-BGTVT::dieu_35::khoan_6::0348, TT-47-2024-BGTVT::dieu_35::khoan_5::0342, TT-79-2024-BCA::dieu_40::khoan_2::0339, TT-47-2024-BGTVT::dieu_35::khoan_2::0290, TT-79-2024-BCA::dieu_6::khoan_3::0042, TT-79-2024-BCA::dieu_11::khoan_2::diem_b::0080, TT-47-2024-BGTVT::dieu_35::khoan_2::0361, TT-47-2024-BGTVT::dieu_35::khoan_6::0355, TT-47-2024-BGTVT::dieu_35::khoan_1::diem_a::0288, TT-47-2024-BGTVT::dieu_35::khoan_2::diem_c::0282`
- Relevant chunk recall: `0.000`

## test::gqv2_slot_073

- Category: `uncategorized`
- Query: `Mọi biển 5 số đăng ký trước năm 2025 đều tự động trở thành biển số định danh của chủ xe, đúng không?`
- Expected docs: `TT-79-2024-BCA`
- Relevant chunks: `TT-79-2024-BCA::dieu_39::khoan_1::0318`
- Matched docs: `TT-79-2024-BCA, TT-79-2024-BCA, TT-47-2024-BGTVT, TT-79-2024-BCA, TT-79-2024-BCA, TT-47-2024-BGTVT, TT-79-2024-BCA, TT-79-2024-BCA, TT-47-2024-BGTVT, TT-47-2024-BGTVT`
- Matched chunks: `TT-79-2024-BCA::dieu_3::khoan_3::diem_c::0013, TT-79-2024-BCA::dieu_31::khoan_3::0215, TT-47-2024-BGTVT::dieu_35::khoan_6::0355, TT-79-2024-BCA::dieu_40::khoan_2::0339, TT-79-2024-BCA::dieu_40::khoan_1::0331, TT-47-2024-BGTVT::dieu_35::khoan_3::0299, TT-79-2024-BCA::dieu_33::khoan_2::diem_b::0229, TT-79-2024-BCA::dieu_3::khoan_2515310::0352, TT-47-2024-BGTVT::dieu_35::khoan_3::0362, TT-47-2024-BGTVT::dieu_35::khoan_2::0290`
- Relevant chunk recall: `0.000`

