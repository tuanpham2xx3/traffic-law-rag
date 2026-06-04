# Phase 3 embedding/vector/hybrid failures

Best variant: `bm25_safe_router`

## retrieval-gold-set::ret_law_ttatgtdb_stop_vehicle_definition

- Category: `traffic_rules`
- Query: `Dừng xe được định nghĩa như thế nào trong Luật TTATGTĐB?`
- Expected docs: `LAW-TTATGTDB-2024`
- Relevant chunks: `LAW-TTATGTDB-2024::dieu_18::khoan_1::0180`
- Matched docs: `LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024`
- Matched chunks: `LAW-TTATGTDB-2024::dieu_27::khoan_2::diem_d::0022, LAW-TTATGTDB-2024::dieu_23::khoan_2::diem_d::0224, LAW-TTATGTDB-2024::dieu_27::khoan_2::diem_dd::0023, LAW-TTATGTDB-2024::dieu_27::khoan_2::diem_c::0021, LAW-TTATGTDB-2024::dieu_57::khoan_8::diem_d::0356, LAW-TTATGTDB-2024::dieu_18::khoan_4::diem_o::0197, LAW-TTATGTDB-2024::dieu_27::khoan_2::diem_a::0019, LAW-TTATGTDB-2024::dieu_27::khoan_2::diem_b::0020, LAW-TTATGTDB-2024::dieu_38::khoan_1::diem_d::0140, LAW-TTATGTDB-2024::dieu_83::khoan_1::diem_dd::0567`
- Relevant chunk recall: `0.000`

## retrieval-gold-set::ret_law_ttatgtdb_priority_vehicles

- Category: `traffic_rules`
- Query: `Những loại xe nào được coi là xe ưu tiên?`
- Expected docs: `LAW-TTATGTDB-2024`
- Relevant chunks: `LAW-TTATGTDB-2024::dieu_27::khoan_1::0018`
- Matched docs: `LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024`
- Matched chunks: `LAW-TTATGTDB-2024::dieu_27::khoan_2::diem_dd::0023, LAW-TTATGTDB-2024::dieu_27::khoan_2::diem_c::0021, LAW-TTATGTDB-2024::dieu_27::khoan_2::diem_a::0019, LAW-TTATGTDB-2024::dieu_27::khoan_2::diem_b::0020, LAW-TTATGTDB-2024::dieu_27::khoan_2::diem_d::0022, LAW-TTATGTDB-2024::dieu_2::khoan_4::0007, LAW-TTATGTDB-2024::dieu_22::khoan_1::0216, LAW-TTATGTDB-2024::dieu_23::khoan_2::diem_d::0224, LAW-TTATGTDB-2024::dieu_9::khoan_24::0091, LAW-TTATGTDB-2024::dieu_27::khoan_5::0028`
- Relevant chunk recall: `0.000`

## validity-gold-set::val_tt79_old_registration_forms_until_2025

- Category: `validity_transition`
- Query: `Biểu mẫu, phôi chứng nhận đăng ký xe còn tồn theo quy định cũ được dùng đến hết ngày nào?`
- Expected docs: `TT-79-2024-BCA`
- Relevant chunks: `TT-79-2024-BCA::dieu_39::khoan_6::0323`
- Matched docs: `TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA`
- Matched chunks: `TT-79-2024-BCA::dieu_37::khoan_5::diem_e::0306, TT-79-2024-BCA::dieu_37::khoan_7::0310, TT-79-2024-BCA::dieu_34::khoan_2::diem_e::0275, TT-79-2024-BCA::dieu_34::khoan_3::0283, TT-79-2024-BCA::dieu_34::khoan_4::0284, TT-79-2024-BCA::dieu_34::khoan_5::0285, TT-79-2024-BCA::dieu_34::khoan_7::0287, TT-79-2024-BCA::dieu_34::khoan_6::0286, TT-79-2024-BCA::dieu_34::khoan_2::diem_h::0276, TT-79-2024-BCA::dieu_34::khoan_2::diem_b::0271`
- Relevant chunk recall: `0.000`

## validity-gold-set::val_vehicle_registration_expired_exchange

