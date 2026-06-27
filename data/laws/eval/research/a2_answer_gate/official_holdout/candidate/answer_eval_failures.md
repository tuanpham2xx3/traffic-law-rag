# Gold v2 answer evaluation failures

## H3-002

- Buckets: `missing_fact, missing_citation, over_refusal`
- Split: `test`
- Reasoning: `multi_hop`
- Answerable: `True`
- Refused: `True` expected `False`
- Question: Người có giấy phép lái xe bị trừ hết điểm có được tiếp tục lái xe ngay không, và điều kiện nào để được phục hồi đủ 12 điểm?
- Expected citations: `LAW-TTATGTDB-2024::dieu_58::khoan_3::0361`
- Actual citations: ``
- Retrieved chunks: `TT-65-2024-BCA::dieu_6::khoan_5::diem_b::0030, TT-65-2024-BCA::dieu_1::0002, TT-65-2024-BCA::dieu_6::khoan_5::diem_a::0029, TT-65-2024-BCA::dieu_11::khoan_3::0055, TT-65-2024-BCA::section_or_paragraph::0001, TT-65-2024-BCA::dieu_3::0008, TT-65-2024-BCA::dieu_5::khoan_1::diem_a::0013, TT-65-2024-BCA::dieu_2::khoan_3::0006, TT-65-2024-BCA::dieu_7::khoan_3::diem_b::0037, TT-65-2024-BCA::dieu_8::khoan_7::0046`
- Missing facts: `1`
- Triggered forbidden claims: `0`
- Suggested next action: `phase5_graph_validity_candidate`

## H3-012

- Buckets: `missing_fact, missing_citation, over_refusal`
- Split: `test`
- Reasoning: `single_hop`
- Answerable: `True`
- Refused: `True` expected `False`
- Question: Người thuê xe tự lái có được dùng xe thuê để chở khách hoặc chở hàng có thu tiền không?
- Expected citations: `LAW-DUONGBO-2024::dieu_78::khoan_3::0711`
- Actual citations: ``
- Retrieved chunks: `LAW-TTATGTDB-2024::dieu_34::khoan_1::diem_a::0082, LAW-TTATGTDB-2024::dieu_40::khoan_2::diem_c::0173, LAW-TTATGTDB-2024::dieu_34::khoan_1::diem_dd::0086, LAW-TTATGTDB-2024::dieu_33::khoan_3::diem_dd::0072, LAW-TTATGTDB-2024::dieu_47::khoan_1::diem_c::0241, LAW-TTATGTDB-2024::dieu_33::khoan_3::diem_e::0073, LAW-TTATGTDB-2024::dieu_45::khoan_1::diem_d::0220, LAW-TTATGTDB-2024::dieu_47::khoan_1::diem_d::0242, LAW-TTATGTDB-2024::dieu_33::khoan_4::diem_d::0078, LAW-TTATGTDB-2024::dieu_89::khoan_2::diem_dd::0628`
- Missing facts: `1`
- Triggered forbidden claims: `0`
- Suggested next action: `phase4_rerank_candidate`

## H3-015

- Buckets: `missing_fact, missing_citation, over_refusal`
- Split: `test`
- Reasoning: `single_hop`
- Answerable: `True`
- Refused: `True` expected `False`
- Question: Vận tải người nội bộ bằng xe ô tô là việc cơ quan, tổ chức dùng xe để chở những nhóm người nào?
- Expected citations: `LAW-DUONGBO-2024::dieu_56::khoan_12::diem_a::0552`
- Actual citations: ``
- Retrieved chunks: `LAW-TTATGTDB-2024::dieu_2::khoan_13::0016, LAW-TTATGTDB-2024::dieu_64::khoan_2::0419, LAW-TTATGTDB-2024::dieu_64::0417, LAW-TTATGTDB-2024::dieu_34::khoan_1::diem_a::0082, LAW-TTATGTDB-2024::dieu_61::khoan_7::0395, LAW-TTATGTDB-2024::dieu_47::khoan_1::diem_c::0241, LAW-TTATGTDB-2024::dieu_64::khoan_1::0418, LAW-TTATGTDB-2024::dieu_45::khoan_1::diem_dd::0221, LAW-TTATGTDB-2024::dieu_34::khoan_1::diem_d::0085, LAW-TTATGTDB-2024::dieu_9::khoan_10::0077`
- Missing facts: `1`
- Triggered forbidden claims: `0`
- Suggested next action: `phase4_rerank_candidate`

## H3-017

- Buckets: `missing_fact, missing_citation, over_refusal`
- Split: `test`
- Reasoning: `single_hop`
- Answerable: `True`
- Refused: `True` expected `False`
- Question: Đơn vị kinh doanh vận tải hành khách có được dùng lái xe bị trừ hết điểm hoặc đang bị tước giấy phép để điều khiển phương tiện không?
- Expected citations: `LAW-DUONGBO-2024::dieu_58::khoan_2::diem_g::0576`
- Actual citations: ``
- Retrieved chunks: `TT-65-2024-BCA::dieu_11::khoan_3::0055, TT-65-2024-BCA::dieu_1::0002, TT-65-2024-BCA::dieu_6::khoan_5::diem_a::0029, TT-65-2024-BCA::dieu_6::khoan_5::diem_b::0030, TT-65-2024-BCA::dieu_2::khoan_3::0006, TT-65-2024-BCA::dieu_7::khoan_3::diem_b::0037, TT-65-2024-BCA::dieu_3::0008, TT-65-2024-BCA::dieu_7::khoan_3::diem_a::0036, TT-65-2024-BCA::dieu_5::khoan_1::diem_a::0013, TT-65-2024-BCA::dieu_6::khoan_1::diem_a::0018`
- Missing facts: `1`
- Triggered forbidden claims: `0`
- Suggested next action: `phase4_rerank_candidate`

