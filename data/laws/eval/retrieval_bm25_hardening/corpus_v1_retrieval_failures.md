# Corpus v1 retrieval failures

## nd238_d20_k5_n_amendment::text_only::base

- Query: `diem n khoan 5 Dieu 20 duoc bo sung boi Nghi dinh 238`
- Mode: `bm25`
- Failure types: `wrong_article`
- Expected docs: `ND-238-2026`
- Matched docs: `ND-238-2026, ND-168-2024, ND-238-2026, ND-168-2024, ND-168-2024, ND-168-2024, ND-238-2026, ND-238-2026, TT-47-2024-BGTVT, ND-238-2026`
- Matched chunks: `ND-238-2026::dieu_19::khoan_7::0116, ND-168-2024::dieu_52::khoan_5::diem_d::0958, ND-238-2026::dieu_21::khoan_4::0108, ND-168-2024::dieu_52::khoan_5::diem_b::0956, ND-168-2024::dieu_52::khoan_8::diem_e::0969, ND-168-2024::dieu_52::khoan_1::diem_n::0973, ND-238-2026::dieu_19::khoan_6::0115, ND-238-2026::dieu_11::khoan_2::0041, TT-47-2024-BGTVT::dieu_21::khoan_1::diem_h::0172, ND-238-2026::section_or_paragraph::0001`

## nd238_d20_k5_n_amendment::text_only::normalized

- Query: `diem n khoan 5 Dieu 20 duoc bo sung boi Nghi dinh 238`
- Mode: `bm25`
- Failure types: `wrong_article`
- Expected docs: `ND-238-2026`
- Matched docs: `ND-238-2026, ND-168-2024, ND-238-2026, ND-168-2024, ND-168-2024, ND-168-2024, ND-238-2026, ND-238-2026, TT-47-2024-BGTVT, ND-238-2026`
- Matched chunks: `ND-238-2026::dieu_19::khoan_7::0116, ND-168-2024::dieu_52::khoan_5::diem_d::0958, ND-238-2026::dieu_21::khoan_4::0108, ND-168-2024::dieu_52::khoan_5::diem_b::0956, ND-168-2024::dieu_52::khoan_8::diem_e::0969, ND-168-2024::dieu_52::khoan_1::diem_n::0973, ND-238-2026::dieu_19::khoan_6::0115, ND-238-2026::dieu_11::khoan_2::0041, TT-47-2024-BGTVT::dieu_21::khoan_1::diem_h::0172, ND-238-2026::section_or_paragraph::0001`

## nd168_emissions_conditional_validity::text_only::base

- Query: `diem b khoan 1 Dieu 32 Nghi dinh 168 co hieu luc khi nao kiem dinh khi thai xe may`
- Mode: `bm25`
- Failure types: `wrong_article`
- Expected docs: `ND-168-2024`
- Matched docs: `ND-168-2024, TT-47-2024-BGTVT, ND-238-2026, TT-47-2024-BGTVT, TT-47-2024-BGTVT, TT-47-2024-BGTVT, TT-47-2024-BGTVT, LAW-TTATGTDB-2024, TT-47-2024-BGTVT, ND-238-2026`
- Matched chunks: `ND-168-2024::dieu_53::khoan_2::0982, TT-47-2024-BGTVT::dieu_27::khoan_3::diem_b::0230, ND-238-2026::dieu_21::0107, TT-47-2024-BGTVT::dieu_27::khoan_3::diem_a::0229, TT-47-2024-BGTVT::dieu_29::khoan_5::0240, TT-47-2024-BGTVT::dieu_28::khoan_1::0232, TT-47-2024-BGTVT::dieu_9::khoan_2::diem_b::0056, LAW-TTATGTDB-2024::dieu_42::khoan_2::0191, TT-47-2024-BGTVT::dieu_27::khoan_2::diem_b::0228, ND-238-2026::dieu_19::khoan_10::0118`

## nd168_emissions_conditional_validity::enriched_text_lite::normalized