- Category: `validity_action_required`
- Query: `Chứng nhận đăng ký xe hoặc biển số xe hết hạn thì chủ xe phải làm gì?`
- Expected docs: `LAW-TTATGTDB-2024, TT-79-2024-BCA`
- Relevant chunks: `LAW-TTATGTDB-2024::dieu_39::khoan_3::diem_d::0155, TT-79-2024-BCA::dieu_18::khoan_5::0126, TT-79-2024-BCA::dieu_6::khoan_4::0043`
- Matched docs: `TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA`
- Matched chunks: `TT-79-2024-BCA::dieu_26::khoan_1::diem_b::0180, TT-79-2024-BCA::dieu_26::khoan_1::diem_c::0177, TT-79-2024-BCA::dieu_26::khoan_1::diem_d::0178, TT-79-2024-BCA::dieu_26::khoan_1::diem_b::0176, TT-79-2024-BCA::dieu_26::khoan_1::diem_c::0181, TT-79-2024-BCA::dieu_6::khoan_4::0043, TT-79-2024-BCA::dieu_6::khoan_6::0047, TT-79-2024-BCA::dieu_26::khoan_1::diem_a::0179, TT-79-2024-BCA::dieu_7::khoan_3::diem_b::0056, TT-79-2024-BCA::dieu_15::khoan_1::diem_dd::0109`
- Relevant chunk recall: `0.333`

## multihop-gold-set::mh_license_points_auto_restore_12_months

- Category: `license_points_recovery`
- Query: `Nếu GPLX chưa bị trừ hết điểm và 12 tháng không bị trừ thêm thì điểm được xử lý thế nào?`
- Expected docs: `LAW-TTATGTDB-2024`
- Relevant chunks: `LAW-TTATGTDB-2024::dieu_58::khoan_1::0359, LAW-TTATGTDB-2024::dieu_58::khoan_2::0360`
- Matched docs: `LAW-TTATGTDB-2024, ND-168-2024, ND-168-2024, ND-168-2024, LAW-TTATGTDB-2024, ND-168-2024, ND-168-2024, TT-65-2024-BCA, ND-168-2024, ND-168-2024`
- Matched chunks: `LAW-TTATGTDB-2024::dieu_58::khoan_2::0360, ND-168-2024::dieu_51::khoan_2::diem_a::0943, ND-168-2024::dieu_51::khoan_2::diem_c::0945, ND-168-2024::dieu_51::khoan_2::diem_b::0944, LAW-TTATGTDB-2024::dieu_58::khoan_3::0361, ND-168-2024::dieu_47::khoan_8::diem_b::0906, ND-168-2024::dieu_32::khoan_18::diem_dd::0646, TT-65-2024-BCA::dieu_11::khoan_3::0055, ND-168-2024::dieu_12::khoan_15::0302, ND-168-2024::dieu_48::khoan_2::0925`
- Relevant chunk recall: `0.500`

## multihop-gold-set::mh_online_new_vehicle_registration_conditions

- Category: `vehicle_registration`
- Query: `Đăng ký xe mới online toàn trình không kiểm tra xe trực tiếp thì vẫn cần đáp ứng các căn cứ chung nào về đăng ký xe?`
- Expected docs: `LAW-TTATGTDB-2024, TT-79-2024-BCA`
- Relevant chunks: `LAW-TTATGTDB-2024::dieu_39::khoan_1::diem_a::0147, LAW-TTATGTDB-2024::dieu_39::khoan_1::diem_b::0148, LAW-TTATGTDB-2024::dieu_39::khoan_1::diem_c::0149, TT-79-2024-BCA::dieu_6::khoan_3::0042`
- Matched docs: `TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-47-2024-BGTVT, TT-79-2024-BCA, TT-47-2024-BGTVT, TT-79-2024-BCA`
- Matched chunks: `TT-79-2024-BCA::dieu_14::khoan_1::diem_c::0095, TT-79-2024-BCA::dieu_40::khoan_2::0339, TT-79-2024-BCA::dieu_9::khoan_2::0066, TT-79-2024-BCA::dieu_14::khoan_2::diem_b::0098, TT-79-2024-BCA::dieu_3::0351, TT-79-2024-BCA::dieu_14::khoan_1::diem_d::0096, TT-47-2024-BGTVT::dieu_35::khoan_6::0348, TT-79-2024-BCA::dieu_3::0342, TT-47-2024-BGTVT::dieu_35::khoan_3::0299, TT-79-2024-BCA::dieu_14::khoan_1::diem_dd::0097`
- Relevant chunk recall: `0.000`

## multihop-gold-set::mh_vehicle_registration_expired_exchange