## H3-021

- Buckets: `missing_fact, missing_citation, over_refusal`
- Split: `test`
- Reasoning: `single_hop`
- Answerable: `True`
- Refused: `True` expected `False`
- Question: Đoạn đường có trường học xây dựng mới thì chủ đầu tư trường học phải phối hợp với ai để bố trí điểm dừng, đỗ xe?
- Expected citations: `LAW-DUONGBO-2024::dieu_28::khoan_8::0306`
- Actual citations: ``
- Retrieved chunks: `LAW-TTATGTDB-2024::dieu_46::khoan_3::0234, LAW-TTATGTDB-2024::dieu_46::khoan_6::0237, LAW-TTATGTDB-2024::dieu_6::khoan_2::0043, LAW-TTATGTDB-2024::dieu_6::khoan_3::0044, LAW-TTATGTDB-2024::dieu_12::khoan_3::diem_e::0136, LAW-TTATGTDB-2024::dieu_46::khoan_1::diem_b::0232, LAW-TTATGTDB-2024::dieu_46::khoan_5::0236, LAW-TTATGTDB-2024::dieu_4::khoan_3::0029, LAW-TTATGTDB-2024::dieu_41::khoan_1::diem_b::0179, LAW-TTATGTDB-2024::dieu_18::khoan_1::0180`
- Missing facts: `1`
- Triggered forbidden claims: `0`
- Suggested next action: `phase4_rerank_candidate`

## H3-024

- Buckets: `missing_fact, missing_citation, over_refusal`
- Split: `test`
- Reasoning: `single_hop`
- Answerable: `True`
- Refused: `True` expected `False`
- Question: Đơn vị kinh doanh dịch vụ bãi đỗ xe có quyền từ chối phục vụ chủ phương tiện trong trường hợp nào?
- Expected citations: `LAW-DUONGBO-2024::dieu_73::khoan_3::diem_e::0685`
- Actual citations: ``
- Retrieved chunks: `LAW-TTATGTDB-2024::dieu_43::khoan_1::0204, LAW-TTATGTDB-2024::dieu_27::khoan_2::diem_d::0022, LAW-TTATGTDB-2024::dieu_80::khoan_3::0547, LAW-TTATGTDB-2024::dieu_39::khoan_5::diem_b::0159, LAW-TTATGTDB-2024::dieu_68::khoan_2::0464, LAW-TTATGTDB-2024::dieu_82::khoan_1::0557, LAW-TTATGTDB-2024::dieu_52::khoan_3::diem_b::0279, LAW-TTATGTDB-2024::dieu_82::khoan_5::0561, LAW-TTATGTDB-2024::dieu_81::khoan_5::0554, LAW-TTATGTDB-2024::dieu_38::khoan_2::diem_c::0144`
- Missing facts: `1`
- Triggered forbidden claims: `0`
- Suggested next action: `phase4_rerank_candidate`

## H3-027

- Buckets: `missing_fact, missing_citation, over_refusal`
- Split: `test`
- Reasoning: `single_hop`
- Answerable: `True`
- Refused: `True` expected `False`
- Question: Ai có thẩm quyền phục hồi điểm giấy phép lái xe sau kiểm tra kiến thức pháp luật theo NĐ168?
- Expected citations: `ND-168-2024::dieu_51::khoan_1::diem_b::0942`
- Actual citations: ``
- Retrieved chunks: `TT-65-2024-BCA::dieu_6::khoan_5::diem_b::0030, TT-65-2024-BCA::dieu_6::khoan_5::diem_a::0029, TT-65-2024-BCA::section_or_paragraph::0001, TT-65-2024-BCA::dieu_8::khoan_7::0046, TT-65-2024-BCA::dieu_11::khoan_3::0055, TT-65-2024-BCA::dieu_1::0002, TT-65-2024-BCA::dieu_5::khoan_1::diem_c::0015, TT-65-2024-BCA::dieu_3::0008, TT-65-2024-BCA::dieu_7::khoan_1::diem_b::0033, TT-65-2024-BCA::dieu_5::khoan_1::diem_a::0013`
- Missing facts: `1`
- Triggered forbidden claims: `0`
- Suggested next action: `phase4_rerank_candidate`

## H3-028

- Buckets: `missing_fact, missing_citation, over_refusal`
- Split: `test`
- Reasoning: `single_hop`
- Answerable: `True`
- Refused: `True` expected `False`
- Question: Sau khi người bị trừ hết điểm GPLX đạt kiểm tra kiến thức, dữ liệu điểm được phục hồi như thế nào?
- Expected citations: `ND-168-2024::dieu_51::khoan_3::diem_a::0946`
- Actual citations: ``
- Retrieved chunks: `TT-65-2024-BCA::dieu_6::khoan_5::diem_b::0030, TT-65-2024-BCA::dieu_6::khoan_5::diem_a::0029, TT-65-2024-BCA::dieu_11::khoan_3::0055, TT-65-2024-BCA::dieu_5::khoan_1::diem_a::0013, TT-65-2024-BCA::dieu_1::0002, TT-65-2024-BCA::dieu_3::0008, TT-65-2024-BCA::dieu_6::khoan_3::diem_c::0024, TT-65-2024-BCA::dieu_6::khoan_3::diem_d::0025, TT-65-2024-BCA::dieu_6::khoan_3::diem_b::0023, TT-65-2024-BCA::dieu_6::khoan_3::diem_dd::0026`
- Missing facts: `1`
- Triggered forbidden claims: `0`
- Suggested next action: `phase4_rerank_candidate`