- Query: `diem b khoan 1 Dieu 32 Nghi dinh 168 co hieu luc khi nao kiem dinh khi thai xe may`
- Mode: `bm25`
- Failure types: `wrong_article`
- Expected docs: `ND-168-2024`
- Matched docs: `ND-168-2024, TT-47-2024-BGTVT, TT-47-2024-BGTVT, TT-47-2024-BGTVT, TT-47-2024-BGTVT, TT-47-2024-BGTVT, TT-47-2024-BGTVT, TT-47-2024-BGTVT, TT-47-2024-BGTVT, TT-47-2024-BGTVT`
- Matched chunks: `ND-168-2024::dieu_53::khoan_2::0982, TT-47-2024-BGTVT::dieu_27::khoan_2::diem_b::0228, TT-47-2024-BGTVT::dieu_27::khoan_2::diem_a::0227, TT-47-2024-BGTVT::dieu_27::khoan_3::diem_b::0230, TT-47-2024-BGTVT::dieu_27::khoan_3::diem_a::0229, TT-47-2024-BGTVT::dieu_28::khoan_2::diem_b::0234, TT-47-2024-BGTVT::dieu_27::khoan_1::0226, TT-47-2024-BGTVT::dieu_28::khoan_1::0232, TT-47-2024-BGTVT::dieu_27::0225, TT-47-2024-BGTVT::dieu_28::khoan_2::diem_a::0233`

## law_vehicle_registration_expired_plate::enriched_text_lite::base

- Query: `bien so xe het han su dung thi can doi chung nhan dang ky xe khong`
- Mode: `bm25`
- Failure types: `wrong_doc`
- Expected docs: `LAW-TTATGTDB-2024`
- Matched docs: `TT-79-2024-BCA, TT-13-2025-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA`
- Matched chunks: `TT-79-2024-BCA::dieu_27::khoan_1::diem_a::0179, TT-13-2025-BCA::dieu_12::khoan_8::0171, TT-79-2024-BCA::dieu_37::khoan_7::0315, TT-79-2024-BCA::dieu_27::khoan_1::diem_b::0180, TT-79-2024-BCA::dieu_18::khoan_5::0128, TT-79-2024-BCA::dieu_27::khoan_2::diem_b::0184, TT-79-2024-BCA::dieu_3::khoan_3::diem_c::0013, TT-79-2024-BCA::dieu_25::khoan_2::0171, TT-79-2024-BCA::dieu_39::khoan_7::0329, TT-79-2024-BCA::dieu_6::khoan_6::0048`

## law_vehicle_registration_expired_plate::enriched_text_lite::normalized

- Query: `bien so xe het han su dung thi can doi chung nhan dang ky xe khong`
- Mode: `bm25`
- Failure types: `wrong_doc`
- Expected docs: `LAW-TTATGTDB-2024`
- Matched docs: `TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-13-2025-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA`
- Matched chunks: `TT-79-2024-BCA::dieu_27::khoan_1::diem_a::0179, TT-79-2024-BCA::dieu_3::khoan_3::diem_c::0013, TT-79-2024-BCA::dieu_27::khoan_2::diem_b::0184, TT-13-2025-BCA::dieu_12::khoan_8::0171, TT-79-2024-BCA::dieu_27::khoan_1::diem_b::0180, TT-79-2024-BCA::dieu_18::khoan_5::0128, TT-79-2024-BCA::dieu_25::khoan_2::0171, TT-79-2024-BCA::dieu_14::khoan_2::diem_b::0099, TT-79-2024-BCA::dieu_37::khoan_7::0315, TT-79-2024-BCA::dieu_27::khoan_1::diem_c::0181`

## law_vehicle_registration_expired_plate::enriched_text_lite::normalized_rerank

- Query: `bien so xe het han su dung thi can doi chung nhan dang ky xe khong`
- Mode: `bm25`
- Failure types: `wrong_doc`
- Expected docs: `LAW-TTATGTDB-2024`
- Matched docs: `TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-13-2025-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA`
- Matched chunks: `TT-79-2024-BCA::dieu_27::khoan_1::diem_a::0179, TT-79-2024-BCA::dieu_3::khoan_3::diem_c::0013, TT-79-2024-BCA::dieu_27::khoan_2::diem_b::0184, TT-13-2025-BCA::dieu_12::khoan_8::0171, TT-79-2024-BCA::dieu_27::khoan_1::diem_b::0180, TT-79-2024-BCA::dieu_18::khoan_5::0128, TT-79-2024-BCA::dieu_25::khoan_2::0171, TT-79-2024-BCA::dieu_14::khoan_2::diem_b::0099, TT-79-2024-BCA::dieu_37::khoan_7::0315, TT-79-2024-BCA::dieu_27::khoan_1::diem_c::0181`
