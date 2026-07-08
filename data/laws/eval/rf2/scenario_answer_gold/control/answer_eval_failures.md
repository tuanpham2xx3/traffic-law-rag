# Gold v2 answer evaluation failures

## rf2_draft_001_xe_may_vuot_den_do_bi_phat_bao_nhieu

- Buckets: `missing_fact, missing_citation, over_refusal`
- Split: `dev`
- Reasoning: `single_hop`
- Answerable: `True`
- Refused: `True` expected `False`
- Question: None
- Expected citations: `ND-168-2024::dieu_7::khoan_7::diem_c::0164`
- Actual citations: ``
- Retrieved chunks: `ND-168-2024::dieu_36::khoan_2::diem_d::0697, LAW-TTATGTDB-2024::dieu_14::khoan_5::0155, LAW-TTATGTDB-2024::dieu_47::khoan_1::diem_e::0244, ND-168-2024::dieu_3::khoan_2::diem_a::0022, ND-168-2024::dieu_7::khoan_8::diem_b::0168, ND-168-2024::dieu_8::khoan_7::diem_a::0216, ND-168-2024::dieu_7::khoan_1::diem_b::0130, ND-168-2024::dieu_9::khoan_3::diem_dd::0252, ND-168-2024::dieu_7::khoan_4::diem_c::0154, ND-168-2024::dieu_7::khoan_9::diem_d::0172`
- Missing facts: `1`
- Triggered forbidden claims: `0`
- Suggested next action: `phase4_rerank_candidate`

## rf2_draft_002_oto_vuot_den_do_bi_phat_bao_nhieu

- Buckets: `missing_fact, missing_citation, over_refusal`
- Split: `dev`
- Reasoning: `single_hop`
- Answerable: `True`
- Refused: `True` expected `False`
- Question: None
- Expected citations: `ND-168-2024::dieu_6::khoan_9::diem_b::0112`
- Actual citations: ``
- Retrieved chunks: `LAW-TTATGTDB-2024::dieu_49::khoan_1::diem_e::0257, ND-168-2024::dieu_13::khoan_2::diem_a::0308, ND-168-2024::dieu_20::khoan_10::diem_b::0443, ND-168-2024::dieu_36::khoan_2::diem_d::0697, ND-168-2024::dieu_20::khoan_10::diem_d::0445, ND-168-2024::dieu_20::khoan_2::0414, ND-168-2024::dieu_20::khoan_4::0423, ND-168-2024::dieu_3::khoan_2::diem_a::0022, LAW-TTATGTDB-2024::dieu_14::khoan_5::0155, ND-168-2024::dieu_21::khoan_2::diem_b::0450`
- Missing facts: `1`
- Triggered forbidden claims: `0`
- Suggested next action: `phase4_rerank_candidate`

## rf2_draft_011_xe_may_khong_doi_mu_bao_hiem_va_cho_ba_nguoi_thi_bi_phat_the_nao

- Buckets: `missing_fact, missing_citation`
- Split: `dev`
- Reasoning: `multi_hop`
- Answerable: `True`
- Refused: `False` expected `False`
- Question: None
- Expected citations: `ND-168-2024::dieu_7::khoan_2::diem_h::0142, ND-168-2024::dieu_7::khoan_3::diem_b::0145`
- Actual citations: `ND-168-2024::dieu_7::khoan_2::diem_h::0142`
- Retrieved chunks: `ND-168-2024::dieu_7::khoan_2::diem_h::0142, ND-168-2024::dieu_9::khoan_4::diem_dd::0257, ND-168-2024::dieu_9::khoan_4::diem_d::0256, LAW-TTATGTDB-2024::dieu_33::khoan_2::0067, ND-168-2024::dieu_12::khoan_5::diem_a::0287, LAW-TTATGTDB-2024::dieu_31::khoan_3::0055, LAW-TTATGTDB-2024::dieu_87::khoan_6::0614, ND-168-2024::dieu_47::khoan_1::diem_t::0890, TT-79-2024-BCA::dieu_37::khoan_5::diem_e::0306, ND-168-2024::dieu_48::khoan_4::0929`
- Missing facts: `1`
- Triggered forbidden claims: `0`
- Suggested next action: `phase5_graph_validity_candidate`

