# C3 root-cause report

Scope: diagnostic only. H1 failed cases are not used for tuning.

## H2 failure cases

### H1-B036

Query: Biển số đã cấp theo quy định cũ có phải đổi ngay chỉ vì quy định đăng ký xe mới bắt đầu có hiệu lực không?

Expected chunks: `TT-79-2024-BCA::dieu_39::khoan_1::0318, TT-79-2024-BCA::dieu_39::khoan_3::0320`

Root-cause hypothesis: `expected_inside_rankdepth_below_top10, same_article_or_same_doc_neighbor_needed, correct_doc_wrong_chunk`

Expected ranks in full BM25 depth-50:
- `TT-79-2024-BCA::dieu_39::khoan_1::0318`: `15`
- `TT-79-2024-BCA::dieu_39::khoan_3::0320`: `3`

Control top-10:

- `TT-79-2024-BCA::dieu_14::khoan_2::diem_c::0099`
- `TT-79-2024-BCA::dieu_14::khoan_2::diem_b::0098`
- `TT-79-2024-BCA::dieu_39::khoan_3::0320`
- `TT-79-2024-BCA::dieu_33::khoan_17::0263`
- `TT-79-2024-BCA::dieu_20::khoan_3::diem_b::0141`
- `TT-79-2024-BCA::dieu_14::khoan_1::diem_d::0096`
- `TT-79-2024-BCA::dieu_37::khoan_7::0310`
- `TT-79-2024-BCA::dieu_20::khoan_3::diem_a::0140`
- `TT-79-2024-BCA::dieu_39::khoan_6::0323`
- `TT-79-2024-BCA::dieu_39::khoan_1::0318`

C1 top-10:

- `TT-79-2024-BCA::dieu_14::khoan_2::diem_c::0099`
- `TT-79-2024-BCA::dieu_14::khoan_2::diem_b::0098`
- `TT-79-2024-BCA::dieu_39::khoan_3::0320`
- `TT-79-2024-BCA::dieu_33::khoan_17::0263`
- `TT-79-2024-BCA::dieu_20::khoan_3::diem_b::0141`
- `TT-47-2024-BGTVT::dieu_35::khoan_2::diem_a::0280`
- `TT-47-2024-BGTVT::dieu_35::khoan_2::diem_b::0281`
- `TT-79-2024-BCA::dieu_14::khoan_1::diem_d::0096`
- `TT-47-2024-BGTVT::dieu_35::khoan_2::0290`
- `ND-168-2024::dieu_3::khoan_4::diem_b::0039`

### H1-B008

Query: Có thể nhờ người khác làm thủ tục đăng ký kiểm tra kiến thức để phục hồi điểm giấy phép lái xe thay mình không?

Expected chunks: `TT-65-2024-BCA::dieu_7::khoan_2::diem_b::0035, TT-65-2024-BCA::dieu_7::khoan_3::diem_b::0037, TT-65-2024-BCA::dieu_7::khoan_6::0038`

Root-cause hypothesis: `expected_inside_rankdepth_below_top10, expected_outside_rankdepth50, correct_doc_wrong_chunk`

Expected ranks in full BM25 depth-50:
- `TT-65-2024-BCA::dieu_7::khoan_2::diem_b::0035`: `None`
- `TT-65-2024-BCA::dieu_7::khoan_3::diem_b::0037`: `12`
- `TT-65-2024-BCA::dieu_7::khoan_6::0038`: `None`

Control top-10:

- `TT-65-2024-BCA::dieu_6::khoan_5::diem_b::0030`
- `TT-65-2024-BCA::dieu_11::khoan_3::0055`
- `TT-65-2024-BCA::dieu_7::khoan_3::diem_b::0037`
- `TT-65-2024-BCA::dieu_7::khoan_3::diem_a::0036`
- `TT-65-2024-BCA::section_or_paragraph::0001`
- `TT-65-2024-BCA::dieu_6::khoan_5::diem_a::0029`
- `TT-65-2024-BCA::dieu_1::0002`
- `TT-65-2024-BCA::dieu_7::khoan_6::0038`
- `TT-65-2024-BCA::dieu_6::khoan_3::diem_e::0027`
- `TT-65-2024-BCA::dieu_6::khoan_3::diem_a::0022`

C1 top-10:

- `TT-65-2024-BCA::dieu_6::khoan_5::diem_b::0030`
- `ND-168-2024::dieu_3::khoan_4::diem_a::0038`
- `ND-168-2024::dieu_3::khoan_4::diem_b::0039`
- `ND-168-2024::dieu_51::khoan_2::diem_c::0945`
- `ND-168-2024::dieu_51::khoan_3::diem_a::0946`
- `TT-79-2024-BCA::dieu_26::khoan_1::diem_b::0180`
- `TT-65-2024-BCA::dieu_11::khoan_3::0055`
- `ND-168-2024::dieu_51::khoan_3::diem_c::0948`
- `TT-79-2024-BCA::dieu_6::khoan_5::diem_b::0045`
- `TT-79-2024-BCA::dieu_26::khoan_1::diem_d::0178`

## Dev/validation control metrics

- cases: `87`
- all R@10: `0.655`
- chunk R@10: `0.711`
- doc R@10: `0.828`
- MRR@10: `0.616`