- Category: `vehicle_registration`
- Query: `Khi chứng nhận đăng ký xe hết hạn, căn cứ luật và thông tư yêu cầu chủ xe xử lý thế nào?`
- Expected docs: `LAW-TTATGTDB-2024, TT-79-2024-BCA`
- Relevant chunks: `LAW-TTATGTDB-2024::dieu_39::khoan_3::diem_d::0155, TT-79-2024-BCA::dieu_18::khoan_5::0126, TT-79-2024-BCA::dieu_6::khoan_4::0043`
- Matched docs: `TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-47-2024-BGTVT, TT-79-2024-BCA, TT-79-2024-BCA`
- Matched chunks: `TT-79-2024-BCA::dieu_26::khoan_1::diem_b::0180, TT-79-2024-BCA::dieu_26::khoan_1::diem_c::0177, TT-79-2024-BCA::dieu_26::khoan_1::diem_b::0176, TT-79-2024-BCA::dieu_26::khoan_1::diem_a::0179, TT-79-2024-BCA::dieu_26::khoan_1::diem_d::0178, TT-79-2024-BCA::dieu_26::khoan_1::diem_c::0181, TT-79-2024-BCA::section_or_paragraph::0001, TT-47-2024-BGTVT::dieu_35::khoan_3::0299, TT-79-2024-BCA::dieu_37::khoan_5::diem_e::0306, TT-79-2024-BCA::dieu_15::khoan_1::diem_dd::0109`
- Relevant chunk recall: `0.000`

## multihop-gold-set::mh_motorbike_emission_over_5_years

- Category: `inspection`
- Query: `Xe mô tô trên 5 năm kiểm định khí thải dựa trên luật nào và thông tư yêu cầu chủ xe xuất trình gì?`
- Expected docs: `LAW-TTATGTDB-2024, TT-47-2024-BGTVT`
- Relevant chunks: `LAW-TTATGTDB-2024::dieu_42::khoan_2::0191, LAW-TTATGTDB-2024::dieu_42::khoan_5::diem_dd::0198, TT-47-2024-BGTVT::dieu_27::khoan_2::diem_b::0228`
- Matched docs: `TT-47-2024-BGTVT, TT-47-2024-BGTVT, TT-47-2024-BGTVT, TT-47-2024-BGTVT, TT-47-2024-BGTVT, TT-47-2024-BGTVT, TT-47-2024-BGTVT, TT-47-2024-BGTVT, TT-47-2024-BGTVT, TT-47-2024-BGTVT`
- Matched chunks: `TT-47-2024-BGTVT::dieu_27::khoan_2::diem_a::0227, TT-47-2024-BGTVT::dieu_27::khoan_2::diem_b::0228, TT-47-2024-BGTVT::dieu_27::khoan_1::0226, TT-47-2024-BGTVT::dieu_28::khoan_1::0232, TT-47-2024-BGTVT::dieu_27::khoan_3::diem_b::0230, TT-47-2024-BGTVT::dieu_35::khoan_2::0290, TT-47-2024-BGTVT::dieu_27::khoan_3::diem_a::0229, TT-47-2024-BGTVT::dieu_28::khoan_2::diem_b::0234, TT-47-2024-BGTVT::dieu_28::khoan_2::diem_a::0233, TT-47-2024-BGTVT::dieu_27::0225`
- Relevant chunk recall: `0.333`

## multihop-gold-set::mh_tt79_transition_special_machinery_registration

- Category: `validity_transition`
- Query: `Thông tư 79 có hiệu lực từ khi nào và xe máy chuyên dùng đã đăng ký trước thời điểm đó được chuyển tiếp ra sao?`
- Expected docs: `TT-79-2024-BCA`
- Relevant chunks: `TT-79-2024-BCA::dieu_38::khoan_1::0314, TT-79-2024-BCA::dieu_39::khoan_7::0324`
- Matched docs: `TT-79-2024-BCA, TT-47-2024-BGTVT, TT-79-2024-BCA, TT-47-2024-BGTVT, TT-47-2024-BGTVT, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, LAW-TTATGTDB-2024, TT-79-2024-BCA`
- Matched chunks: `TT-79-2024-BCA::dieu_39::khoan_7::0324, TT-47-2024-BGTVT::dieu_35::khoan_2::diem_a::0280, TT-79-2024-BCA::dieu_39::khoan_6::0323, TT-47-2024-BGTVT::dieu_35::khoan_2::diem_b::0281, TT-47-2024-BGTVT::dieu_35::khoan_2::0290, TT-79-2024-BCA::dieu_39::khoan_4::0321, TT-79-2024-BCA::dieu_39::khoan_1::0318, TT-79-2024-BCA::dieu_39::khoan_3::0320, LAW-TTATGTDB-2024::dieu_89::khoan_3::diem_d::0638, TT-79-2024-BCA::dieu_33::khoan_17::0263`
- Relevant chunk recall: `0.500`