## rf2_draft_012_xe_may_vuot_den_do_va_chay_qua_toc_do_tren_20_kmh_bi_xu_ly_the_nao

- Buckets: `missing_fact, missing_citation`
- Split: `dev`
- Reasoning: `multi_hop`
- Answerable: `True`
- Refused: `False` expected `False`
- Question: None
- Expected citations: `ND-168-2024::dieu_7::khoan_7::diem_c::0164, ND-168-2024::dieu_7::khoan_8::diem_a::0167`
- Actual citations: `ND-168-2024::dieu_7::khoan_8::diem_a::0167`
- Retrieved chunks: `ND-168-2024::dieu_8::khoan_4::diem_a::0198, ND-168-2024::dieu_8::khoan_6::diem_a::0209, ND-168-2024::dieu_7::khoan_8::diem_a::0167, ND-168-2024::dieu_8::khoan_3::diem_a::0194, ND-168-2024::dieu_6::khoan_6::diem_a::0103, ND-168-2024::dieu_7::khoan_2::diem_b::0137, ND-168-2024::dieu_7::khoan_4::diem_a::0153, ND-168-2024::dieu_7::khoan_6::diem_d::0161, ND-168-2024::dieu_7::khoan_10::diem_a::0177, LAW-TTATGTDB-2024::dieu_25::khoan_2::0011`
- Missing facts: `1`
- Triggered forbidden claims: `0`
- Suggested next action: `phase5_graph_validity_candidate`

## rf2_draft_013_oto_chuyen_lan_sai_va_dung_do_tren_phan_duong_xe_chay_bi_phat_the_nao

- Buckets: `missing_fact, missing_citation`
- Split: `dev`
- Reasoning: `multi_hop`
- Answerable: `True`
- Refused: `False` expected `False`
- Question: None
- Expected citations: `ND-168-2024::dieu_6::khoan_2::diem_a::0066, ND-168-2024::dieu_6::khoan_2::diem_d::0069`
- Actual citations: `ND-168-2024::dieu_6::khoan_2::diem_d::0069`
- Retrieved chunks: `ND-168-2024::dieu_8::khoan_2::diem_b::0190, ND-168-2024::dieu_8::khoan_2::diem_c::0191, ND-168-2024::dieu_8::khoan_2::diem_dd::0193, ND-168-2024::dieu_8::khoan_2::diem_d::0192, ND-168-2024::dieu_6::khoan_2::diem_d::0069, LAW-TTATGTDB-2024::dieu_25::khoan_2::0011, ND-168-2024::dieu_6::khoan_3::diem_dd::0075, ND-168-2024::dieu_8::khoan_6::diem_b::0210, ND-168-2024::dieu_6::khoan_6::diem_c::0109, ND-168-2024::dieu_6::khoan_5::diem_e::0096`
- Missing facts: `1`
- Triggered forbidden claims: `0`
- Suggested next action: `phase5_graph_validity_candidate`

## rf2_draft_014_oto_vuot_den_do_va_co_nong_do_con_cao_bi_phat_the_nao

- Buckets: `missing_fact, missing_citation`
- Split: `dev`
- Reasoning: `multi_hop`
- Answerable: `True`
- Refused: `False` expected `False`
- Question: None
- Expected citations: `ND-168-2024::dieu_6::khoan_9::diem_b::0112, ND-168-2024::dieu_6::khoan_11::diem_a::0115`
- Actual citations: `ND-168-2024::dieu_6::khoan_11::diem_a::0115`
- Retrieved chunks: `ND-168-2024::dieu_6::khoan_9::diem_a::0111, ND-168-2024::dieu_6::khoan_11::diem_a::0115, ND-168-2024::dieu_6::khoan_6::diem_c::0105, ND-168-2024::dieu_7::khoan_6::diem_d::0161, LAW-TTATGTDB-2024::dieu_9::khoan_2::0069, ND-168-2024::dieu_8::khoan_7::diem_a::0216, ND-168-2024::dieu_7::khoan_6::diem_c::0160, ND-168-2024::dieu_8::khoan_8::diem_a::0224, ND-168-2024::dieu_8::khoan_6::diem_c::0211, ND-168-2024::dieu_9::khoan_3::diem_dd::0252`
- Missing facts: `1`
- Triggered forbidden claims: `0`
- Suggested next action: `phase5_graph_validity_candidate`

## rf2_draft_015_xe_may_di_nguoc_chieu_va_di_vao_cao_toc_bi_phat_the_nao

- Buckets: `missing_fact, missing_citation`
- Split: `dev`
- Reasoning: `multi_hop`
- Answerable: `True`
- Refused: `False` expected `False`
- Question: None
- Expected citations: `ND-168-2024::dieu_7::khoan_7::diem_a::0162, ND-168-2024::dieu_7::khoan_7::diem_b::0163`
- Actual citations: `ND-168-2024::dieu_7::khoan_7::diem_a::0162`
- Retrieved chunks: `LAW-TTATGTDB-2024::dieu_17::khoan_2::diem_a::0176, LAW-TTATGTDB-2024::dieu_27::khoan_4::0027, ND-168-2024::dieu_7::khoan_10::diem_a::0177, ND-168-2024::dieu_8::khoan_8::diem_a::0220, ND-168-2024::dieu_7::khoan_7::diem_a::0162, LAW-TTATGTDB-2024::dieu_17::khoan_1::0175, ND-168-2024::dieu_9::khoan_3::diem_c::0251, ND-168-2024::dieu_8::khoan_7::diem_d::0219, LAW-TTATGTDB-2024::dieu_17::0174, ND-168-2024::dieu_6::khoan_9::diem_d::0113`
- Missing facts: `1`
- Triggered forbidden claims: `0`
- Suggested next action: `phase5_graph_validity_candidate`

## rf2_draft_016_xe_may_vuot_den_do_va_khong_co_giay_phep_lai_xe_bi_xu_ly_the_nao

- Buckets: `missing_fact, missing_citation`
- Split: `dev`
- Reasoning: `multi_hop`
- Answerable: `True`
- Refused: `False` expected `False`
- Question: None
- Expected citations: `ND-168-2024::dieu_7::khoan_7::diem_c::0164, ND-168-2024::dieu_18::khoan_5::diem_a::0395`
- Actual citations: `ND-168-2024::dieu_18::khoan_5::diem_a::0395`
- Retrieved chunks: `ND-168-2024::dieu_7::khoan_1::diem_b::0130, LAW-DUONGBO-2024::dieu_63::khoan_1::diem_a::0618, LAW-TTATGTDB-2024::dieu_62::khoan_5::diem_c::0408, ND-168-2024::dieu_6::khoan_5::diem_a::0091, ND-168-2024::dieu_7::khoan_6::diem_d::0161, ND-168-2024::dieu_7::khoan_4::diem_c::0154, ND-168-2024::dieu_18::khoan_2::0411, ND-168-2024::dieu_18::khoan_5::diem_a::0395, ND-168-2024::dieu_7::khoan_6::diem_c::0160, ND-168-2024::dieu_3::khoan_4::diem_b::0039`
- Missing facts: `1`
- Triggered forbidden claims: `0`
- Suggested next action: `phase5_graph_validity_candidate`

## rf2_draft_017_den_do_cam_di_va_xe_may_vuot_den_do_bi_phat_the_nao

- Buckets: `missing_fact, missing_citation`
- Split: `dev`
- Reasoning: `multi_hop`
- Answerable: `True`
- Refused: `False` expected `False`
- Question: None
- Expected citations: `LAW-TTATGTDB-2024::dieu_11::khoan_4::diem_c::0113, ND-168-2024::dieu_7::khoan_7::diem_c::0164`
- Actual citations: `LAW-TTATGTDB-2024::dieu_11::khoan_4::diem_c::0113`
- Retrieved chunks: `LAW-TTATGTDB-2024::dieu_11::khoan_4::diem_c::0113, ND-168-2024::dieu_7::khoan_6::diem_d::0161, LAW-TTATGTDB-2024::dieu_11::khoan_4::diem_b::0112, ND-168-2024::dieu_36::khoan_2::diem_d::0697, ND-168-2024::dieu_7::khoan_10::diem_a::0177, LAW-TTATGTDB-2024::dieu_11::khoan_4::diem_a::0111, ND-168-2024::dieu_7::khoan_6::diem_c::0160, LAW-DUONGBO-2024::dieu_23::khoan_2::diem_c::0231, LAW-TTATGTDB-2024::dieu_27::khoan_3::diem_b::0025, LAW-TTATGTDB-2024::dieu_27::khoan_3::diem_a::0024`
- Missing facts: `1`
- Triggered forbidden claims: `0`
- Suggested next action: `phase5_graph_validity_candidate`

## rf2_draft_020_ban_xe_phai_thu_hoi_dang_ky_bien_so_va_bien_so_dinh_danh_duoc_quan_ly_th

- Buckets: `missing_fact, missing_citation, over_refusal`
- Split: `dev`
- Reasoning: `multi_hop`
- Answerable: `True`
- Refused: `True` expected `False`
- Question: None
- Expected citations: `TT-79-2024-BCA::dieu_6::khoan_5::diem_b::0045, LAW-TTATGTDB-2024::dieu_36::khoan_3::diem_b::0125`
- Actual citations: ``
- Retrieved chunks: `TT-79-2024-BCA::dieu_33::khoan_7::diem_c::0241, TT-79-2024-BCA::dieu_26::khoan_1::diem_b::0180, TT-79-2024-BCA::dieu_3::khoan_3::diem_c::0013, TT-79-2024-BCA::dieu_15::khoan_1::diem_dd::0109, TT-79-2024-BCA::dieu_33::khoan_7::diem_b::0240, TT-79-2024-BCA::dieu_17::khoan_1::diem_a::0116, TT-79-2024-BCA::dieu_26::khoan_1::diem_c::0181, TT-79-2024-BCA::dieu_3::0350, TT-79-2024-BCA::dieu_33::khoan_11::diem_b::0250, TT-79-2024-BCA::dieu_26::khoan_1::diem_d::0178`
- Missing facts: `2`
- Triggered forbidden claims: `0`
- Suggested next action: `phase5_graph_validity_candidate`

## rf2_draft_026_diem_b_khoan_2_dieu_32_nghi_dinh_168_quy_dinh_gi

- Buckets: `missing_fact, missing_citation, over_refusal`
- Split: `dev`
- Reasoning: `single_hop`
- Answerable: `True`
- Refused: `True` expected `False`
- Question: None
- Expected citations: `ND-168-2024::dieu_32::khoan_2::diem_b::0583`
- Actual citations: ``
- Retrieved chunks: `ND-168-2024::dieu_53::khoan_2::0982, ND-168-2024::dieu_52::khoan_1::diem_m::0972, ND-168-2024::dieu_52::khoan_1::diem_n::0973, ND-168-2024::dieu_32::khoan_7::diem_e::0595, ND-168-2024::dieu_47::khoan_3::diem_a::0875, ND-168-2024::dieu_52::khoan_9::diem_d::0979, ND-168-2024::dieu_47::khoan_3::diem_b::0876, ND-168-2024::dieu_41::khoan_5::diem_a::0808, ND-168-2024::dieu_52::khoan_5::diem_a::0955, ND-168-2024::dieu_32::khoan_14::diem_e::0630`
- Missing facts: `1`
- Triggered forbidden claims: `0`
- Suggested next action: `phase4_rerank_candidate`

## rf2_draft_028_diem_c_khoan_4_dieu_11_luat_trat_tu_an_toan_giao_thong_duong_bo_quy_dinh

- Buckets: `missing_fact, missing_citation, over_refusal`
- Split: `dev`
- Reasoning: `single_hop`
- Answerable: `True`
- Refused: `True` expected `False`
- Question: None
- Expected citations: `LAW-TTATGTDB-2024::dieu_11::khoan_4::diem_c::0113`
- Actual citations: ``
- Retrieved chunks: `ND-168-2024::dieu_41::khoan_3::diem_a::0788, ND-168-2024::dieu_41::khoan_3::diem_b::0789, ND-168-2024::dieu_41::khoan_3::diem_e::0792, ND-168-2024::dieu_41::khoan_3::diem_c::0790, ND-168-2024::dieu_41::khoan_4::diem_c::0800, ND-168-2024::dieu_41::khoan_4::diem_dd::0801, ND-168-2024::dieu_41::khoan_5::diem_a::0808, ND-168-2024::dieu_47::khoan_5::diem_dd::0895, ND-168-2024::dieu_48::khoan_8::diem_k::0921, ND-168-2024::dieu_32::khoan_19::diem_e::0652`
- Missing facts: `1`
- Triggered forbidden claims: `0`
- Suggested next action: `phase4_rerank_candidate`

## rf2_draft_029_diem_b_khoan_5_dieu_6_thong_tu_79_quy_dinh_gi

- Buckets: `missing_fact, missing_citation, over_refusal`
- Split: `dev`
- Reasoning: `single_hop`
- Answerable: `True`
- Refused: `True` expected `False`
- Question: None
- Expected citations: `TT-79-2024-BCA::dieu_6::khoan_5::diem_b::0045`
- Actual citations: ``
- Retrieved chunks: `TT-79-2024-BCA::dieu_25::khoan_2::0169, TT-79-2024-BCA::dieu_22::khoan_3::diem_a::0152, TT-79-2024-BCA::dieu_23::khoan_1::diem_b::0158, TT-79-2024-BCA::dieu_22::khoan_3::diem_dd::0154, TT-79-2024-BCA::dieu_22::khoan_4::0155, TT-79-2024-BCA::dieu_33::khoan_14::diem_b::0255, TT-79-2024-BCA::dieu_17::khoan_2::diem_b::0118, TT-79-2024-BCA::dieu_22::khoan_3::diem_c::0153, TT-79-2024-BCA::dieu_14::khoan_3::0101, TT-79-2024-BCA::dieu_39::khoan_6::0323`
- Missing facts: `1`
- Triggered forbidden claims: `0`
- Suggested next action: `phase4_rerank_candidate`

## rf2_draft_030_khoan_3_dieu_4_thong_tu_47_quy_dinh_gi

- Buckets: `missing_fact, missing_citation, over_refusal`
- Split: `dev`
- Reasoning: `single_hop`
- Answerable: `True`
- Refused: `True` expected `False`
- Question: None
- Expected citations: `TT-47-2024-BGTVT::dieu_4::khoan_3::0029`
- Actual citations: ``
- Retrieved chunks: `TT-47-2024-BGTVT::dieu_35::khoan_1::diem_g::0271, TT-47-2024-BGTVT::dieu_10::khoan_1::diem_b::0060, TT-47-2024-BGTVT::dieu_14::0089, TT-47-2024-BGTVT::dieu_21::khoan_3::0176, TT-47-2024-BGTVT::dieu_34::0263, TT-47-2024-BGTVT::dieu_24::khoan_3::diem_b::0200, TT-47-2024-BGTVT::dieu_26::khoan_3::0217, TT-47-2024-BGTVT::dieu_3::0011, TT-47-2024-BGTVT::dieu_27::khoan_3::diem_b::0230, TT-47-2024-BGTVT::dieu_27::khoan_3::diem_a::0229`
- Missing facts: `1`
- Triggered forbidden claims: `0`
- Suggested next action: `phase4_rerank_candidate`

## rf2_draft_031_diem_c_khoan_7_dieu_7_nd168_toi_di_xe_may_vuot_den_do_thi_bi_phat_the_na

- Buckets: `missing_fact, missing_citation, over_refusal`
- Split: `dev`
- Reasoning: `single_hop`
- Answerable: `True`
- Refused: `True` expected `False`
- Question: None
- Expected citations: `ND-168-2024::dieu_7::khoan_7::diem_c::0164`
- Actual citations: ``
- Retrieved chunks: `ND-168-2024::dieu_7::khoan_6::diem_c::0160, ND-168-2024::dieu_47::khoan_5::diem_c::0893, ND-168-2024::dieu_7::khoan_6::diem_d::0161, ND-168-2024::dieu_47::khoan_5::diem_dd::0895, ND-168-2024::dieu_47::khoan_1::diem_k::0882, ND-168-2024::dieu_7::khoan_3::diem_k::0135, ND-168-2024::dieu_7::khoan_13::diem_b::0185, ND-168-2024::dieu_47::khoan_3::diem_e::0880, ND-168-2024::dieu_47::khoan_5::diem_d::0894, ND-168-2024::dieu_7::khoan_4::diem_c::0154`
- Missing facts: `1`
- Triggered forbidden claims: `0`
- Suggested next action: `phase4_rerank_candidate`

