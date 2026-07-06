# Corpus v1 retrieval failures

## gqv2_dev_gqv2_ret_law_ttatgtdb_stop_vehicle_definition::text_only::base

- Query: `Dừng xe được định nghĩa thế nào và người lái phải tuân thủ điều gì khi dừng xe theo Luật Trật tự, an toàn giao thông đường bộ?`
- Mode: `bm25`
- Failure types: `wrong_article`
- Expected docs: `LAW-TTATGTDB-2024`
- Matched docs: `LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-DUONGBO-2024, LAW-DUONGBO-2024, ND-168-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, TT-65-2024-BCA, LAW-TTATGTDB-2024`
- Matched chunks: `LAW-TTATGTDB-2024::dieu_57::khoan_8::diem_b::0354, LAW-TTATGTDB-2024::dieu_25::khoan_1::diem_c::0009, LAW-DUONGBO-2024::dieu_70::khoan_3::0659, LAW-DUONGBO-2024::dieu_63::khoan_2::0620, ND-168-2024::dieu_51::khoan_3::diem_a::0946, LAW-TTATGTDB-2024::dieu_71::khoan_1::diem_b::0477, LAW-TTATGTDB-2024::dieu_65::khoan_6::diem_c::0445, LAW-TTATGTDB-2024::dieu_26::khoan_2::0015, TT-65-2024-BCA::dieu_3::0008, LAW-TTATGTDB-2024::dieu_44::khoan_2::0212`

## gqv2_dev_gqv2_ret_law_ttatgtdb_stop_vehicle_definition::text_only::normalized

- Query: `Dừng xe được định nghĩa thế nào và người lái phải tuân thủ điều gì khi dừng xe theo Luật Trật tự, an toàn giao thông đường bộ?`
- Mode: `bm25`
- Failure types: `wrong_article`
- Expected docs: `LAW-TTATGTDB-2024`
- Matched docs: `LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-DUONGBO-2024, ND-168-2024, LAW-DUONGBO-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, TT-65-2024-BCA, LAW-TTATGTDB-2024`
- Matched chunks: `LAW-TTATGTDB-2024::dieu_57::khoan_8::diem_b::0354, LAW-TTATGTDB-2024::dieu_25::khoan_1::diem_c::0009, LAW-DUONGBO-2024::dieu_70::khoan_3::0659, ND-168-2024::dieu_51::khoan_3::diem_a::0946, LAW-DUONGBO-2024::dieu_63::khoan_2::0620, LAW-TTATGTDB-2024::dieu_71::khoan_1::diem_b::0477, LAW-TTATGTDB-2024::dieu_65::khoan_6::diem_c::0445, LAW-TTATGTDB-2024::dieu_44::khoan_2::0212, TT-65-2024-BCA::dieu_9::0048, LAW-TTATGTDB-2024::dieu_58::khoan_1::0359`

## gqv2_dev_gqv2_ret_law_ttatgtdb_stop_vehicle_definition::text_only::normalized_rerank

- Query: `Dừng xe được định nghĩa thế nào và người lái phải tuân thủ điều gì khi dừng xe theo Luật Trật tự, an toàn giao thông đường bộ?`
- Mode: `bm25`
- Failure types: `wrong_article`
- Expected docs: `LAW-TTATGTDB-2024`
- Matched docs: `LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-DUONGBO-2024, ND-168-2024, LAW-DUONGBO-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, TT-65-2024-BCA, LAW-TTATGTDB-2024`
- Matched chunks: `LAW-TTATGTDB-2024::dieu_57::khoan_8::diem_b::0354, LAW-TTATGTDB-2024::dieu_25::khoan_1::diem_c::0009, LAW-DUONGBO-2024::dieu_70::khoan_3::0659, ND-168-2024::dieu_51::khoan_3::diem_a::0946, LAW-DUONGBO-2024::dieu_63::khoan_2::0620, LAW-TTATGTDB-2024::dieu_71::khoan_1::diem_b::0477, LAW-TTATGTDB-2024::dieu_65::khoan_6::diem_c::0445, LAW-TTATGTDB-2024::dieu_44::khoan_2::0212, TT-65-2024-BCA::dieu_9::0048, LAW-TTATGTDB-2024::dieu_58::khoan_1::0359`

## gqv2_dev_gqv2_ret_law_ttatgtdb_stop_vehicle_definition::enriched_text_lite::base

- Query: `Dừng xe được định nghĩa thế nào và người lái phải tuân thủ điều gì khi dừng xe theo Luật Trật tự, an toàn giao thông đường bộ?`
- Mode: `bm25`
- Failure types: `wrong_article`
- Expected docs: `LAW-TTATGTDB-2024`
- Matched docs: `LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, ND-168-2024, LAW-DUONGBO-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, ND-241-2026`
- Matched chunks: `LAW-TTATGTDB-2024::dieu_57::khoan_8::diem_b::0354, LAW-TTATGTDB-2024::dieu_71::khoan_1::diem_b::0477, LAW-TTATGTDB-2024::dieu_71::khoan_1::diem_c::0478, LAW-TTATGTDB-2024::dieu_25::khoan_1::diem_c::0009, ND-168-2024::dieu_7::khoan_2::diem_e::0141, LAW-DUONGBO-2024::dieu_56::khoan_3::0540, LAW-TTATGTDB-2024::dieu_65::khoan_6::diem_c::0445, LAW-TTATGTDB-2024::dieu_66::khoan_2::0451, LAW-TTATGTDB-2024::dieu_55::khoan_3::diem_a::0307, ND-241-2026::dieu_22::0168`

## gqv2_dev_gqv2_ret_law_ttatgtdb_stop_vehicle_definition::enriched_text_lite::normalized

- Query: `Dừng xe được định nghĩa thế nào và người lái phải tuân thủ điều gì khi dừng xe theo Luật Trật tự, an toàn giao thông đường bộ?`
- Mode: `bm25`
- Failure types: `wrong_article`
- Expected docs: `LAW-TTATGTDB-2024`
- Matched docs: `LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-DUONGBO-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024`
- Matched chunks: `LAW-TTATGTDB-2024::dieu_57::khoan_8::diem_b::0354, LAW-TTATGTDB-2024::dieu_71::khoan_1::diem_c::0478, LAW-TTATGTDB-2024::dieu_71::khoan_1::diem_b::0477, LAW-TTATGTDB-2024::dieu_71::khoan_1::diem_a::0476, LAW-DUONGBO-2024::dieu_56::khoan_3::0540, LAW-TTATGTDB-2024::dieu_65::khoan_6::diem_c::0445, LAW-TTATGTDB-2024::dieu_55::khoan_3::diem_a::0307, LAW-TTATGTDB-2024::dieu_65::khoan_5::diem_a::0438, LAW-TTATGTDB-2024::dieu_65::khoan_6::diem_d::0446, LAW-TTATGTDB-2024::dieu_65::khoan_6::diem_a::0443`

## gqv2_dev_gqv2_ret_law_ttatgtdb_stop_vehicle_definition::enriched_text_lite::normalized_rerank

- Query: `Dừng xe được định nghĩa thế nào và người lái phải tuân thủ điều gì khi dừng xe theo Luật Trật tự, an toàn giao thông đường bộ?`
- Mode: `bm25`
- Failure types: `wrong_article`
- Expected docs: `LAW-TTATGTDB-2024`
- Matched docs: `LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-DUONGBO-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024`
- Matched chunks: `LAW-TTATGTDB-2024::dieu_57::khoan_8::diem_b::0354, LAW-TTATGTDB-2024::dieu_71::khoan_1::diem_c::0478, LAW-TTATGTDB-2024::dieu_71::khoan_1::diem_b::0477, LAW-TTATGTDB-2024::dieu_71::khoan_1::diem_a::0476, LAW-DUONGBO-2024::dieu_56::khoan_3::0540, LAW-TTATGTDB-2024::dieu_65::khoan_6::diem_c::0445, LAW-TTATGTDB-2024::dieu_55::khoan_3::diem_a::0307, LAW-TTATGTDB-2024::dieu_65::khoan_5::diem_a::0438, LAW-TTATGTDB-2024::dieu_65::khoan_6::diem_d::0446, LAW-TTATGTDB-2024::dieu_65::khoan_6::diem_a::0443`

## gqv2_dev_gqv2_ret_law_ttatgtdb_stop_vehicle_definition::enriched_text_full::base

- Query: `Dừng xe được định nghĩa thế nào và người lái phải tuân thủ điều gì khi dừng xe theo Luật Trật tự, an toàn giao thông đường bộ?`
- Mode: `bm25`
- Failure types: `wrong_doc`
- Expected docs: `LAW-TTATGTDB-2024`
- Matched docs: `ND-168-2024, LAW-TTATGTDB-2024, ND-168-2024, ND-168-2024, LAW-TTATGTDB-2024, ND-168-2024, ND-168-2024, TT-105-2026-BCA, ND-168-2024, ND-241-2026`
- Matched chunks: `ND-168-2024::dieu_7::khoan_2::diem_e::0141, LAW-TTATGTDB-2024::dieu_57::khoan_8::diem_b::0354, ND-168-2024::dieu_6::khoan_2::diem_dd::0070, ND-168-2024::dieu_8::khoan_2::diem_c::0191, LAW-TTATGTDB-2024::dieu_71::khoan_1::diem_b::0477, ND-168-2024::dieu_6::khoan_5::diem_d::0094, ND-168-2024::dieu_6::khoan_3::diem_dd::0074, TT-105-2026-BCA::dieu_7::khoan_2::0033, ND-168-2024::dieu_8::khoan_6::diem_e::0214, ND-241-2026::dieu_22::0168`

## gqv2_dev_gqv2_ret_law_ttatgtdb_stop_vehicle_definition::enriched_text_full::normalized

- Query: `Dừng xe được định nghĩa thế nào và người lái phải tuân thủ điều gì khi dừng xe theo Luật Trật tự, an toàn giao thông đường bộ?`
- Mode: `bm25`
- Failure types: `wrong_article`
- Expected docs: `LAW-TTATGTDB-2024`
- Matched docs: `LAW-TTATGTDB-2024, ND-168-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, TT-105-2026-BCA, ND-168-2024, ND-168-2024, ND-168-2024, TT-65-2024-BCA, ND-168-2024`
- Matched chunks: `LAW-TTATGTDB-2024::dieu_57::khoan_8::diem_b::0354, ND-168-2024::dieu_7::khoan_2::diem_e::0141, LAW-TTATGTDB-2024::dieu_71::khoan_1::diem_b::0477, LAW-TTATGTDB-2024::dieu_71::khoan_1::diem_c::0478, TT-105-2026-BCA::dieu_7::khoan_2::0033, ND-168-2024::dieu_6::khoan_5::diem_d::0094, ND-168-2024::dieu_6::khoan_2::diem_dd::0070, ND-168-2024::dieu_8::khoan_2::diem_c::0191, TT-65-2024-BCA::dieu_11::khoan_3::0055, ND-168-2024::dieu_6::khoan_3::diem_dd::0074`

## gqv2_dev_gqv2_ret_law_ttatgtdb_stop_vehicle_definition::enriched_text_full::normalized_rerank

- Query: `Dừng xe được định nghĩa thế nào và người lái phải tuân thủ điều gì khi dừng xe theo Luật Trật tự, an toàn giao thông đường bộ?`
- Mode: `bm25`
- Failure types: `wrong_article`
- Expected docs: `LAW-TTATGTDB-2024`
- Matched docs: `LAW-TTATGTDB-2024, ND-168-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, TT-105-2026-BCA, ND-168-2024, ND-168-2024, ND-168-2024, TT-65-2024-BCA, ND-168-2024`
- Matched chunks: `LAW-TTATGTDB-2024::dieu_57::khoan_8::diem_b::0354, ND-168-2024::dieu_7::khoan_2::diem_e::0141, LAW-TTATGTDB-2024::dieu_71::khoan_1::diem_b::0477, LAW-TTATGTDB-2024::dieu_71::khoan_1::diem_c::0478, TT-105-2026-BCA::dieu_7::khoan_2::0033, ND-168-2024::dieu_6::khoan_5::diem_d::0094, ND-168-2024::dieu_6::khoan_2::diem_dd::0070, ND-168-2024::dieu_8::khoan_2::diem_c::0191, TT-65-2024-BCA::dieu_11::khoan_3::0055, ND-168-2024::dieu_6::khoan_3::diem_dd::0074`

## gqv2_dev_gqv2_ret_law_ttatgtdb_priority_vehicles::text_only::base

- Query: `Theo Luật Trật tự, an toàn giao thông đường bộ, xe ưu tiên gồm đầy đủ những loại nào?`
- Mode: `bm25`
- Failure types: `wrong_clause`
- Expected docs: `LAW-TTATGTDB-2024`
- Matched docs: `LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-DUONGBO-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-DUONGBO-2024, ND-168-2024, LAW-TTATGTDB-2024`
- Matched chunks: `LAW-TTATGTDB-2024::dieu_27::khoan_2::diem_dd::0023, LAW-TTATGTDB-2024::dieu_27::khoan_2::diem_b::0020, LAW-TTATGTDB-2024::dieu_27::khoan_2::diem_c::0021, LAW-TTATGTDB-2024::dieu_22::khoan_1::0216, LAW-DUONGBO-2024::dieu_57::khoan_2::0563, LAW-TTATGTDB-2024::dieu_27::khoan_2::diem_d::0022, LAW-TTATGTDB-2024::dieu_23::khoan_2::diem_d::0224, LAW-DUONGBO-2024::dieu_61::khoan_3::0604, ND-168-2024::dieu_3::khoan_3::diem_e::0029, LAW-TTATGTDB-2024::dieu_27::khoan_2::diem_a::0019`

## gqv2_dev_gqv2_ret_law_ttatgtdb_priority_vehicles::text_only::normalized

- Query: `Theo Luật Trật tự, an toàn giao thông đường bộ, xe ưu tiên gồm đầy đủ những loại nào?`
- Mode: `bm25`
- Failure types: `wrong_clause`
- Expected docs: `LAW-TTATGTDB-2024`
- Matched docs: `LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-DUONGBO-2024, LAW-TTATGTDB-2024, ND-168-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-DUONGBO-2024, ND-168-2024`
- Matched chunks: `LAW-TTATGTDB-2024::dieu_27::khoan_2::diem_dd::0023, LAW-TTATGTDB-2024::dieu_27::khoan_2::diem_b::0020, LAW-TTATGTDB-2024::dieu_27::khoan_2::diem_c::0021, LAW-DUONGBO-2024::dieu_57::khoan_2::0563, LAW-TTATGTDB-2024::dieu_22::khoan_1::0216, ND-168-2024::dieu_3::khoan_3::diem_e::0029, LAW-TTATGTDB-2024::dieu_27::khoan_2::diem_d::0022, LAW-TTATGTDB-2024::dieu_7::khoan_1::diem_h::0053, LAW-DUONGBO-2024::dieu_61::khoan_3::0604, ND-168-2024::dieu_32::khoan_10::0615`

## gqv2_dev_gqv2_ret_law_ttatgtdb_priority_vehicles::text_only::normalized_rerank

- Query: `Theo Luật Trật tự, an toàn giao thông đường bộ, xe ưu tiên gồm đầy đủ những loại nào?`
- Mode: `bm25`
- Failure types: `wrong_clause`
- Expected docs: `LAW-TTATGTDB-2024`
- Matched docs: `LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-DUONGBO-2024, LAW-TTATGTDB-2024, ND-168-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-DUONGBO-2024, ND-168-2024`
- Matched chunks: `LAW-TTATGTDB-2024::dieu_27::khoan_2::diem_dd::0023, LAW-TTATGTDB-2024::dieu_27::khoan_2::diem_b::0020, LAW-TTATGTDB-2024::dieu_27::khoan_2::diem_c::0021, LAW-DUONGBO-2024::dieu_57::khoan_2::0563, LAW-TTATGTDB-2024::dieu_22::khoan_1::0216, ND-168-2024::dieu_3::khoan_3::diem_e::0029, LAW-TTATGTDB-2024::dieu_27::khoan_2::diem_d::0022, LAW-TTATGTDB-2024::dieu_7::khoan_1::diem_h::0053, LAW-DUONGBO-2024::dieu_61::khoan_3::0604, ND-168-2024::dieu_32::khoan_10::0615`

## gqv2_dev_gqv2_ret_law_ttatgtdb_priority_vehicles::enriched_text_lite::base

- Query: `Theo Luật Trật tự, an toàn giao thông đường bộ, xe ưu tiên gồm đầy đủ những loại nào?`
- Mode: `bm25`
- Failure types: `wrong_clause`
- Expected docs: `LAW-TTATGTDB-2024`
- Matched docs: `LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024`
- Matched chunks: `LAW-TTATGTDB-2024::dieu_27::khoan_2::diem_d::0022, LAW-TTATGTDB-2024::dieu_27::khoan_2::diem_dd::0023, LAW-TTATGTDB-2024::dieu_27::khoan_2::diem_c::0021, LAW-TTATGTDB-2024::dieu_27::khoan_2::diem_b::0020, LAW-TTATGTDB-2024::dieu_27::khoan_2::diem_a::0019, LAW-TTATGTDB-2024::dieu_22::khoan_1::0216, LAW-TTATGTDB-2024::dieu_23::khoan_2::diem_d::0224, LAW-TTATGTDB-2024::dieu_4::khoan_6::0032, LAW-TTATGTDB-2024::dieu_7::khoan_1::diem_h::0053, LAW-TTATGTDB-2024::dieu_7::khoan_1::diem_i::0054`

## gqv2_dev_gqv2_ret_law_ttatgtdb_priority_vehicles::enriched_text_lite::normalized

- Query: `Theo Luật Trật tự, an toàn giao thông đường bộ, xe ưu tiên gồm đầy đủ những loại nào?`
- Mode: `bm25`
- Failure types: `wrong_clause`
- Expected docs: `LAW-TTATGTDB-2024`
- Matched docs: `LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024`
- Matched chunks: `LAW-TTATGTDB-2024::dieu_27::khoan_2::diem_d::0022, LAW-TTATGTDB-2024::dieu_27::khoan_2::diem_dd::0023, LAW-TTATGTDB-2024::dieu_27::khoan_2::diem_b::0020, LAW-TTATGTDB-2024::dieu_27::khoan_2::diem_c::0021, LAW-TTATGTDB-2024::dieu_27::khoan_2::diem_a::0019, LAW-TTATGTDB-2024::dieu_7::khoan_1::diem_h::0053, LAW-TTATGTDB-2024::dieu_7::khoan_1::diem_i::0054, LAW-TTATGTDB-2024::dieu_22::khoan_1::0216, LAW-TTATGTDB-2024::dieu_23::khoan_2::diem_d::0224, LAW-TTATGTDB-2024::dieu_4::khoan_6::0032`

## gqv2_dev_gqv2_ret_law_ttatgtdb_priority_vehicles::enriched_text_lite::normalized_rerank

- Query: `Theo Luật Trật tự, an toàn giao thông đường bộ, xe ưu tiên gồm đầy đủ những loại nào?`
- Mode: `bm25`
- Failure types: `wrong_clause`
- Expected docs: `LAW-TTATGTDB-2024`
- Matched docs: `LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024`
- Matched chunks: `LAW-TTATGTDB-2024::dieu_27::khoan_2::diem_d::0022, LAW-TTATGTDB-2024::dieu_27::khoan_2::diem_dd::0023, LAW-TTATGTDB-2024::dieu_27::khoan_2::diem_b::0020, LAW-TTATGTDB-2024::dieu_27::khoan_2::diem_c::0021, LAW-TTATGTDB-2024::dieu_27::khoan_2::diem_a::0019, LAW-TTATGTDB-2024::dieu_7::khoan_1::diem_h::0053, LAW-TTATGTDB-2024::dieu_7::khoan_1::diem_i::0054, LAW-TTATGTDB-2024::dieu_22::khoan_1::0216, LAW-TTATGTDB-2024::dieu_23::khoan_2::diem_d::0224, LAW-TTATGTDB-2024::dieu_4::khoan_6::0032`

## gqv2_dev_gqv2_ret_law_ttatgtdb_priority_vehicles::enriched_text_full::base

- Query: `Theo Luật Trật tự, an toàn giao thông đường bộ, xe ưu tiên gồm đầy đủ những loại nào?`
- Mode: `bm25`
- Failure types: `wrong_clause`
- Expected docs: `LAW-TTATGTDB-2024`
- Matched docs: `LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024`
- Matched chunks: `LAW-TTATGTDB-2024::dieu_27::khoan_2::diem_d::0022, LAW-TTATGTDB-2024::dieu_27::khoan_2::diem_b::0020, LAW-TTATGTDB-2024::dieu_27::khoan_2::diem_dd::0023, LAW-TTATGTDB-2024::dieu_27::khoan_2::diem_c::0021, LAW-TTATGTDB-2024::dieu_27::khoan_2::diem_a::0019, LAW-TTATGTDB-2024::dieu_22::khoan_1::0216, LAW-TTATGTDB-2024::dieu_4::khoan_6::0032, LAW-TTATGTDB-2024::dieu_23::khoan_2::diem_d::0224, LAW-TTATGTDB-2024::dieu_7::khoan_1::diem_h::0053, LAW-TTATGTDB-2024::dieu_7::khoan_1::diem_i::0054`

## gqv2_dev_gqv2_ret_law_ttatgtdb_priority_vehicles::enriched_text_full::normalized

- Query: `Theo Luật Trật tự, an toàn giao thông đường bộ, xe ưu tiên gồm đầy đủ những loại nào?`
- Mode: `bm25`
- Failure types: `wrong_clause`
- Expected docs: `LAW-TTATGTDB-2024`
- Matched docs: `LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024`
- Matched chunks: `LAW-TTATGTDB-2024::dieu_27::khoan_2::diem_d::0022, LAW-TTATGTDB-2024::dieu_27::khoan_2::diem_b::0020, LAW-TTATGTDB-2024::dieu_27::khoan_2::diem_dd::0023, LAW-TTATGTDB-2024::dieu_27::khoan_2::diem_c::0021, LAW-TTATGTDB-2024::dieu_27::khoan_2::diem_a::0019, LAW-TTATGTDB-2024::dieu_22::khoan_1::0216, LAW-TTATGTDB-2024::dieu_23::khoan_2::diem_d::0224, LAW-TTATGTDB-2024::dieu_4::khoan_6::0032, LAW-TTATGTDB-2024::dieu_7::khoan_1::diem_h::0053, LAW-TTATGTDB-2024::dieu_7::khoan_1::diem_i::0054`

## gqv2_dev_gqv2_ret_law_ttatgtdb_priority_vehicles::enriched_text_full::normalized_rerank

- Query: `Theo Luật Trật tự, an toàn giao thông đường bộ, xe ưu tiên gồm đầy đủ những loại nào?`
- Mode: `bm25`
- Failure types: `wrong_clause`
- Expected docs: `LAW-TTATGTDB-2024`
- Matched docs: `LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024`
- Matched chunks: `LAW-TTATGTDB-2024::dieu_27::khoan_2::diem_d::0022, LAW-TTATGTDB-2024::dieu_27::khoan_2::diem_b::0020, LAW-TTATGTDB-2024::dieu_27::khoan_2::diem_dd::0023, LAW-TTATGTDB-2024::dieu_27::khoan_2::diem_c::0021, LAW-TTATGTDB-2024::dieu_27::khoan_2::diem_a::0019, LAW-TTATGTDB-2024::dieu_22::khoan_1::0216, LAW-TTATGTDB-2024::dieu_23::khoan_2::diem_d::0224, LAW-TTATGTDB-2024::dieu_4::khoan_6::0032, LAW-TTATGTDB-2024::dieu_7::khoan_1::diem_h::0053, LAW-TTATGTDB-2024::dieu_7::khoan_1::diem_i::0054`

## gqv2_dev_gqv2_ret_law_duongbo_road_components::text_only::base

- Query: `Theo Luật Đường bộ, đường bộ bao gồm những gì?`
- Mode: `bm25`
- Failure types: `wrong_doc`
- Expected docs: `LAW-DUONGBO-2024`
- Matched docs: `LAW-TTATGTDB-2024, ND-165-2024, LAW-TTATGTDB-2024, ND-165-2024, LAW-TTATGTDB-2024, LAW-DUONGBO-2024, LAW-DUONGBO-2024, ND-165-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024`
- Matched chunks: `LAW-TTATGTDB-2024::dieu_83::khoan_2::diem_d::0571, ND-165-2024::dieu_8::khoan_1::0047, LAW-TTATGTDB-2024::dieu_72::khoan_1::diem_dd::0487, ND-165-2024::dieu_20::khoan_1::diem_dd::0159, LAW-TTATGTDB-2024::dieu_65::khoan_4::diem_h::0435, LAW-DUONGBO-2024::dieu_35::khoan_2::diem_a::0372, LAW-DUONGBO-2024::dieu_36::khoan_2::diem_e::0394, ND-165-2024::dieu_59::khoan_1::diem_h::0569, LAW-TTATGTDB-2024::dieu_65::khoan_5::diem_a::0438, LAW-TTATGTDB-2024::dieu_7::khoan_1::diem_h::0053`

## gqv2_dev_gqv2_ret_law_duongbo_road_components::text_only::normalized

- Query: `Theo Luật Đường bộ, đường bộ bao gồm những gì?`
- Mode: `bm25`
- Failure types: `wrong_doc`
- Expected docs: `LAW-DUONGBO-2024`
- Matched docs: `LAW-TTATGTDB-2024, ND-165-2024, ND-165-2024, LAW-DUONGBO-2024, LAW-TTATGTDB-2024, LAW-DUONGBO-2024, ND-165-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024`
- Matched chunks: `LAW-TTATGTDB-2024::dieu_83::khoan_2::diem_d::0571, ND-165-2024::dieu_8::khoan_1::0047, ND-165-2024::dieu_20::khoan_1::diem_dd::0159, LAW-DUONGBO-2024::dieu_35::khoan_2::diem_a::0372, LAW-TTATGTDB-2024::dieu_72::khoan_1::diem_dd::0487, LAW-DUONGBO-2024::dieu_36::khoan_2::diem_e::0394, ND-165-2024::dieu_59::khoan_1::diem_h::0569, LAW-TTATGTDB-2024::dieu_65::khoan_5::diem_a::0438, LAW-TTATGTDB-2024::dieu_65::khoan_4::diem_h::0435, LAW-TTATGTDB-2024::dieu_83::khoan_2::diem_h::0575`

## gqv2_dev_gqv2_ret_law_duongbo_road_components::text_only::normalized_rerank

- Query: `Theo Luật Đường bộ, đường bộ bao gồm những gì?`
- Mode: `bm25`
- Failure types: `wrong_doc`
- Expected docs: `LAW-DUONGBO-2024`
- Matched docs: `LAW-TTATGTDB-2024, ND-165-2024, LAW-DUONGBO-2024, LAW-DUONGBO-2024, ND-165-2024, LAW-DUONGBO-2024, LAW-TTATGTDB-2024, LAW-DUONGBO-2024, LAW-DUONGBO-2024, LAW-DUONGBO-2024`
- Matched chunks: `LAW-TTATGTDB-2024::dieu_83::khoan_2::diem_d::0571, ND-165-2024::dieu_8::khoan_1::0047, LAW-DUONGBO-2024::dieu_35::khoan_2::diem_a::0372, LAW-DUONGBO-2024::dieu_36::khoan_2::diem_e::0394, ND-165-2024::dieu_20::khoan_1::diem_dd::0159, LAW-DUONGBO-2024::dieu_32::khoan_3::diem_h::0344, LAW-TTATGTDB-2024::dieu_72::khoan_1::diem_dd::0487, LAW-DUONGBO-2024::dieu_16::khoan_6::diem_b::0141, LAW-DUONGBO-2024::dieu_36::khoan_2::diem_b::0390, LAW-DUONGBO-2024::dieu_16::khoan_6::diem_c::0142`

## gqv2_dev_gqv2_ret_law_duongbo_road_components::enriched_text_lite::base

- Query: `Theo Luật Đường bộ, đường bộ bao gồm những gì?`
- Mode: `bm25`
- Failure types: `wrong_doc`
- Expected docs: `LAW-DUONGBO-2024`
- Matched docs: `LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-DUONGBO-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-DUONGBO-2024, LAW-DUONGBO-2024, LAW-DUONGBO-2024, LAW-DUONGBO-2024`
- Matched chunks: `LAW-TTATGTDB-2024::dieu_7::khoan_1::diem_h::0053, LAW-TTATGTDB-2024::dieu_7::khoan_1::diem_i::0054, LAW-DUONGBO-2024::dieu_6::khoan_1::diem_dd::0039, LAW-TTATGTDB-2024::dieu_8::khoan_2::diem_e::0065, LAW-TTATGTDB-2024::dieu_7::khoan_1::diem_c::0048, LAW-TTATGTDB-2024::dieu_83::khoan_2::diem_d::0571, LAW-DUONGBO-2024::dieu_6::khoan_1::diem_d::0038, LAW-DUONGBO-2024::dieu_6::khoan_1::diem_a::0035, LAW-DUONGBO-2024::dieu_6::khoan_1::diem_c::0037, LAW-DUONGBO-2024::dieu_6::khoan_1::diem_b::0036`

## gqv2_dev_gqv2_ret_law_duongbo_road_components::enriched_text_lite::normalized

- Query: `Theo Luật Đường bộ, đường bộ bao gồm những gì?`
- Mode: `bm25`
- Failure types: `wrong_article`
- Expected docs: `LAW-DUONGBO-2024`
- Matched docs: `LAW-DUONGBO-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-DUONGBO-2024, LAW-TTATGTDB-2024, LAW-DUONGBO-2024, LAW-DUONGBO-2024, LAW-DUONGBO-2024, LAW-DUONGBO-2024, LAW-TTATGTDB-2024`
- Matched chunks: `LAW-DUONGBO-2024::dieu_6::khoan_1::diem_dd::0039, LAW-TTATGTDB-2024::dieu_7::khoan_1::diem_h::0053, LAW-TTATGTDB-2024::dieu_7::khoan_1::diem_i::0054, LAW-DUONGBO-2024::dieu_6::khoan_1::diem_d::0038, LAW-TTATGTDB-2024::dieu_8::khoan_2::diem_e::0065, LAW-DUONGBO-2024::dieu_6::khoan_1::diem_a::0035, LAW-DUONGBO-2024::dieu_6::khoan_1::diem_c::0037, LAW-DUONGBO-2024::dieu_6::khoan_1::diem_b::0036, LAW-DUONGBO-2024::dieu_5::khoan_4::0030, LAW-TTATGTDB-2024::dieu_7::khoan_1::diem_c::0048`

## gqv2_dev_gqv2_val_tt65_effective_from_2025::enriched_text_full::base

- Query: `Thông tư 65/2024/TT-BCA bắt đầu có hiệu lực từ ngày nào?`
- Mode: `bm25`
- Failure types: `missing`
- Expected docs: `TT-65-2024-BCA`
- Matched docs: `TT-13-2025-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-13-2025-BCA, TT-47-2024-BGTVT, TT-13-2025-BCA, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024`
- Matched chunks: `TT-13-2025-BCA::dieu_14::khoan_2::0214, TT-79-2024-BCA::dieu_37::khoan_5::diem_e::0311, TT-79-2024-BCA::dieu_3::khoan_2::0010, TT-13-2025-BCA::dieu_14::khoan_2::0186, TT-47-2024-BGTVT::dieu_4::khoan_1::0024, TT-13-2025-BCA::dieu_14::khoan_3::0235, LAW-TTATGTDB-2024::dieu_27::khoan_2::diem_dd::0023, LAW-TTATGTDB-2024::dieu_27::khoan_2::diem_c::0021, LAW-TTATGTDB-2024::dieu_27::khoan_2::diem_b::0020, LAW-TTATGTDB-2024::dieu_22::khoan_1::0216`

## gqv2_dev_gqv2_val_tt79_effective_from_2025::text_only::base

- Query: `Thông tư 79/2024/TT-BCA về đăng ký xe có hiệu lực từ ngày nào?`
- Mode: `bm25`
- Failure types: `missing`
- Expected docs: `TT-79-2024-BCA`
- Matched docs: `TT-105-2026-BCA, TT-51-2025-BCA, TT-51-2025-BCA, TT-13-2025-BCA, TT-51-2025-BCA, TT-79-2024-BCA, TT-51-2025-BCA, TT-79-2024-BCA, TT-105-2026-BCA, TT-51-2025-BCA`
- Matched chunks: `TT-105-2026-BCA::dieu_6::khoan_4::0028, TT-51-2025-BCA::dieu_37::khoan_6::0010, TT-51-2025-BCA::dieu_37::khoan_4::0008, TT-13-2025-BCA::dieu_12::0159, TT-51-2025-BCA::dieu_37::0007, TT-79-2024-BCA::dieu_39::khoan_8::0330, TT-51-2025-BCA::dieu_37::khoan_5::0009, TT-79-2024-BCA::dieu_3::khoan_7::0389, TT-105-2026-BCA::dieu_6::khoan_2::0025, TT-51-2025-BCA::section_or_paragraph::0001`

## gqv2_dev_gqv2_val_tt79_effective_from_2025::text_only::normalized

- Query: `Thông tư 79/2024/TT-BCA về đăng ký xe có hiệu lực từ ngày nào?`
- Mode: `bm25`
- Failure types: `missing`
- Expected docs: `TT-79-2024-BCA`
- Matched docs: `TT-51-2025-BCA, TT-51-2025-BCA, TT-51-2025-BCA, TT-79-2024-BCA, TT-13-2025-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-105-2026-BCA, TT-51-2025-BCA, TT-79-2024-BCA`
- Matched chunks: `TT-51-2025-BCA::dieu_37::khoan_6::0010, TT-51-2025-BCA::dieu_37::khoan_4::0008, TT-51-2025-BCA::dieu_37::0007, TT-79-2024-BCA::dieu_3::khoan_7::0389, TT-13-2025-BCA::dieu_12::0159, TT-79-2024-BCA::dieu_39::khoan_3::0325, TT-79-2024-BCA::dieu_3::khoan_8::0390, TT-105-2026-BCA::dieu_6::khoan_4::0028, TT-51-2025-BCA::dieu_37::khoan_5::0009, TT-79-2024-BCA::dieu_39::khoan_8::0330`

## gqv2_dev_gqv2_val_tt79_effective_from_2025::text_only::normalized_rerank

- Query: `Thông tư 79/2024/TT-BCA về đăng ký xe có hiệu lực từ ngày nào?`
- Mode: `bm25`
- Failure types: `missing`
- Expected docs: `TT-79-2024-BCA`
- Matched docs: `TT-51-2025-BCA, TT-79-2024-BCA, TT-51-2025-BCA, TT-51-2025-BCA, TT-13-2025-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-105-2026-BCA`
- Matched chunks: `TT-51-2025-BCA::dieu_37::khoan_6::0010, TT-79-2024-BCA::dieu_3::khoan_7::0389, TT-51-2025-BCA::dieu_37::khoan_4::0008, TT-51-2025-BCA::dieu_37::0007, TT-13-2025-BCA::dieu_12::0159, TT-79-2024-BCA::dieu_39::khoan_3::0325, TT-79-2024-BCA::dieu_3::khoan_8::0390, TT-79-2024-BCA::dieu_39::khoan_8::0330, TT-79-2024-BCA::dieu_40::khoan_2::0340, TT-105-2026-BCA::dieu_6::khoan_4::0028`

## gqv2_dev_gqv2_val_tt79_effective_from_2025::enriched_text_lite::base

- Query: `Thông tư 79/2024/TT-BCA về đăng ký xe có hiệu lực từ ngày nào?`
- Mode: `bm25`
- Failure types: `missing`
- Expected docs: `TT-79-2024-BCA`
- Matched docs: `TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-105-2026-BCA, TT-79-2024-BCA, TT-79-2024-BCA`
- Matched chunks: `TT-79-2024-BCA::dieu_2::0346, TT-79-2024-BCA::dieu_2::0349, TT-79-2024-BCA::dieu_38::khoan_2::diem_a::0320, TT-79-2024-BCA::dieu_38::khoan_2::diem_b::0321, TT-79-2024-BCA::dieu_39::khoan_3::0325, TT-79-2024-BCA::dieu_37::khoan_5::diem_e::0311, TT-79-2024-BCA::dieu_39::khoan_4::0326, TT-105-2026-BCA::dieu_6::khoan_4::0028, TT-79-2024-BCA::dieu_39::khoan_8::0330, TT-79-2024-BCA::dieu_39::khoan_6::0328`

## gqv2_dev_gqv2_val_tt79_effective_from_2025::enriched_text_lite::normalized

- Query: `Thông tư 79/2024/TT-BCA về đăng ký xe có hiệu lực từ ngày nào?`
- Mode: `bm25`
- Failure types: `missing`
- Expected docs: `TT-79-2024-BCA`
- Matched docs: `TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA`
- Matched chunks: `TT-79-2024-BCA::dieu_39::khoan_3::0325, TT-79-2024-BCA::dieu_37::khoan_5::diem_e::0311, TT-79-2024-BCA::dieu_38::khoan_2::diem_a::0320, TT-79-2024-BCA::dieu_39::khoan_1::0323, TT-79-2024-BCA::dieu_37::khoan_8::diem_b::0302, TT-79-2024-BCA::dieu_37::khoan_4::diem_b::0305, TT-79-2024-BCA::dieu_38::khoan_2::diem_b::0321, TT-79-2024-BCA::dieu_39::khoan_6::0328, TT-79-2024-BCA::dieu_37::khoan_6::diem_a::0312, TT-79-2024-BCA::dieu_37::khoan_2::0300`

## gqv2_dev_gqv2_val_tt79_effective_from_2025::enriched_text_lite::normalized_rerank

- Query: `Thông tư 79/2024/TT-BCA về đăng ký xe có hiệu lực từ ngày nào?`
- Mode: `bm25`
- Failure types: `missing`
- Expected docs: `TT-79-2024-BCA`
- Matched docs: `TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA`
- Matched chunks: `TT-79-2024-BCA::dieu_39::khoan_3::0325, TT-79-2024-BCA::dieu_37::khoan_5::diem_e::0311, TT-79-2024-BCA::dieu_38::khoan_2::diem_a::0320, TT-79-2024-BCA::dieu_39::khoan_1::0323, TT-79-2024-BCA::dieu_37::khoan_8::diem_b::0302, TT-79-2024-BCA::dieu_37::khoan_4::diem_b::0305, TT-79-2024-BCA::dieu_38::khoan_2::diem_b::0321, TT-79-2024-BCA::dieu_39::khoan_6::0328, TT-79-2024-BCA::dieu_37::khoan_6::diem_a::0312, TT-79-2024-BCA::dieu_37::khoan_2::0300`

## gqv2_dev_gqv2_val_tt79_effective_from_2025::enriched_text_full::base

- Query: `Thông tư 79/2024/TT-BCA về đăng ký xe có hiệu lực từ ngày nào?`
- Mode: `bm25`
- Failure types: `missing`
- Expected docs: `TT-79-2024-BCA`
- Matched docs: `TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA`
- Matched chunks: `TT-79-2024-BCA::dieu_37::khoan_5::diem_e::0311, TT-79-2024-BCA::dieu_3::khoan_2::0010, TT-79-2024-BCA::dieu_37::0298, TT-79-2024-BCA::dieu_37::khoan_2::0300, TT-79-2024-BCA::dieu_1::0002, TT-79-2024-BCA::dieu_37::khoan_1::0299, TT-79-2024-BCA::dieu_4::khoan_6::0034, TT-79-2024-BCA::dieu_33::khoan_15::diem_a::0261, TT-79-2024-BCA::dieu_37::khoan_4::diem_a::0304, TT-79-2024-BCA::dieu_37::khoan_4::diem_b::0305`

## gqv2_dev_gqv2_val_tt79_effective_from_2025::enriched_text_full::normalized

- Query: `Thông tư 79/2024/TT-BCA về đăng ký xe có hiệu lực từ ngày nào?`
- Mode: `bm25`
- Failure types: `missing`
- Expected docs: `TT-79-2024-BCA`
- Matched docs: `TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA`
- Matched chunks: `TT-79-2024-BCA::dieu_37::khoan_5::diem_e::0311, TT-79-2024-BCA::dieu_3::khoan_2::0010, TT-79-2024-BCA::dieu_1::0002, TT-79-2024-BCA::dieu_16::khoan_1::diem_dd::0111, TT-79-2024-BCA::dieu_33::khoan_15::diem_a::0261, TT-79-2024-BCA::dieu_15::0103, TT-79-2024-BCA::dieu_14::khoan_1::diem_d::0097, TT-79-2024-BCA::dieu_33::khoan_15::diem_c::0263, TT-79-2024-BCA::dieu_9::khoan_1::0066, TT-79-2024-BCA::dieu_15::khoan_1::0104`

## gqv2_dev_gqv2_val_tt79_effective_from_2025::enriched_text_full::normalized_rerank

- Query: `Thông tư 79/2024/TT-BCA về đăng ký xe có hiệu lực từ ngày nào?`
- Mode: `bm25`
- Failure types: `missing`
- Expected docs: `TT-79-2024-BCA`
- Matched docs: `TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA`
- Matched chunks: `TT-79-2024-BCA::dieu_37::khoan_5::diem_e::0311, TT-79-2024-BCA::dieu_3::khoan_2::0010, TT-79-2024-BCA::dieu_1::0002, TT-79-2024-BCA::dieu_16::khoan_1::diem_dd::0111, TT-79-2024-BCA::dieu_33::khoan_15::diem_a::0261, TT-79-2024-BCA::dieu_15::0103, TT-79-2024-BCA::dieu_14::khoan_1::diem_d::0097, TT-79-2024-BCA::dieu_33::khoan_15::diem_c::0263, TT-79-2024-BCA::dieu_9::khoan_1::0066, TT-79-2024-BCA::dieu_15::khoan_1::0104`

## gqv2_dev_gqv2_val_tt79_repeals_tt24_with_exception::text_only::base

- Query: `Thông tư 79/2024/TT-BCA bãi bỏ Thông tư 24/2023/TT-BCA với ngoại lệ chuyển tiếp nào cho xe máy chuyên dùng?`
- Mode: `bm25`
- Failure types: `missing`
- Expected docs: `TT-79-2024-BCA`
- Matched docs: `TT-51-2025-BCA, TT-13-2025-BCA, TT-79-2024-BCA, TT-51-2025-BCA, TT-51-2025-BCA, TT-105-2026-BCA, TT-79-2024-BCA, TT-51-2025-BCA, TT-51-2025-BCA, TT-79-2024-BCA`
- Matched chunks: `TT-51-2025-BCA::dieu_37::khoan_6::0010, TT-13-2025-BCA::dieu_12::0159, TT-79-2024-BCA::dieu_39::khoan_8::0330, TT-51-2025-BCA::dieu_37::0007, TT-51-2025-BCA::dieu_37::khoan_4::0008, TT-105-2026-BCA::dieu_4::0019, TT-79-2024-BCA::dieu_3::khoan_175::0382, TT-51-2025-BCA::dieu_37::khoan_5::0009, TT-51-2025-BCA::section_or_paragraph::0001, TT-79-2024-BCA::dieu_38::khoan_2::diem_b::0321`

## gqv2_dev_gqv2_val_tt79_repeals_tt24_with_exception::text_only::normalized

- Query: `Thông tư 79/2024/TT-BCA bãi bỏ Thông tư 24/2023/TT-BCA với ngoại lệ chuyển tiếp nào cho xe máy chuyên dùng?`
- Mode: `bm25`
- Failure types: `missing`
- Expected docs: `TT-79-2024-BCA`
- Matched docs: `TT-51-2025-BCA, TT-79-2024-BCA, TT-105-2026-BCA, TT-51-2025-BCA, TT-13-2025-BCA, TT-79-2024-BCA, TT-51-2025-BCA, TT-105-2026-BCA, TT-105-2026-BCA, TT-79-2024-BCA`
- Matched chunks: `TT-51-2025-BCA::dieu_37::khoan_6::0010, TT-79-2024-BCA::dieu_39::khoan_8::0330, TT-105-2026-BCA::dieu_4::0019, TT-51-2025-BCA::dieu_37::khoan_4::0008, TT-13-2025-BCA::dieu_12::0159, TT-79-2024-BCA::dieu_3::khoan_175::0382, TT-51-2025-BCA::dieu_37::0007, TT-105-2026-BCA::dieu_6::khoan_3::diem_b::0027, TT-105-2026-BCA::dieu_6::khoan_3::diem_a::0026, TT-79-2024-BCA::dieu_38::khoan_2::diem_b::0321`

## gqv2_dev_gqv2_val_tt79_repeals_tt24_with_exception::text_only::normalized_rerank

- Query: `Thông tư 79/2024/TT-BCA bãi bỏ Thông tư 24/2023/TT-BCA với ngoại lệ chuyển tiếp nào cho xe máy chuyên dùng?`
- Mode: `bm25`
- Failure types: `missing`
- Expected docs: `TT-79-2024-BCA`
- Matched docs: `TT-51-2025-BCA, TT-79-2024-BCA, TT-105-2026-BCA, TT-51-2025-BCA, TT-13-2025-BCA, TT-79-2024-BCA, TT-51-2025-BCA, TT-105-2026-BCA, TT-105-2026-BCA, TT-79-2024-BCA`
- Matched chunks: `TT-51-2025-BCA::dieu_37::khoan_6::0010, TT-79-2024-BCA::dieu_39::khoan_8::0330, TT-105-2026-BCA::dieu_4::0019, TT-51-2025-BCA::dieu_37::khoan_4::0008, TT-13-2025-BCA::dieu_12::0159, TT-79-2024-BCA::dieu_3::khoan_175::0382, TT-51-2025-BCA::dieu_37::0007, TT-105-2026-BCA::dieu_6::khoan_3::diem_b::0027, TT-105-2026-BCA::dieu_6::khoan_3::diem_a::0026, TT-79-2024-BCA::dieu_38::khoan_2::diem_b::0321`

## gqv2_dev_gqv2_mh_online_new_vehicle_registration_conditions::text_only::base

- Query: `Để đăng ký xe, pháp luật yêu cầu đồng thời những căn cứ nào về nguồn gốc xe, quyền sở hữu và nghĩa vụ tài chính?`
- Mode: `bm25`
- Failure types: `wrong_doc`
- Expected docs: `LAW-TTATGTDB-2024`
- Matched docs: `TT-79-2024-BCA, ND-165-2024, TT-79-2024-BCA, TT-79-2024-BCA, ND-165-2024, ND-165-2024, TT-13-2025-BCA, TT-13-2025-BCA, TT-79-2024-BCA, TT-79-2024-BCA`
- Matched chunks: `TT-79-2024-BCA::dieu_33::khoan_7::diem_a::0243, ND-165-2024::dieu_48::khoan_5::diem_c::0502, TT-79-2024-BCA::section_or_paragraph::0001, TT-79-2024-BCA::dieu_33::khoan_14::diem_a::0258, ND-165-2024::dieu_46::khoan_5::diem_a::0489, ND-165-2024::dieu_46::khoan_5::diem_b::0490, TT-13-2025-BCA::dieu_2::khoan_10::0081, TT-13-2025-BCA::dieu_1::khoan_7::diem_a::0030, TT-79-2024-BCA::dieu_6::khoan_5::diem_b::0046, TT-79-2024-BCA::dieu_22::khoan_4::0157`

## gqv2_dev_gqv2_mh_online_new_vehicle_registration_conditions::text_only::normalized

- Query: `Để đăng ký xe, pháp luật yêu cầu đồng thời những căn cứ nào về nguồn gốc xe, quyền sở hữu và nghĩa vụ tài chính?`
- Mode: `bm25`
- Failure types: `wrong_doc`
- Expected docs: `LAW-TTATGTDB-2024`
- Matched docs: `TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, ND-168-2024, TT-79-2024-BCA, ND-168-2024, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA`
- Matched chunks: `TT-79-2024-BCA::dieu_33::khoan_7::diem_a::0243, TT-79-2024-BCA::section_or_paragraph::0001, TT-79-2024-BCA::dieu_6::khoan_5::diem_b::0046, TT-79-2024-BCA::dieu_33::khoan_14::diem_a::0258, ND-168-2024::dieu_13::khoan_10::diem_b::0329, TT-79-2024-BCA::dieu_32::khoan_3::diem_a::0224, ND-168-2024::dieu_32::khoan_18::diem_b::0645, TT-79-2024-BCA::dieu_32::khoan_3::diem_b::0225, TT-79-2024-BCA::dieu_22::khoan_4::0157, TT-79-2024-BCA::dieu_3::0353`

## gqv2_dev_gqv2_mh_online_new_vehicle_registration_conditions::text_only::normalized_rerank

- Query: `Để đăng ký xe, pháp luật yêu cầu đồng thời những căn cứ nào về nguồn gốc xe, quyền sở hữu và nghĩa vụ tài chính?`
- Mode: `bm25`
- Failure types: `wrong_doc`
- Expected docs: `LAW-TTATGTDB-2024`
- Matched docs: `TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, ND-168-2024, TT-79-2024-BCA, ND-168-2024, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA`
- Matched chunks: `TT-79-2024-BCA::dieu_33::khoan_7::diem_a::0243, TT-79-2024-BCA::section_or_paragraph::0001, TT-79-2024-BCA::dieu_6::khoan_5::diem_b::0046, TT-79-2024-BCA::dieu_33::khoan_14::diem_a::0258, ND-168-2024::dieu_13::khoan_10::diem_b::0329, TT-79-2024-BCA::dieu_32::khoan_3::diem_a::0224, ND-168-2024::dieu_32::khoan_18::diem_b::0645, TT-79-2024-BCA::dieu_32::khoan_3::diem_b::0225, TT-79-2024-BCA::dieu_22::khoan_4::0157, TT-79-2024-BCA::dieu_3::0353`

## gqv2_dev_gqv2_mh_online_new_vehicle_registration_conditions::enriched_text_lite::base

- Query: `Để đăng ký xe, pháp luật yêu cầu đồng thời những căn cứ nào về nguồn gốc xe, quyền sở hữu và nghĩa vụ tài chính?`
- Mode: `bm25`
- Failure types: `wrong_doc`
- Expected docs: `LAW-TTATGTDB-2024`
- Matched docs: `TT-79-2024-BCA, TT-13-2025-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-13-2025-BCA, TT-13-2025-BCA, TT-13-2025-BCA, TT-13-2025-BCA, TT-65-2024-BCA`
- Matched chunks: `TT-79-2024-BCA::dieu_33::khoan_7::diem_a::0243, TT-13-2025-BCA::dieu_14::khoan_3::0194, TT-79-2024-BCA::section_or_paragraph::0001, TT-79-2024-BCA::dieu_3::0353, TT-79-2024-BCA::dieu_11::khoan_3::diem_a::0083, TT-13-2025-BCA::dieu_3::0007, TT-13-2025-BCA::dieu_14::khoan_2::0186, TT-13-2025-BCA::dieu_1::khoan_7::diem_a::0030, TT-13-2025-BCA::dieu_2::khoan_10::0081, TT-65-2024-BCA::dieu_7::khoan_3::diem_b::0037`

## gqv2_dev_gqv2_mh_online_new_vehicle_registration_conditions::enriched_text_lite::normalized

- Query: `Để đăng ký xe, pháp luật yêu cầu đồng thời những căn cứ nào về nguồn gốc xe, quyền sở hữu và nghĩa vụ tài chính?`
- Mode: `bm25`
- Failure types: `wrong_doc`
- Expected docs: `LAW-TTATGTDB-2024`
- Matched docs: `TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-13-2025-BCA, TT-13-2025-BCA, TT-79-2024-BCA, TT-13-2025-BCA, TT-79-2024-BCA, TT-79-2024-BCA`
- Matched chunks: `TT-79-2024-BCA::dieu_33::khoan_7::diem_a::0243, TT-79-2024-BCA::section_or_paragraph::0001, TT-79-2024-BCA::dieu_3::0353, TT-79-2024-BCA::dieu_11::khoan_3::diem_a::0083, TT-13-2025-BCA::dieu_3::0007, TT-13-2025-BCA::dieu_14::khoan_3::0194, TT-79-2024-BCA::dieu_3::0356, TT-13-2025-BCA::dieu_14::khoan_4::0242, TT-79-2024-BCA::dieu_11::khoan_3::diem_b::0084, TT-79-2024-BCA::dieu_40::khoan_2::0344`

## gqv2_dev_gqv2_mh_online_new_vehicle_registration_conditions::enriched_text_lite::normalized_rerank

- Query: `Để đăng ký xe, pháp luật yêu cầu đồng thời những căn cứ nào về nguồn gốc xe, quyền sở hữu và nghĩa vụ tài chính?`
- Mode: `bm25`
- Failure types: `wrong_doc`
- Expected docs: `LAW-TTATGTDB-2024`
- Matched docs: `TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-13-2025-BCA, TT-13-2025-BCA, TT-79-2024-BCA, TT-13-2025-BCA, TT-79-2024-BCA, TT-79-2024-BCA`
- Matched chunks: `TT-79-2024-BCA::dieu_33::khoan_7::diem_a::0243, TT-79-2024-BCA::section_or_paragraph::0001, TT-79-2024-BCA::dieu_3::0353, TT-79-2024-BCA::dieu_11::khoan_3::diem_a::0083, TT-13-2025-BCA::dieu_3::0007, TT-13-2025-BCA::dieu_14::khoan_3::0194, TT-79-2024-BCA::dieu_3::0356, TT-13-2025-BCA::dieu_14::khoan_4::0242, TT-79-2024-BCA::dieu_11::khoan_3::diem_b::0084, TT-79-2024-BCA::dieu_40::khoan_2::0344`

## gqv2_dev_gqv2_mh_online_new_vehicle_registration_conditions::enriched_text_full::base

- Query: `Để đăng ký xe, pháp luật yêu cầu đồng thời những căn cứ nào về nguồn gốc xe, quyền sở hữu và nghĩa vụ tài chính?`
- Mode: `bm25`
- Failure types: `wrong_doc`
- Expected docs: `LAW-TTATGTDB-2024`
- Matched docs: `TT-13-2025-BCA, TT-13-2025-BCA, TT-13-2025-BCA, TT-13-2025-BCA, TT-79-2024-BCA, TT-13-2025-BCA, ND-241-2026, ND-241-2026, TT-65-2024-BCA, TT-13-2025-BCA`
- Matched chunks: `TT-13-2025-BCA::dieu_14::khoan_3::0194, TT-13-2025-BCA::dieu_3::0007, TT-13-2025-BCA::dieu_14::khoan_4::0242, TT-13-2025-BCA::dieu_14::khoan_4::0236, TT-79-2024-BCA::dieu_3::0353, TT-13-2025-BCA::dieu_14::khoan_2::0186, ND-241-2026::dieu_3::khoan_2::diem_d::0255, ND-241-2026::dieu_2::khoan_4::0227, TT-65-2024-BCA::dieu_7::khoan_3::diem_b::0037, TT-13-2025-BCA::section_or_paragraph::0001::source_phan2`

## gqv2_dev_gqv2_mh_online_new_vehicle_registration_conditions::enriched_text_full::normalized

- Query: `Để đăng ký xe, pháp luật yêu cầu đồng thời những căn cứ nào về nguồn gốc xe, quyền sở hữu và nghĩa vụ tài chính?`
- Mode: `bm25`
- Failure types: `wrong_doc`
- Expected docs: `LAW-TTATGTDB-2024`
- Matched docs: `TT-13-2025-BCA, TT-13-2025-BCA, TT-13-2025-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-13-2025-BCA, TT-79-2024-BCA, TT-13-2025-BCA, ND-241-2026, ND-241-2026`
- Matched chunks: `TT-13-2025-BCA::dieu_3::0007, TT-13-2025-BCA::dieu_14::khoan_4::0242, TT-13-2025-BCA::dieu_14::khoan_3::0194, TT-79-2024-BCA::dieu_3::0353, TT-79-2024-BCA::dieu_40::khoan_2::0344, TT-13-2025-BCA::dieu_14::khoan_4::0236, TT-79-2024-BCA::dieu_3::0356, TT-13-2025-BCA::section_or_paragraph::0001::source_phan2, ND-241-2026::dieu_3::khoan_2::diem_d::0255, ND-241-2026::dieu_2::khoan_4::0227`

## gqv2_dev_gqv2_mh_online_new_vehicle_registration_conditions::enriched_text_full::normalized_rerank

- Query: `Để đăng ký xe, pháp luật yêu cầu đồng thời những căn cứ nào về nguồn gốc xe, quyền sở hữu và nghĩa vụ tài chính?`
- Mode: `bm25`
- Failure types: `wrong_doc`
- Expected docs: `LAW-TTATGTDB-2024`
- Matched docs: `TT-13-2025-BCA, TT-13-2025-BCA, TT-13-2025-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-13-2025-BCA, TT-79-2024-BCA, TT-13-2025-BCA, ND-241-2026, ND-241-2026`
- Matched chunks: `TT-13-2025-BCA::dieu_3::0007, TT-13-2025-BCA::dieu_14::khoan_4::0242, TT-13-2025-BCA::dieu_14::khoan_3::0194, TT-79-2024-BCA::dieu_3::0353, TT-79-2024-BCA::dieu_40::khoan_2::0344, TT-13-2025-BCA::dieu_14::khoan_4::0236, TT-79-2024-BCA::dieu_3::0356, TT-13-2025-BCA::section_or_paragraph::0001::source_phan2, ND-241-2026::dieu_3::khoan_2::diem_d::0255, ND-241-2026::dieu_2::khoan_4::0227`

## gqv2_dev_gqv2_new_dev_003_old_license_continues::text_only::base

- Query: `Giấy phép lái xe được cấp trước khi Luật Trật tự, an toàn giao thông đường bộ 2024 có hiệu lực có phải đổi ngay không?`
- Mode: `bm25`
- Failure types: `missing`
- Expected docs: `LAW-TTATGTDB-2024`
- Matched docs: `LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024`
- Matched chunks: `LAW-TTATGTDB-2024::dieu_89::khoan_3::diem_b::0636, LAW-TTATGTDB-2024::dieu_89::khoan_3::diem_c::0637, LAW-TTATGTDB-2024::dieu_89::khoan_4::0648, LAW-TTATGTDB-2024::dieu_89::khoan_3::diem_dd::0639, LAW-TTATGTDB-2024::dieu_89::khoan_2::diem_d::0627, LAW-TTATGTDB-2024::dieu_89::khoan_2::diem_c::0626, LAW-TTATGTDB-2024::dieu_89::khoan_2::diem_dd::0628, LAW-TTATGTDB-2024::dieu_89::khoan_2::diem_e::0629, LAW-TTATGTDB-2024::dieu_58::khoan_1::0359, LAW-TTATGTDB-2024::dieu_89::khoan_2::diem_g::0630`

## gqv2_dev_gqv2_new_dev_003_old_license_continues::text_only::normalized

- Query: `Giấy phép lái xe được cấp trước khi Luật Trật tự, an toàn giao thông đường bộ 2024 có hiệu lực có phải đổi ngay không?`
- Mode: `bm25`
- Failure types: `missing`
- Expected docs: `LAW-TTATGTDB-2024`
- Matched docs: `LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024`
- Matched chunks: `LAW-TTATGTDB-2024::dieu_89::khoan_4::0648, LAW-TTATGTDB-2024::dieu_89::khoan_3::diem_b::0636, LAW-TTATGTDB-2024::dieu_89::khoan_3::diem_c::0637, LAW-TTATGTDB-2024::dieu_89::khoan_2::diem_d::0627, LAW-TTATGTDB-2024::dieu_89::khoan_2::diem_c::0626, LAW-TTATGTDB-2024::dieu_89::khoan_3::diem_dd::0639, LAW-TTATGTDB-2024::dieu_89::khoan_2::diem_e::0629, LAW-TTATGTDB-2024::dieu_58::khoan_1::0359, LAW-TTATGTDB-2024::dieu_89::khoan_2::diem_dd::0628, LAW-TTATGTDB-2024::dieu_89::khoan_2::diem_g::0630`

## gqv2_dev_gqv2_new_dev_003_old_license_continues::text_only::normalized_rerank

- Query: `Giấy phép lái xe được cấp trước khi Luật Trật tự, an toàn giao thông đường bộ 2024 có hiệu lực có phải đổi ngay không?`
- Mode: `bm25`
- Failure types: `missing`
- Expected docs: `LAW-TTATGTDB-2024`
- Matched docs: `LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024`
- Matched chunks: `LAW-TTATGTDB-2024::dieu_89::khoan_4::0648, LAW-TTATGTDB-2024::dieu_89::khoan_3::diem_b::0636, LAW-TTATGTDB-2024::dieu_89::khoan_3::diem_c::0637, LAW-TTATGTDB-2024::dieu_89::khoan_2::diem_d::0627, LAW-TTATGTDB-2024::dieu_89::khoan_2::diem_c::0626, LAW-TTATGTDB-2024::dieu_89::khoan_3::diem_dd::0639, LAW-TTATGTDB-2024::dieu_89::khoan_2::diem_e::0629, LAW-TTATGTDB-2024::dieu_58::khoan_1::0359, LAW-TTATGTDB-2024::dieu_89::khoan_2::diem_dd::0628, LAW-TTATGTDB-2024::dieu_89::khoan_2::diem_g::0630`

## gqv2_dev_gqv2_new_dev_003_old_license_continues::enriched_text_lite::base

- Query: `Giấy phép lái xe được cấp trước khi Luật Trật tự, an toàn giao thông đường bộ 2024 có hiệu lực có phải đổi ngay không?`
- Mode: `bm25`
- Failure types: `missing`
- Expected docs: `LAW-TTATGTDB-2024`
- Matched docs: `LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024`
- Matched chunks: `LAW-TTATGTDB-2024::dieu_89::khoan_2::diem_dd::0628, LAW-TTATGTDB-2024::dieu_89::khoan_2::diem_e::0629, LAW-TTATGTDB-2024::dieu_89::khoan_4::0648, LAW-TTATGTDB-2024::dieu_89::khoan_2::diem_i::0632, LAW-TTATGTDB-2024::dieu_89::khoan_2::diem_g::0630, LAW-TTATGTDB-2024::dieu_89::khoan_2::diem_k::0633, LAW-TTATGTDB-2024::dieu_89::khoan_2::diem_c::0626, LAW-TTATGTDB-2024::dieu_89::khoan_3::diem_dd::0639, LAW-TTATGTDB-2024::dieu_89::khoan_3::diem_d::0638, LAW-TTATGTDB-2024::dieu_89::khoan_3::diem_b::0636`

## gqv2_dev_gqv2_new_dev_003_old_license_continues::enriched_text_lite::normalized

- Query: `Giấy phép lái xe được cấp trước khi Luật Trật tự, an toàn giao thông đường bộ 2024 có hiệu lực có phải đổi ngay không?`
- Mode: `bm25`
- Failure types: `missing`
- Expected docs: `LAW-TTATGTDB-2024`
- Matched docs: `LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024`
- Matched chunks: `LAW-TTATGTDB-2024::dieu_89::khoan_4::0648, LAW-TTATGTDB-2024::dieu_89::khoan_2::diem_dd::0628, LAW-TTATGTDB-2024::dieu_89::khoan_2::diem_e::0629, LAW-TTATGTDB-2024::dieu_89::khoan_2::diem_i::0632, LAW-TTATGTDB-2024::dieu_89::khoan_2::diem_g::0630, LAW-TTATGTDB-2024::dieu_89::khoan_2::diem_k::0633, LAW-TTATGTDB-2024::dieu_89::khoan_2::diem_c::0626, LAW-TTATGTDB-2024::dieu_89::khoan_2::diem_d::0627, LAW-TTATGTDB-2024::dieu_89::khoan_3::diem_d::0638, LAW-TTATGTDB-2024::dieu_89::khoan_2::diem_b::0625`

## gqv2_dev_gqv2_new_dev_003_old_license_continues::enriched_text_lite::normalized_rerank

- Query: `Giấy phép lái xe được cấp trước khi Luật Trật tự, an toàn giao thông đường bộ 2024 có hiệu lực có phải đổi ngay không?`
- Mode: `bm25`
- Failure types: `missing`
- Expected docs: `LAW-TTATGTDB-2024`
- Matched docs: `LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024`
- Matched chunks: `LAW-TTATGTDB-2024::dieu_89::khoan_4::0648, LAW-TTATGTDB-2024::dieu_89::khoan_2::diem_dd::0628, LAW-TTATGTDB-2024::dieu_89::khoan_2::diem_e::0629, LAW-TTATGTDB-2024::dieu_89::khoan_2::diem_i::0632, LAW-TTATGTDB-2024::dieu_89::khoan_2::diem_g::0630, LAW-TTATGTDB-2024::dieu_89::khoan_2::diem_k::0633, LAW-TTATGTDB-2024::dieu_89::khoan_2::diem_c::0626, LAW-TTATGTDB-2024::dieu_89::khoan_2::diem_d::0627, LAW-TTATGTDB-2024::dieu_89::khoan_3::diem_d::0638, LAW-TTATGTDB-2024::dieu_89::khoan_2::diem_b::0625`

## gqv2_dev_gqv2_new_dev_003_old_license_continues::enriched_text_full::base

- Query: `Giấy phép lái xe được cấp trước khi Luật Trật tự, an toàn giao thông đường bộ 2024 có hiệu lực có phải đổi ngay không?`
- Mode: `bm25`
- Failure types: `missing`
- Expected docs: `LAW-TTATGTDB-2024`
- Matched docs: `TT-13-2025-BCA, ND-168-2024, ND-168-2024, ND-168-2024, ND-168-2024, TT-105-2026-BCA, ND-168-2024, ND-168-2024, ND-168-2024, ND-168-2024`
- Matched chunks: `TT-13-2025-BCA::dieu_6::0120, ND-168-2024::dieu_32::khoan_1::0634, ND-168-2024::dieu_17::khoan_10::diem_c::0910, ND-168-2024::dieu_17::khoan_10::diem_b::0909, ND-168-2024::dieu_51::khoan_3::diem_a::0946, TT-105-2026-BCA::dieu_1::khoan_1::0016, ND-168-2024::dieu_21::khoan_2::diem_dd::0454, ND-168-2024::dieu_50::khoan_3::diem_a::0938, ND-168-2024::dieu_32::khoan_19::diem_dd::0653, ND-168-2024::dieu_32::khoan_20::0658`

## gqv2_dev_gqv2_new_dev_003_old_license_continues::enriched_text_full::normalized

- Query: `Giấy phép lái xe được cấp trước khi Luật Trật tự, an toàn giao thông đường bộ 2024 có hiệu lực có phải đổi ngay không?`
- Mode: `bm25`
- Failure types: `missing`
- Expected docs: `LAW-TTATGTDB-2024`
- Matched docs: `ND-168-2024, ND-168-2024, ND-168-2024, ND-168-2024, ND-168-2024, ND-168-2024, TT-13-2025-BCA, ND-168-2024, ND-168-2024, ND-168-2024`
- Matched chunks: `ND-168-2024::dieu_32::khoan_1::0634, ND-168-2024::dieu_17::khoan_10::diem_c::0910, ND-168-2024::dieu_17::khoan_10::diem_b::0909, ND-168-2024::dieu_51::khoan_3::diem_a::0946, ND-168-2024::dieu_32::khoan_19::diem_dd::0653, ND-168-2024::dieu_50::khoan_3::diem_a::0938, TT-13-2025-BCA::dieu_6::0120, ND-168-2024::dieu_21::khoan_2::diem_dd::0454, ND-168-2024::dieu_32::khoan_20::0658, ND-168-2024::dieu_32::khoan_12::diem_d::0622`

## gqv2_dev_gqv2_new_dev_003_old_license_continues::enriched_text_full::normalized_rerank

- Query: `Giấy phép lái xe được cấp trước khi Luật Trật tự, an toàn giao thông đường bộ 2024 có hiệu lực có phải đổi ngay không?`
- Mode: `bm25`
- Failure types: `missing`
- Expected docs: `LAW-TTATGTDB-2024`
- Matched docs: `ND-168-2024, ND-168-2024, ND-168-2024, ND-168-2024, ND-168-2024, ND-168-2024, TT-13-2025-BCA, ND-168-2024, ND-168-2024, ND-168-2024`
- Matched chunks: `ND-168-2024::dieu_32::khoan_1::0634, ND-168-2024::dieu_17::khoan_10::diem_c::0910, ND-168-2024::dieu_17::khoan_10::diem_b::0909, ND-168-2024::dieu_51::khoan_3::diem_a::0946, ND-168-2024::dieu_32::khoan_19::diem_dd::0653, ND-168-2024::dieu_50::khoan_3::diem_a::0938, TT-13-2025-BCA::dieu_6::0120, ND-168-2024::dieu_21::khoan_2::diem_dd::0454, ND-168-2024::dieu_32::khoan_20::0658, ND-168-2024::dieu_32::khoan_12::diem_d::0622`

## gqv2_dev_gqv2_new_dev_004_tt79_repeals_tt28_article2::text_only::base

- Query: `Thông tư 79/2024/TT-BCA có bãi bỏ Điều 2 Thông tư 28/2024/TT-BCA không?`
- Mode: `bm25`
- Failure types: `missing`
- Expected docs: `TT-79-2024-BCA`
- Matched docs: `TT-105-2026-BCA, TT-51-2025-BCA, TT-51-2025-BCA, TT-105-2026-BCA, TT-105-2026-BCA, TT-51-2025-BCA, TT-51-2025-BCA, TT-13-2025-BCA, TT-13-2025-BCA, TT-51-2025-BCA`
- Matched chunks: `TT-105-2026-BCA::dieu_4::0019, TT-51-2025-BCA::dieu_37::khoan_6::0010, TT-51-2025-BCA::dieu_37::khoan_5::0009, TT-105-2026-BCA::dieu_6::khoan_3::diem_b::0027, TT-105-2026-BCA::dieu_6::khoan_2::0025, TT-51-2025-BCA::section_or_paragraph::0001, TT-51-2025-BCA::dieu_37::khoan_4::0008, TT-13-2025-BCA::dieu_12::0159, TT-13-2025-BCA::dieu_12::khoan_12::0175, TT-51-2025-BCA::dieu_37::0007`

## gqv2_dev_gqv2_new_dev_004_tt79_repeals_tt28_article2::text_only::normalized

- Query: `Thông tư 79/2024/TT-BCA có bãi bỏ Điều 2 Thông tư 28/2024/TT-BCA không?`
- Mode: `bm25`
- Failure types: `missing`
- Expected docs: `TT-79-2024-BCA`
- Matched docs: `TT-105-2026-BCA, TT-51-2025-BCA, TT-105-2026-BCA, TT-51-2025-BCA, TT-51-2025-BCA, TT-105-2026-BCA, TT-105-2026-BCA, TT-13-2025-BCA, TT-13-2025-BCA, TT-51-2025-BCA`
- Matched chunks: `TT-105-2026-BCA::dieu_4::0019, TT-51-2025-BCA::dieu_37::khoan_6::0010, TT-105-2026-BCA::dieu_6::khoan_3::diem_b::0027, TT-51-2025-BCA::dieu_37::khoan_5::0009, TT-51-2025-BCA::dieu_37::khoan_4::0008, TT-105-2026-BCA::dieu_6::khoan_2::0025, TT-105-2026-BCA::dieu_6::khoan_3::diem_a::0026, TT-13-2025-BCA::dieu_12::khoan_12::0175, TT-13-2025-BCA::dieu_12::0159, TT-51-2025-BCA::dieu_37::0007`

## gqv2_dev_gqv2_new_dev_004_tt79_repeals_tt28_article2::text_only::normalized_rerank

- Query: `Thông tư 79/2024/TT-BCA có bãi bỏ Điều 2 Thông tư 28/2024/TT-BCA không?`
- Mode: `bm25`
- Failure types: `missing`
- Expected docs: `TT-79-2024-BCA`
- Matched docs: `TT-105-2026-BCA, TT-51-2025-BCA, TT-105-2026-BCA, TT-51-2025-BCA, TT-51-2025-BCA, TT-105-2026-BCA, TT-105-2026-BCA, TT-13-2025-BCA, TT-13-2025-BCA, TT-51-2025-BCA`
- Matched chunks: `TT-105-2026-BCA::dieu_4::0019, TT-51-2025-BCA::dieu_37::khoan_6::0010, TT-105-2026-BCA::dieu_6::khoan_3::diem_b::0027, TT-51-2025-BCA::dieu_37::khoan_5::0009, TT-51-2025-BCA::dieu_37::khoan_4::0008, TT-105-2026-BCA::dieu_6::khoan_2::0025, TT-105-2026-BCA::dieu_6::khoan_3::diem_a::0026, TT-13-2025-BCA::dieu_12::khoan_12::0175, TT-13-2025-BCA::dieu_12::0159, TT-51-2025-BCA::dieu_37::0007`

## gqv2_dev_gqv2_new_dev_006_inspection_any_center::enriched_text_lite::normalized

- Query: `Xe cơ giới có bắt buộc kiểm định tại cơ sở đăng kiểm ở nơi đăng ký xe không?`
- Mode: `bm25`
- Failure types: `wrong_article`
- Expected docs: `TT-47-2024-BGTVT`
- Matched docs: `TT-47-2024-BGTVT, TT-47-2024-BGTVT, TT-47-2024-BGTVT, TT-47-2024-BGTVT, TT-47-2024-BGTVT, TT-47-2024-BGTVT, TT-47-2024-BGTVT, TT-47-2024-BGTVT, TT-47-2024-BGTVT, TT-47-2024-BGTVT`
- Matched chunks: `TT-47-2024-BGTVT::dieu_35::khoan_6::0355, TT-47-2024-BGTVT::dieu_11::khoan_5::diem_b::0075, TT-47-2024-BGTVT::dieu_35::khoan_3::0299, TT-47-2024-BGTVT::dieu_11::khoan_6::diem_b::0077, TT-47-2024-BGTVT::dieu_35::khoan_2::diem_b::0281, TT-47-2024-BGTVT::dieu_12::khoan_4::diem_b::0083, TT-47-2024-BGTVT::dieu_24::khoan_5::diem_a::0203, TT-47-2024-BGTVT::dieu_12::khoan_6::diem_b::0085, TT-47-2024-BGTVT::dieu_35::khoan_2::diem_a::0280, TT-47-2024-BGTVT::dieu_35::khoan_5::0285`

## gqv2_dev_gqv2_new_dev_006_inspection_any_center::enriched_text_lite::normalized_rerank

- Query: `Xe cơ giới có bắt buộc kiểm định tại cơ sở đăng kiểm ở nơi đăng ký xe không?`
- Mode: `bm25`
- Failure types: `wrong_article`
- Expected docs: `TT-47-2024-BGTVT`
- Matched docs: `TT-47-2024-BGTVT, TT-47-2024-BGTVT, TT-47-2024-BGTVT, TT-47-2024-BGTVT, TT-47-2024-BGTVT, TT-47-2024-BGTVT, TT-47-2024-BGTVT, TT-47-2024-BGTVT, TT-47-2024-BGTVT, TT-47-2024-BGTVT`
- Matched chunks: `TT-47-2024-BGTVT::dieu_35::khoan_6::0355, TT-47-2024-BGTVT::dieu_11::khoan_5::diem_b::0075, TT-47-2024-BGTVT::dieu_35::khoan_3::0299, TT-47-2024-BGTVT::dieu_11::khoan_6::diem_b::0077, TT-47-2024-BGTVT::dieu_35::khoan_2::diem_b::0281, TT-47-2024-BGTVT::dieu_12::khoan_4::diem_b::0083, TT-47-2024-BGTVT::dieu_24::khoan_5::diem_a::0203, TT-47-2024-BGTVT::dieu_12::khoan_6::diem_b::0085, TT-47-2024-BGTVT::dieu_35::khoan_2::diem_a::0280, TT-47-2024-BGTVT::dieu_35::khoan_5::0285`

## gqv2_dev_gqv2_new_dev_006_inspection_any_center::enriched_text_full::normalized

- Query: `Xe cơ giới có bắt buộc kiểm định tại cơ sở đăng kiểm ở nơi đăng ký xe không?`
- Mode: `bm25`
- Failure types: `wrong_article`
- Expected docs: `TT-47-2024-BGTVT`
- Matched docs: `TT-47-2024-BGTVT, TT-47-2024-BGTVT, TT-47-2024-BGTVT, TT-47-2024-BGTVT, TT-47-2024-BGTVT, TT-47-2024-BGTVT, TT-47-2024-BGTVT, TT-47-2024-BGTVT, TT-47-2024-BGTVT, TT-47-2024-BGTVT`
- Matched chunks: `TT-47-2024-BGTVT::dieu_35::khoan_6::0355, TT-47-2024-BGTVT::dieu_35::khoan_3::0299, TT-47-2024-BGTVT::dieu_35::khoan_2::diem_b::0281, TT-47-2024-BGTVT::dieu_35::khoan_2::diem_a::0280, TT-47-2024-BGTVT::dieu_11::khoan_5::diem_b::0075, TT-47-2024-BGTVT::dieu_11::khoan_6::diem_b::0077, TT-47-2024-BGTVT::dieu_24::khoan_5::diem_a::0203, TT-47-2024-BGTVT::dieu_35::khoan_5::0285, TT-47-2024-BGTVT::dieu_12::khoan_4::diem_b::0083, TT-47-2024-BGTVT::dieu_35::khoan_12::0309`

## gqv2_dev_gqv2_new_dev_006_inspection_any_center::enriched_text_full::normalized_rerank

- Query: `Xe cơ giới có bắt buộc kiểm định tại cơ sở đăng kiểm ở nơi đăng ký xe không?`
- Mode: `bm25`
- Failure types: `wrong_article`
- Expected docs: `TT-47-2024-BGTVT`
- Matched docs: `TT-47-2024-BGTVT, TT-47-2024-BGTVT, TT-47-2024-BGTVT, TT-47-2024-BGTVT, TT-47-2024-BGTVT, TT-47-2024-BGTVT, TT-47-2024-BGTVT, TT-47-2024-BGTVT, TT-47-2024-BGTVT, TT-47-2024-BGTVT`
- Matched chunks: `TT-47-2024-BGTVT::dieu_35::khoan_6::0355, TT-47-2024-BGTVT::dieu_35::khoan_3::0299, TT-47-2024-BGTVT::dieu_35::khoan_2::diem_b::0281, TT-47-2024-BGTVT::dieu_35::khoan_2::diem_a::0280, TT-47-2024-BGTVT::dieu_11::khoan_5::diem_b::0075, TT-47-2024-BGTVT::dieu_11::khoan_6::diem_b::0077, TT-47-2024-BGTVT::dieu_24::khoan_5::diem_a::0203, TT-47-2024-BGTVT::dieu_35::khoan_5::0285, TT-47-2024-BGTVT::dieu_12::khoan_4::diem_b::0083, TT-47-2024-BGTVT::dieu_35::khoan_12::0309`

## gqv2_dev_gqv2_new_dev_009_registration_submission_channels::enriched_text_full::normalized

- Query: `Hồ sơ đăng ký xe có thể kê khai, nộp qua những hình thức nào?`
- Mode: `bm25`
- Failure types: `wrong_article`
- Expected docs: `TT-79-2024-BCA`
- Matched docs: `TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-65-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-105-2026-BCA, TT-79-2024-BCA`
- Matched chunks: `TT-79-2024-BCA::dieu_17::khoan_1::diem_a::0118, TT-79-2024-BCA::dieu_14::khoan_2::diem_b::0099, TT-79-2024-BCA::dieu_14::khoan_2::diem_c::0100, TT-65-2024-BCA::dieu_7::khoan_2::diem_b::0035, TT-79-2024-BCA::dieu_14::khoan_2::diem_d::0101, TT-79-2024-BCA::dieu_7::khoan_4::diem_a::0059, TT-79-2024-BCA::dieu_26::khoan_2::diem_a::0176, TT-79-2024-BCA::dieu_21::khoan_2::diem_a::0148, TT-105-2026-BCA::dieu_1::khoan_2::diem_b::0011, TT-79-2024-BCA::dieu_16::khoan_1::diem_dd::0111`

## gqv2_dev_gqv2_new_dev_009_registration_submission_channels::enriched_text_full::normalized_rerank

- Query: `Hồ sơ đăng ký xe có thể kê khai, nộp qua những hình thức nào?`
- Mode: `bm25`
- Failure types: `wrong_article`
- Expected docs: `TT-79-2024-BCA`
- Matched docs: `TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-65-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-105-2026-BCA, TT-79-2024-BCA`
- Matched chunks: `TT-79-2024-BCA::dieu_17::khoan_1::diem_a::0118, TT-79-2024-BCA::dieu_14::khoan_2::diem_b::0099, TT-79-2024-BCA::dieu_14::khoan_2::diem_c::0100, TT-65-2024-BCA::dieu_7::khoan_2::diem_b::0035, TT-79-2024-BCA::dieu_14::khoan_2::diem_d::0101, TT-79-2024-BCA::dieu_7::khoan_4::diem_a::0059, TT-79-2024-BCA::dieu_26::khoan_2::diem_a::0176, TT-79-2024-BCA::dieu_21::khoan_2::diem_a::0148, TT-105-2026-BCA::dieu_1::khoan_2::diem_b::0011, TT-79-2024-BCA::dieu_16::khoan_1::diem_dd::0111`

## gqv2_dev_gqv2_new_dev_010_road_infrastructure_components::enriched_text_lite::base

- Query: `Theo định nghĩa về kết cấu hạ tầng đường bộ, bến xe, bãi đỗ xe, trạm dừng nghỉ và hành lang an toàn đường bộ có được tính là thành phần của kết cấu hạ tầng đường bộ không?`
- Mode: `bm25`
- Failure types: `wrong_article`
- Expected docs: `LAW-DUONGBO-2024`
- Matched docs: `LAW-DUONGBO-2024, LAW-DUONGBO-2024, LAW-DUONGBO-2024, LAW-DUONGBO-2024, LAW-DUONGBO-2024, LAW-DUONGBO-2024, LAW-DUONGBO-2024, LAW-DUONGBO-2024, LAW-DUONGBO-2024, LAW-DUONGBO-2024`
- Matched chunks: `LAW-DUONGBO-2024::dieu_39::khoan_1::diem_b::0415, LAW-DUONGBO-2024::dieu_39::khoan_1::diem_dd::0418, LAW-DUONGBO-2024::dieu_39::khoan_1::diem_a::0414, LAW-DUONGBO-2024::dieu_39::khoan_1::diem_d::0417, LAW-DUONGBO-2024::dieu_39::khoan_5::0427, LAW-DUONGBO-2024::dieu_39::khoan_1::diem_c::0416, LAW-DUONGBO-2024::dieu_39::0413, LAW-DUONGBO-2024::dieu_39::khoan_3::0422, LAW-DUONGBO-2024::dieu_39::khoan_4::diem_c::0425, LAW-DUONGBO-2024::dieu_39::khoan_2::diem_a::0419`

## gqv2_dev_gqv2_new_dev_010_road_infrastructure_components::enriched_text_lite::normalized

- Query: `Theo định nghĩa về kết cấu hạ tầng đường bộ, bến xe, bãi đỗ xe, trạm dừng nghỉ và hành lang an toàn đường bộ có được tính là thành phần của kết cấu hạ tầng đường bộ không?`
- Mode: `bm25`
- Failure types: `wrong_article`
- Expected docs: `LAW-DUONGBO-2024`
- Matched docs: `LAW-DUONGBO-2024, LAW-DUONGBO-2024, LAW-DUONGBO-2024, LAW-DUONGBO-2024, LAW-DUONGBO-2024, LAW-DUONGBO-2024, LAW-DUONGBO-2024, LAW-DUONGBO-2024, LAW-DUONGBO-2024, LAW-DUONGBO-2024`
- Matched chunks: `LAW-DUONGBO-2024::dieu_39::khoan_1::diem_b::0415, LAW-DUONGBO-2024::dieu_39::khoan_1::diem_d::0417, LAW-DUONGBO-2024::dieu_39::khoan_1::diem_dd::0418, LAW-DUONGBO-2024::dieu_39::khoan_1::diem_a::0414, LAW-DUONGBO-2024::dieu_39::khoan_1::diem_c::0416, LAW-DUONGBO-2024::dieu_39::khoan_5::0427, LAW-DUONGBO-2024::dieu_39::0413, LAW-DUONGBO-2024::dieu_39::khoan_4::diem_c::0425, LAW-DUONGBO-2024::dieu_39::khoan_3::0422, LAW-DUONGBO-2024::dieu_39::khoan_2::diem_a::0419`

## gqv2_dev_gqv2_new_dev_010_road_infrastructure_components::enriched_text_lite::normalized_rerank

- Query: `Theo định nghĩa về kết cấu hạ tầng đường bộ, bến xe, bãi đỗ xe, trạm dừng nghỉ và hành lang an toàn đường bộ có được tính là thành phần của kết cấu hạ tầng đường bộ không?`
- Mode: `bm25`
- Failure types: `wrong_article`
- Expected docs: `LAW-DUONGBO-2024`
- Matched docs: `LAW-DUONGBO-2024, LAW-DUONGBO-2024, LAW-DUONGBO-2024, LAW-DUONGBO-2024, LAW-DUONGBO-2024, LAW-DUONGBO-2024, LAW-DUONGBO-2024, LAW-DUONGBO-2024, LAW-DUONGBO-2024, LAW-DUONGBO-2024`
- Matched chunks: `LAW-DUONGBO-2024::dieu_39::khoan_1::diem_b::0415, LAW-DUONGBO-2024::dieu_39::khoan_1::diem_d::0417, LAW-DUONGBO-2024::dieu_39::khoan_1::diem_dd::0418, LAW-DUONGBO-2024::dieu_39::khoan_1::diem_a::0414, LAW-DUONGBO-2024::dieu_39::khoan_1::diem_c::0416, LAW-DUONGBO-2024::dieu_39::khoan_5::0427, LAW-DUONGBO-2024::dieu_39::0413, LAW-DUONGBO-2024::dieu_39::khoan_4::diem_c::0425, LAW-DUONGBO-2024::dieu_39::khoan_3::0422, LAW-DUONGBO-2024::dieu_39::khoan_2::diem_a::0419`

## gqv2_dev_gqv2_new_dev_010_road_infrastructure_components::enriched_text_full::base

- Query: `Theo định nghĩa về kết cấu hạ tầng đường bộ, bến xe, bãi đỗ xe, trạm dừng nghỉ và hành lang an toàn đường bộ có được tính là thành phần của kết cấu hạ tầng đường bộ không?`
- Mode: `bm25`
- Failure types: `wrong_article`
- Expected docs: `LAW-DUONGBO-2024`
- Matched docs: `LAW-DUONGBO-2024, LAW-DUONGBO-2024, LAW-DUONGBO-2024, LAW-DUONGBO-2024, LAW-DUONGBO-2024, LAW-DUONGBO-2024, LAW-DUONGBO-2024, LAW-DUONGBO-2024, LAW-DUONGBO-2024, LAW-DUONGBO-2024`
- Matched chunks: `LAW-DUONGBO-2024::dieu_39::khoan_1::diem_b::0415, LAW-DUONGBO-2024::dieu_39::khoan_1::diem_dd::0418, LAW-DUONGBO-2024::dieu_39::khoan_1::diem_d::0417, LAW-DUONGBO-2024::dieu_39::khoan_1::diem_a::0414, LAW-DUONGBO-2024::dieu_39::khoan_5::0427, LAW-DUONGBO-2024::dieu_39::khoan_1::diem_c::0416, LAW-DUONGBO-2024::dieu_39::0413, LAW-DUONGBO-2024::dieu_39::khoan_3::0422, LAW-DUONGBO-2024::dieu_39::khoan_4::diem_c::0425, LAW-DUONGBO-2024::dieu_39::khoan_2::diem_a::0419`

## gqv2_dev_gqv2_new_dev_010_road_infrastructure_components::enriched_text_full::normalized

- Query: `Theo định nghĩa về kết cấu hạ tầng đường bộ, bến xe, bãi đỗ xe, trạm dừng nghỉ và hành lang an toàn đường bộ có được tính là thành phần của kết cấu hạ tầng đường bộ không?`
- Mode: `bm25`
- Failure types: `wrong_article`
- Expected docs: `LAW-DUONGBO-2024`
- Matched docs: `LAW-DUONGBO-2024, LAW-DUONGBO-2024, LAW-DUONGBO-2024, LAW-DUONGBO-2024, LAW-DUONGBO-2024, LAW-DUONGBO-2024, LAW-DUONGBO-2024, LAW-DUONGBO-2024, LAW-DUONGBO-2024, LAW-DUONGBO-2024`
- Matched chunks: `LAW-DUONGBO-2024::dieu_39::khoan_1::diem_b::0415, LAW-DUONGBO-2024::dieu_39::khoan_1::diem_d::0417, LAW-DUONGBO-2024::dieu_39::khoan_1::diem_a::0414, LAW-DUONGBO-2024::dieu_39::khoan_1::diem_dd::0418, LAW-DUONGBO-2024::dieu_39::khoan_5::0427, LAW-DUONGBO-2024::dieu_39::khoan_1::diem_c::0416, LAW-DUONGBO-2024::dieu_39::0413, LAW-DUONGBO-2024::dieu_39::khoan_3::0422, LAW-DUONGBO-2024::dieu_39::khoan_4::diem_c::0425, LAW-DUONGBO-2024::dieu_39::khoan_4::diem_a::0423`

## gqv2_dev_gqv2_new_dev_010_road_infrastructure_components::enriched_text_full::normalized_rerank

- Query: `Theo định nghĩa về kết cấu hạ tầng đường bộ, bến xe, bãi đỗ xe, trạm dừng nghỉ và hành lang an toàn đường bộ có được tính là thành phần của kết cấu hạ tầng đường bộ không?`
- Mode: `bm25`
- Failure types: `wrong_article`
- Expected docs: `LAW-DUONGBO-2024`
- Matched docs: `LAW-DUONGBO-2024, LAW-DUONGBO-2024, LAW-DUONGBO-2024, LAW-DUONGBO-2024, LAW-DUONGBO-2024, LAW-DUONGBO-2024, LAW-DUONGBO-2024, LAW-DUONGBO-2024, LAW-DUONGBO-2024, LAW-DUONGBO-2024`
- Matched chunks: `LAW-DUONGBO-2024::dieu_39::khoan_1::diem_b::0415, LAW-DUONGBO-2024::dieu_39::khoan_1::diem_d::0417, LAW-DUONGBO-2024::dieu_39::khoan_1::diem_a::0414, LAW-DUONGBO-2024::dieu_39::khoan_1::diem_dd::0418, LAW-DUONGBO-2024::dieu_39::khoan_5::0427, LAW-DUONGBO-2024::dieu_39::khoan_1::diem_c::0416, LAW-DUONGBO-2024::dieu_39::0413, LAW-DUONGBO-2024::dieu_39::khoan_3::0422, LAW-DUONGBO-2024::dieu_39::khoan_4::diem_c::0425, LAW-DUONGBO-2024::dieu_39::khoan_4::diem_a::0423`

## gqv2_dev_gqv2_new_dev_012_recovery_test_authorities::text_only::base

- Query: `Cơ quan nào có thẩm quyền kiểm tra kiến thức để phục hồi điểm GPLX?`
- Mode: `bm25`
- Failure types: `wrong_doc`
- Expected docs: `TT-65-2024-BCA`
- Matched docs: `ND-168-2024, TT-65-2024-BCA, TT-65-2024-BCA, TT-65-2024-BCA, TT-65-2024-BCA, TT-65-2024-BCA, TT-105-2026-BCA, TT-65-2024-BCA, TT-65-2024-BCA, ND-168-2024`
- Matched chunks: `ND-168-2024::dieu_51::khoan_1::diem_b::0942, TT-65-2024-BCA::dieu_4::0009, TT-65-2024-BCA::dieu_6::khoan_5::diem_b::0030, TT-65-2024-BCA::dieu_6::khoan_5::diem_a::0029, TT-65-2024-BCA::dieu_1::0002, TT-65-2024-BCA::dieu_5::khoan_1::diem_a::0013, TT-105-2026-BCA::dieu_1::khoan_3::0012, TT-65-2024-BCA::dieu_5::khoan_1::diem_c::0015, TT-65-2024-BCA::dieu_8::0040, ND-168-2024::dieu_2::khoan_5::0017`

## gqv2_dev_gqv2_new_dev_012_recovery_test_authorities::text_only::normalized

- Query: `Cơ quan nào có thẩm quyền kiểm tra kiến thức để phục hồi điểm GPLX?`
- Mode: `bm25`
- Failure types: `wrong_doc`
- Expected docs: `TT-65-2024-BCA`
- Matched docs: `ND-168-2024, TT-65-2024-BCA, TT-65-2024-BCA, TT-65-2024-BCA, TT-105-2026-BCA, ND-168-2024, TT-105-2026-BCA, TT-105-2026-BCA, TT-65-2024-BCA, TT-13-2025-BCA`
- Matched chunks: `ND-168-2024::dieu_51::khoan_1::diem_b::0942, TT-65-2024-BCA::dieu_6::khoan_5::diem_a::0029, TT-65-2024-BCA::dieu_6::khoan_5::diem_b::0030, TT-65-2024-BCA::dieu_1::0002, TT-105-2026-BCA::dieu_1::khoan_3::diem_a::0005, ND-168-2024::dieu_51::khoan_3::diem_a::0946, TT-105-2026-BCA::dieu_4::khoan_2::0021, TT-105-2026-BCA::dieu_1::khoan_4::0007, TT-65-2024-BCA::dieu_8::khoan_7::0046, TT-13-2025-BCA::dieu_6::0120`

## gqv2_dev_gqv2_new_dev_012_recovery_test_authorities::text_only::normalized_rerank

- Query: `Cơ quan nào có thẩm quyền kiểm tra kiến thức để phục hồi điểm GPLX?`
- Mode: `bm25`
- Failure types: `wrong_doc`
- Expected docs: `TT-65-2024-BCA`
- Matched docs: `ND-168-2024, TT-65-2024-BCA, TT-65-2024-BCA, TT-65-2024-BCA, TT-105-2026-BCA, ND-168-2024, TT-105-2026-BCA, TT-105-2026-BCA, TT-65-2024-BCA, TT-13-2025-BCA`
- Matched chunks: `ND-168-2024::dieu_51::khoan_1::diem_b::0942, TT-65-2024-BCA::dieu_6::khoan_5::diem_a::0029, TT-65-2024-BCA::dieu_6::khoan_5::diem_b::0030, TT-65-2024-BCA::dieu_1::0002, TT-105-2026-BCA::dieu_1::khoan_3::diem_a::0005, ND-168-2024::dieu_51::khoan_3::diem_a::0946, TT-105-2026-BCA::dieu_4::khoan_2::0021, TT-105-2026-BCA::dieu_1::khoan_4::0007, TT-65-2024-BCA::dieu_8::khoan_7::0046, TT-13-2025-BCA::dieu_6::0120`

## gqv2_dev_gqv2_new_dev_012_recovery_test_authorities::enriched_text_lite::base

- Query: `Cơ quan nào có thẩm quyền kiểm tra kiến thức để phục hồi điểm GPLX?`
- Mode: `bm25`
- Failure types: `wrong_doc`
- Expected docs: `TT-65-2024-BCA`
- Matched docs: `ND-168-2024, ND-168-2024, TT-65-2024-BCA, TT-65-2024-BCA, TT-13-2025-BCA, ND-168-2024, TT-65-2024-BCA, TT-65-2024-BCA, TT-65-2024-BCA, TT-65-2024-BCA`
- Matched chunks: `ND-168-2024::dieu_51::khoan_3::diem_a::0946, ND-168-2024::dieu_51::khoan_1::diem_b::0942, TT-65-2024-BCA::dieu_5::khoan_1::diem_c::0015, TT-65-2024-BCA::dieu_5::khoan_1::diem_a::0013, TT-13-2025-BCA::dieu_6::0120, ND-168-2024::dieu_51::khoan_1::diem_a::0941, TT-65-2024-BCA::dieu_6::khoan_5::diem_b::0030, TT-65-2024-BCA::dieu_4::0009, TT-65-2024-BCA::dieu_8::khoan_7::0046, TT-65-2024-BCA::dieu_7::khoan_3::diem_a::0036`

## gqv2_dev_gqv2_new_dev_012_recovery_test_authorities::enriched_text_lite::normalized

- Query: `Cơ quan nào có thẩm quyền kiểm tra kiến thức để phục hồi điểm GPLX?`
- Mode: `bm25`
- Failure types: `wrong_doc`
- Expected docs: `TT-65-2024-BCA`
- Matched docs: `ND-168-2024, ND-168-2024, TT-13-2025-BCA, TT-65-2024-BCA, TT-65-2024-BCA, TT-65-2024-BCA, TT-65-2024-BCA, TT-65-2024-BCA, TT-105-2026-BCA, TT-65-2024-BCA`
- Matched chunks: `ND-168-2024::dieu_51::khoan_3::diem_a::0946, ND-168-2024::dieu_51::khoan_1::diem_b::0942, TT-13-2025-BCA::dieu_6::0120, TT-65-2024-BCA::dieu_6::khoan_5::diem_b::0030, TT-65-2024-BCA::section_or_paragraph::0001, TT-65-2024-BCA::dieu_6::khoan_5::diem_a::0029, TT-65-2024-BCA::dieu_11::khoan_3::0055, TT-65-2024-BCA::dieu_8::khoan_7::0046, TT-105-2026-BCA::dieu_1::khoan_3::diem_a::0005, TT-65-2024-BCA::dieu_1::0002`

## gqv2_dev_gqv2_new_dev_012_recovery_test_authorities::enriched_text_lite::normalized_rerank

- Query: `Cơ quan nào có thẩm quyền kiểm tra kiến thức để phục hồi điểm GPLX?`
- Mode: `bm25`
- Failure types: `wrong_doc`
- Expected docs: `TT-65-2024-BCA`
- Matched docs: `ND-168-2024, ND-168-2024, TT-13-2025-BCA, TT-65-2024-BCA, TT-65-2024-BCA, TT-65-2024-BCA, TT-65-2024-BCA, TT-65-2024-BCA, TT-105-2026-BCA, TT-65-2024-BCA`
- Matched chunks: `ND-168-2024::dieu_51::khoan_3::diem_a::0946, ND-168-2024::dieu_51::khoan_1::diem_b::0942, TT-13-2025-BCA::dieu_6::0120, TT-65-2024-BCA::dieu_6::khoan_5::diem_b::0030, TT-65-2024-BCA::section_or_paragraph::0001, TT-65-2024-BCA::dieu_6::khoan_5::diem_a::0029, TT-65-2024-BCA::dieu_11::khoan_3::0055, TT-65-2024-BCA::dieu_8::khoan_7::0046, TT-105-2026-BCA::dieu_1::khoan_3::diem_a::0005, TT-65-2024-BCA::dieu_1::0002`

## gqv2_dev_gqv2_new_dev_012_recovery_test_authorities::enriched_text_full::base

- Query: `Cơ quan nào có thẩm quyền kiểm tra kiến thức để phục hồi điểm GPLX?`
- Mode: `bm25`
- Failure types: `wrong_article`
- Expected docs: `TT-65-2024-BCA`
- Matched docs: `TT-65-2024-BCA, TT-65-2024-BCA, ND-168-2024, TT-13-2025-BCA, TT-65-2024-BCA, TT-65-2024-BCA, TT-65-2024-BCA, TT-65-2024-BCA, TT-65-2024-BCA, ND-168-2024`
- Matched chunks: `TT-65-2024-BCA::dieu_5::khoan_1::diem_c::0015, TT-65-2024-BCA::dieu_5::khoan_1::diem_a::0013, ND-168-2024::dieu_51::khoan_3::diem_a::0946, TT-13-2025-BCA::dieu_6::0120, TT-65-2024-BCA::section_or_paragraph::0001, TT-65-2024-BCA::dieu_11::khoan_3::0055, TT-65-2024-BCA::dieu_8::khoan_4::0044, TT-65-2024-BCA::dieu_7::khoan_3::diem_a::0036, TT-65-2024-BCA::dieu_4::0009, ND-168-2024::dieu_51::khoan_1::diem_b::0942`

## gqv2_dev_gqv2_new_dev_012_recovery_test_authorities::enriched_text_full::normalized

- Query: `Cơ quan nào có thẩm quyền kiểm tra kiến thức để phục hồi điểm GPLX?`
- Mode: `bm25`
- Failure types: `wrong_doc`
- Expected docs: `TT-65-2024-BCA`
- Matched docs: `TT-13-2025-BCA, TT-65-2024-BCA, ND-168-2024, TT-65-2024-BCA, TT-65-2024-BCA, TT-65-2024-BCA, ND-168-2024, TT-65-2024-BCA, TT-65-2024-BCA, TT-65-2024-BCA`
- Matched chunks: `TT-13-2025-BCA::dieu_6::0120, TT-65-2024-BCA::section_or_paragraph::0001, ND-168-2024::dieu_51::khoan_3::diem_a::0946, TT-65-2024-BCA::dieu_6::khoan_5::diem_b::0030, TT-65-2024-BCA::dieu_11::khoan_3::0055, TT-65-2024-BCA::dieu_6::khoan_5::diem_a::0029, ND-168-2024::dieu_51::khoan_1::diem_b::0942, TT-65-2024-BCA::dieu_5::khoan_1::diem_a::0013, TT-65-2024-BCA::dieu_8::khoan_7::0046, TT-65-2024-BCA::dieu_5::khoan_1::diem_c::0015`

## gqv2_dev_gqv2_new_dev_012_recovery_test_authorities::enriched_text_full::normalized_rerank

- Query: `Cơ quan nào có thẩm quyền kiểm tra kiến thức để phục hồi điểm GPLX?`
- Mode: `bm25`
- Failure types: `wrong_doc`
- Expected docs: `TT-65-2024-BCA`
- Matched docs: `TT-13-2025-BCA, TT-65-2024-BCA, ND-168-2024, TT-65-2024-BCA, TT-65-2024-BCA, TT-65-2024-BCA, ND-168-2024, TT-65-2024-BCA, TT-65-2024-BCA, TT-65-2024-BCA`
- Matched chunks: `TT-13-2025-BCA::dieu_6::0120, TT-65-2024-BCA::section_or_paragraph::0001, ND-168-2024::dieu_51::khoan_3::diem_a::0946, TT-65-2024-BCA::dieu_6::khoan_5::diem_b::0030, TT-65-2024-BCA::dieu_11::khoan_3::0055, TT-65-2024-BCA::dieu_6::khoan_5::diem_a::0029, ND-168-2024::dieu_51::khoan_1::diem_b::0942, TT-65-2024-BCA::dieu_5::khoan_1::diem_a::0013, TT-65-2024-BCA::dieu_8::khoan_7::0046, TT-65-2024-BCA::dieu_5::khoan_1::diem_c::0015`

## gqv2_dev_gqv2_new_dev_013_road_law_effective_date::enriched_text_lite::base

- Query: `Luật Đường bộ 2024 nhìn chung có hiệu lực từ ngày nào?`
- Mode: `bm25`
- Failure types: `missing`
- Expected docs: `LAW-DUONGBO-2024`
- Matched docs: `LAW-TTATGTDB-2024, LAW-DUONGBO-2024, TT-105-2026-BCA, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, TT-13-2025-BCA, TT-13-2025-BCA, TT-79-2024-BCA, TT-79-2024-BCA`
- Matched chunks: `LAW-TTATGTDB-2024::dieu_88::khoan_3::0620, LAW-DUONGBO-2024::dieu_85::khoan_3::0751, TT-105-2026-BCA::dieu_6::khoan_2::0025, LAW-TTATGTDB-2024::dieu_88::khoan_4::0621, LAW-TTATGTDB-2024::dieu_88::khoan_2::0619, LAW-TTATGTDB-2024::dieu_88::khoan_1::0618, TT-13-2025-BCA::dieu_2::0003, TT-13-2025-BCA::dieu_2::0006, TT-79-2024-BCA::dieu_2::0346, TT-79-2024-BCA::dieu_2::0349`

## gqv2_dev_gqv2_new_dev_013_road_law_effective_date::enriched_text_full::base

- Query: `Luật Đường bộ 2024 nhìn chung có hiệu lực từ ngày nào?`
- Mode: `bm25`
- Failure types: `missing`
- Expected docs: `LAW-DUONGBO-2024`
- Matched docs: `LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-DUONGBO-2024, TT-79-2024-BCA, ND-168-2024, TT-13-2025-BCA, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, TT-13-2025-BCA, LAW-TTATGTDB-2024`
- Matched chunks: `LAW-TTATGTDB-2024::dieu_20::khoan_1::0205, LAW-TTATGTDB-2024::dieu_27::khoan_2::diem_d::0022, LAW-DUONGBO-2024::dieu_2::khoan_5::0008, TT-79-2024-BCA::dieu_37::khoan_5::diem_e::0311, ND-168-2024::dieu_8::khoan_3::diem_c::0196, TT-13-2025-BCA::dieu_14::khoan_2::0214, LAW-TTATGTDB-2024::dieu_27::khoan_2::diem_dd::0023, LAW-TTATGTDB-2024::dieu_27::khoan_2::diem_c::0021, TT-13-2025-BCA::dieu_14::khoan_2::0186, LAW-TTATGTDB-2024::dieu_17::khoan_2::diem_a::0176`

## gqv2_dev_gqv2_new_dev_013_road_law_effective_date::enriched_text_full::normalized

- Query: `Luật Đường bộ 2024 nhìn chung có hiệu lực từ ngày nào?`
- Mode: `bm25`
- Failure types: `missing`
- Expected docs: `LAW-DUONGBO-2024`
- Matched docs: `LAW-DUONGBO-2024, LAW-DUONGBO-2024, LAW-DUONGBO-2024, TT-13-2025-BCA, TT-79-2024-BCA, LAW-TTATGTDB-2024, TT-13-2025-BCA, LAW-TTATGTDB-2024, LAW-DUONGBO-2024, LAW-TTATGTDB-2024`
- Matched chunks: `LAW-DUONGBO-2024::dieu_2::khoan_5::0008, LAW-DUONGBO-2024::dieu_32::khoan_3::diem_i::0345, LAW-DUONGBO-2024::dieu_16::khoan_6::diem_c::0142, TT-13-2025-BCA::dieu_14::khoan_2::0214, TT-79-2024-BCA::dieu_37::khoan_5::diem_e::0311, LAW-TTATGTDB-2024::dieu_20::khoan_1::0205, TT-13-2025-BCA::dieu_14::khoan_2::0186, LAW-TTATGTDB-2024::dieu_27::khoan_2::diem_d::0022, LAW-DUONGBO-2024::dieu_24::khoan_5::0255, LAW-TTATGTDB-2024::dieu_17::khoan_2::diem_a::0176`

## gqv2_dev_gqv2_new_dev_013_road_law_effective_date::enriched_text_full::normalized_rerank

- Query: `Luật Đường bộ 2024 nhìn chung có hiệu lực từ ngày nào?`
- Mode: `bm25`
- Failure types: `missing`
- Expected docs: `LAW-DUONGBO-2024`
- Matched docs: `LAW-DUONGBO-2024, LAW-DUONGBO-2024, LAW-DUONGBO-2024, LAW-DUONGBO-2024, LAW-DUONGBO-2024, LAW-DUONGBO-2024, TT-13-2025-BCA, TT-79-2024-BCA, LAW-TTATGTDB-2024, LAW-DUONGBO-2024`
- Matched chunks: `LAW-DUONGBO-2024::dieu_2::khoan_5::0008, LAW-DUONGBO-2024::dieu_32::khoan_3::diem_i::0345, LAW-DUONGBO-2024::dieu_16::khoan_6::diem_c::0142, LAW-DUONGBO-2024::dieu_24::khoan_5::0255, LAW-DUONGBO-2024::dieu_5::khoan_3::0029, LAW-DUONGBO-2024::dieu_16::khoan_2::diem_b::0133, TT-13-2025-BCA::dieu_14::khoan_2::0214, TT-79-2024-BCA::dieu_37::khoan_5::diem_e::0311, LAW-TTATGTDB-2024::dieu_20::khoan_1::0205, LAW-DUONGBO-2024::dieu_16::khoan_4::diem_b::0137`

## gqv2_dev_gqv2_new_dev_022_registration_fee_payment::enriched_text_lite::normalized

- Query: `Lệ phí đăng ký xe có thể nộp bằng những cách nào?`
- Mode: `bm25`
- Failure types: `wrong_article`
- Expected docs: `TT-79-2024-BCA`
- Matched docs: `TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA`
- Matched chunks: `TT-79-2024-BCA::dieu_13::khoan_2::0092, TT-79-2024-BCA::dieu_14::khoan_1::diem_b::0095, TT-79-2024-BCA::dieu_7::khoan_4::diem_a::0059, TT-79-2024-BCA::dieu_23::khoan_1::diem_b::0160, TT-79-2024-BCA::dieu_14::khoan_2::diem_c::0100, TT-79-2024-BCA::dieu_29::khoan_1::diem_c::0201, TT-79-2024-BCA::dieu_21::khoan_2::diem_a::0148, TT-79-2024-BCA::dieu_33::khoan_7::diem_c::0245, TT-79-2024-BCA::dieu_33::khoan_16::diem_a::0265, TT-79-2024-BCA::dieu_20::khoan_1::0140`

## gqv2_dev_gqv2_new_dev_022_registration_fee_payment::enriched_text_lite::normalized_rerank

- Query: `Lệ phí đăng ký xe có thể nộp bằng những cách nào?`
- Mode: `bm25`
- Failure types: `wrong_article`
- Expected docs: `TT-79-2024-BCA`
- Matched docs: `TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA`
- Matched chunks: `TT-79-2024-BCA::dieu_13::khoan_2::0092, TT-79-2024-BCA::dieu_14::khoan_1::diem_b::0095, TT-79-2024-BCA::dieu_7::khoan_4::diem_a::0059, TT-79-2024-BCA::dieu_23::khoan_1::diem_b::0160, TT-79-2024-BCA::dieu_14::khoan_2::diem_c::0100, TT-79-2024-BCA::dieu_29::khoan_1::diem_c::0201, TT-79-2024-BCA::dieu_21::khoan_2::diem_a::0148, TT-79-2024-BCA::dieu_33::khoan_7::diem_c::0245, TT-79-2024-BCA::dieu_33::khoan_16::diem_a::0265, TT-79-2024-BCA::dieu_20::khoan_1::0140`

## gqv2_dev_gqv2_new_dev_022_registration_fee_payment::enriched_text_full::normalized

- Query: `Lệ phí đăng ký xe có thể nộp bằng những cách nào?`
- Mode: `bm25`
- Failure types: `wrong_article`
- Expected docs: `TT-79-2024-BCA`
- Matched docs: `TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA`
- Matched chunks: `TT-79-2024-BCA::dieu_14::khoan_1::diem_b::0095, TT-79-2024-BCA::dieu_13::khoan_2::0092, TT-79-2024-BCA::dieu_14::khoan_2::diem_c::0100, TT-79-2024-BCA::dieu_7::khoan_4::diem_a::0059, TT-79-2024-BCA::dieu_33::khoan_7::diem_c::0245, TT-79-2024-BCA::dieu_21::khoan_2::diem_a::0148, TT-79-2024-BCA::dieu_23::khoan_1::diem_b::0160, TT-79-2024-BCA::dieu_20::khoan_1::0140, TT-79-2024-BCA::dieu_33::khoan_16::diem_a::0265, TT-79-2024-BCA::dieu_17::khoan_2::diem_c::0121`

## gqv2_dev_gqv2_new_dev_022_registration_fee_payment::enriched_text_full::normalized_rerank

- Query: `Lệ phí đăng ký xe có thể nộp bằng những cách nào?`
- Mode: `bm25`
- Failure types: `wrong_article`
- Expected docs: `TT-79-2024-BCA`
- Matched docs: `TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA`
- Matched chunks: `TT-79-2024-BCA::dieu_14::khoan_1::diem_b::0095, TT-79-2024-BCA::dieu_13::khoan_2::0092, TT-79-2024-BCA::dieu_14::khoan_2::diem_c::0100, TT-79-2024-BCA::dieu_7::khoan_4::diem_a::0059, TT-79-2024-BCA::dieu_33::khoan_7::diem_c::0245, TT-79-2024-BCA::dieu_21::khoan_2::diem_a::0148, TT-79-2024-BCA::dieu_23::khoan_1::diem_b::0160, TT-79-2024-BCA::dieu_20::khoan_1::0140, TT-79-2024-BCA::dieu_33::khoan_16::diem_a::0265, TT-79-2024-BCA::dieu_17::khoan_2::diem_c::0121`

## gqv2_dev_gqv2_new_dev_026_road_law_early_effective_provisions::enriched_text_full::base

- Query: `Những quy định nào của Luật Đường bộ 2024 có hiệu lực sớm từ ngày 01/10/2024?`
- Mode: `bm25`
- Failure types: `missing`
- Expected docs: `LAW-DUONGBO-2024`
- Matched docs: `TT-13-2025-BCA, TT-13-2025-BCA, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024`
- Matched chunks: `TT-13-2025-BCA::dieu_14::khoan_2::0214, TT-13-2025-BCA::dieu_14::khoan_2::0186, LAW-TTATGTDB-2024::dieu_27::khoan_2::diem_d::0022, LAW-TTATGTDB-2024::dieu_8::khoan_1::0059, LAW-TTATGTDB-2024::dieu_6::khoan_3::0044, LAW-TTATGTDB-2024::dieu_5::khoan_1::0034, LAW-TTATGTDB-2024::dieu_3::khoan_4::0022, LAW-TTATGTDB-2024::dieu_6::khoan_1::0042, LAW-TTATGTDB-2024::dieu_9::khoan_24::0091, LAW-TTATGTDB-2024::dieu_9::khoan_13::0080`

## gqv2_dev_gqv2_new_dev_026_road_law_early_effective_provisions::enriched_text_full::normalized

- Query: `Những quy định nào của Luật Đường bộ 2024 có hiệu lực sớm từ ngày 01/10/2024?`
- Mode: `bm25`
- Failure types: `missing`
- Expected docs: `LAW-DUONGBO-2024`
- Matched docs: `TT-13-2025-BCA, TT-13-2025-BCA, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-DUONGBO-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024`
- Matched chunks: `TT-13-2025-BCA::dieu_14::khoan_2::0214, TT-13-2025-BCA::dieu_14::khoan_2::0186, LAW-TTATGTDB-2024::dieu_27::khoan_2::diem_d::0022, LAW-TTATGTDB-2024::dieu_80::khoan_3::0547, LAW-TTATGTDB-2024::dieu_8::khoan_1::0059, LAW-DUONGBO-2024::dieu_5::khoan_4::0030, LAW-TTATGTDB-2024::dieu_6::khoan_3::0044, LAW-TTATGTDB-2024::dieu_9::khoan_24::0091, LAW-TTATGTDB-2024::dieu_3::khoan_4::0022, LAW-TTATGTDB-2024::dieu_4::khoan_5::0031`

## gqv2_dev_gqv2_new_dev_026_road_law_early_effective_provisions::enriched_text_full::normalized_rerank

- Query: `Những quy định nào của Luật Đường bộ 2024 có hiệu lực sớm từ ngày 01/10/2024?`
- Mode: `bm25`
- Failure types: `missing`
- Expected docs: `LAW-DUONGBO-2024`
- Matched docs: `TT-13-2025-BCA, TT-13-2025-BCA, LAW-DUONGBO-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-DUONGBO-2024, LAW-TTATGTDB-2024, LAW-DUONGBO-2024`
- Matched chunks: `TT-13-2025-BCA::dieu_14::khoan_2::0214, TT-13-2025-BCA::dieu_14::khoan_2::0186, LAW-DUONGBO-2024::dieu_5::khoan_4::0030, LAW-TTATGTDB-2024::dieu_27::khoan_2::diem_d::0022, LAW-TTATGTDB-2024::dieu_80::khoan_3::0547, LAW-TTATGTDB-2024::dieu_8::khoan_1::0059, LAW-TTATGTDB-2024::dieu_6::khoan_3::0044, LAW-DUONGBO-2024::dieu_7::khoan_4::0046, LAW-TTATGTDB-2024::dieu_9::khoan_24::0091, LAW-DUONGBO-2024::dieu_7::khoan_1::0043`

## gqv2_dev_gqv2_new_dev_027_self_drive_rental_and_road_eligibility::text_only::base

- Query: `Khi doanh nghiệp giao ô tô tự lái cho khách, điều kiện GPLX nào vừa ràng buộc bên cho thuê vừa bảo đảm khách đủ điều kiện lái xe tham gia giao thông?`
- Mode: `bm25`
- Failure types: `wrong_doc`
- Expected docs: `LAW-DUONGBO-2024`
- Matched docs: `LAW-TTATGTDB-2024, LAW-DUONGBO-2024, ND-168-2024, LAW-DUONGBO-2024, LAW-DUONGBO-2024, LAW-DUONGBO-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-DUONGBO-2024`
- Matched chunks: `LAW-TTATGTDB-2024::dieu_45::khoan_2::diem_b::0224, LAW-DUONGBO-2024::dieu_56::khoan_10::0550, ND-168-2024::dieu_20::0413, LAW-DUONGBO-2024::dieu_72::khoan_3::diem_a::0664, LAW-DUONGBO-2024::dieu_57::khoan_1::diem_b::0558, LAW-DUONGBO-2024::dieu_57::khoan_2::0563, LAW-TTATGTDB-2024::dieu_53::khoan_3::0295, LAW-TTATGTDB-2024::dieu_11::khoan_12::0125, LAW-TTATGTDB-2024::dieu_49::khoan_1::diem_b::0253, LAW-DUONGBO-2024::dieu_78::khoan_1::diem_b::0707`

## gqv2_dev_gqv2_new_dev_027_self_drive_rental_and_road_eligibility::text_only::normalized

- Query: `Khi doanh nghiệp giao ô tô tự lái cho khách, điều kiện GPLX nào vừa ràng buộc bên cho thuê vừa bảo đảm khách đủ điều kiện lái xe tham gia giao thông?`
- Mode: `bm25`
- Failure types: `wrong_doc`
- Expected docs: `LAW-DUONGBO-2024`
- Matched docs: `LAW-TTATGTDB-2024, ND-168-2024, LAW-DUONGBO-2024, LAW-DUONGBO-2024, LAW-DUONGBO-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-DUONGBO-2024, LAW-TTATGTDB-2024, LAW-DUONGBO-2024`
- Matched chunks: `LAW-TTATGTDB-2024::dieu_45::khoan_2::diem_b::0224, ND-168-2024::dieu_20::0413, LAW-DUONGBO-2024::dieu_56::khoan_10::0550, LAW-DUONGBO-2024::dieu_72::khoan_3::diem_a::0664, LAW-DUONGBO-2024::dieu_57::khoan_1::diem_b::0558, LAW-TTATGTDB-2024::dieu_53::khoan_3::0295, LAW-TTATGTDB-2024::dieu_49::khoan_1::diem_b::0253, LAW-DUONGBO-2024::dieu_56::khoan_7::0544, LAW-TTATGTDB-2024::dieu_11::khoan_12::0125, LAW-DUONGBO-2024::dieu_78::khoan_1::diem_b::0707`

## gqv2_dev_gqv2_new_dev_027_self_drive_rental_and_road_eligibility::text_only::normalized_rerank

- Query: `Khi doanh nghiệp giao ô tô tự lái cho khách, điều kiện GPLX nào vừa ràng buộc bên cho thuê vừa bảo đảm khách đủ điều kiện lái xe tham gia giao thông?`
- Mode: `bm25`
- Failure types: `wrong_doc`
- Expected docs: `LAW-DUONGBO-2024`
- Matched docs: `LAW-TTATGTDB-2024, ND-168-2024, LAW-DUONGBO-2024, LAW-DUONGBO-2024, LAW-DUONGBO-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, LAW-DUONGBO-2024, LAW-TTATGTDB-2024, LAW-DUONGBO-2024`
- Matched chunks: `LAW-TTATGTDB-2024::dieu_45::khoan_2::diem_b::0224, ND-168-2024::dieu_20::0413, LAW-DUONGBO-2024::dieu_56::khoan_10::0550, LAW-DUONGBO-2024::dieu_72::khoan_3::diem_a::0664, LAW-DUONGBO-2024::dieu_57::khoan_1::diem_b::0558, LAW-TTATGTDB-2024::dieu_53::khoan_3::0295, LAW-TTATGTDB-2024::dieu_49::khoan_1::diem_b::0253, LAW-DUONGBO-2024::dieu_56::khoan_7::0544, LAW-TTATGTDB-2024::dieu_11::khoan_12::0125, LAW-DUONGBO-2024::dieu_78::khoan_1::diem_b::0707`

## gqv2_dev_gqv2_new_dev_027_self_drive_rental_and_road_eligibility::enriched_text_lite::base

- Query: `Khi doanh nghiệp giao ô tô tự lái cho khách, điều kiện GPLX nào vừa ràng buộc bên cho thuê vừa bảo đảm khách đủ điều kiện lái xe tham gia giao thông?`
- Mode: `bm25`
- Failure types: `wrong_doc`
- Expected docs: `LAW-DUONGBO-2024`
- Matched docs: `LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, ND-168-2024, ND-168-2024, ND-168-2024, LAW-TTATGTDB-2024, LAW-DUONGBO-2024, ND-168-2024, ND-168-2024, ND-168-2024`
- Matched chunks: `LAW-TTATGTDB-2024::dieu_45::khoan_2::diem_b::0224, LAW-TTATGTDB-2024::dieu_53::khoan_3::0295, ND-168-2024::dieu_20::khoan_1::diem_m::0433, ND-168-2024::dieu_20::khoan_5::diem_e::0430, ND-168-2024::dieu_20::khoan_3::diem_dd::0420, LAW-TTATGTDB-2024::dieu_45::khoan_2::diem_d::0226, LAW-DUONGBO-2024::dieu_56::khoan_10::0550, ND-168-2024::dieu_20::khoan_3::diem_b::0417, ND-168-2024::dieu_20::khoan_1::diem_k::0432, ND-168-2024::dieu_20::0413`

## gqv2_dev_gqv2_new_dev_027_self_drive_rental_and_road_eligibility::enriched_text_lite::normalized

- Query: `Khi doanh nghiệp giao ô tô tự lái cho khách, điều kiện GPLX nào vừa ràng buộc bên cho thuê vừa bảo đảm khách đủ điều kiện lái xe tham gia giao thông?`
- Mode: `bm25`
- Failure types: `wrong_doc`
- Expected docs: `LAW-DUONGBO-2024`
- Matched docs: `LAW-TTATGTDB-2024, ND-168-2024, LAW-TTATGTDB-2024, ND-168-2024, ND-168-2024, ND-168-2024, ND-168-2024, ND-168-2024, ND-168-2024, LAW-DUONGBO-2024`
- Matched chunks: `LAW-TTATGTDB-2024::dieu_45::khoan_2::diem_b::0224, ND-168-2024::dieu_20::khoan_1::diem_m::0433, LAW-TTATGTDB-2024::dieu_53::khoan_3::0295, ND-168-2024::dieu_20::khoan_5::diem_e::0430, ND-168-2024::dieu_20::khoan_3::diem_b::0417, ND-168-2024::dieu_20::khoan_3::diem_dd::0420, ND-168-2024::dieu_20::khoan_1::diem_k::0432, ND-168-2024::dieu_20::khoan_3::diem_h::0422, ND-168-2024::dieu_20::0413, LAW-DUONGBO-2024::dieu_56::khoan_10::0550`

## gqv2_dev_gqv2_new_dev_027_self_drive_rental_and_road_eligibility::enriched_text_lite::normalized_rerank

- Query: `Khi doanh nghiệp giao ô tô tự lái cho khách, điều kiện GPLX nào vừa ràng buộc bên cho thuê vừa bảo đảm khách đủ điều kiện lái xe tham gia giao thông?`
- Mode: `bm25`
- Failure types: `wrong_doc`
- Expected docs: `LAW-DUONGBO-2024`
- Matched docs: `LAW-TTATGTDB-2024, ND-168-2024, LAW-TTATGTDB-2024, ND-168-2024, ND-168-2024, ND-168-2024, ND-168-2024, ND-168-2024, ND-168-2024, LAW-DUONGBO-2024`
- Matched chunks: `LAW-TTATGTDB-2024::dieu_45::khoan_2::diem_b::0224, ND-168-2024::dieu_20::khoan_1::diem_m::0433, LAW-TTATGTDB-2024::dieu_53::khoan_3::0295, ND-168-2024::dieu_20::khoan_5::diem_e::0430, ND-168-2024::dieu_20::khoan_3::diem_b::0417, ND-168-2024::dieu_20::khoan_3::diem_dd::0420, ND-168-2024::dieu_20::khoan_1::diem_k::0432, ND-168-2024::dieu_20::khoan_3::diem_h::0422, ND-168-2024::dieu_20::0413, LAW-DUONGBO-2024::dieu_56::khoan_10::0550`

## gqv2_dev_gqv2_new_dev_027_self_drive_rental_and_road_eligibility::enriched_text_full::base

- Query: `Khi doanh nghiệp giao ô tô tự lái cho khách, điều kiện GPLX nào vừa ràng buộc bên cho thuê vừa bảo đảm khách đủ điều kiện lái xe tham gia giao thông?`
- Mode: `bm25`
- Failure types: `wrong_doc`
- Expected docs: `LAW-DUONGBO-2024`
- Matched docs: `LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, ND-168-2024, LAW-DUONGBO-2024, ND-168-2024, LAW-TTATGTDB-2024, ND-168-2024, LAW-TTATGTDB-2024, ND-168-2024, ND-168-2024`
- Matched chunks: `LAW-TTATGTDB-2024::dieu_45::khoan_2::diem_b::0224, LAW-TTATGTDB-2024::dieu_53::khoan_3::0295, ND-168-2024::dieu_20::khoan_1::diem_m::0433, LAW-DUONGBO-2024::dieu_56::khoan_10::0550, ND-168-2024::dieu_20::khoan_5::diem_e::0430, LAW-TTATGTDB-2024::dieu_45::khoan_2::diem_d::0226, ND-168-2024::dieu_20::khoan_3::diem_dd::0420, LAW-TTATGTDB-2024::dieu_45::khoan_1::diem_c::0219, ND-168-2024::dieu_20::0413, ND-168-2024::dieu_20::khoan_1::diem_k::0432`

## gqv2_dev_gqv2_new_dev_027_self_drive_rental_and_road_eligibility::enriched_text_full::normalized

- Query: `Khi doanh nghiệp giao ô tô tự lái cho khách, điều kiện GPLX nào vừa ràng buộc bên cho thuê vừa bảo đảm khách đủ điều kiện lái xe tham gia giao thông?`
- Mode: `bm25`
- Failure types: `wrong_doc`
- Expected docs: `LAW-DUONGBO-2024`
- Matched docs: `ND-168-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, ND-168-2024, LAW-DUONGBO-2024, ND-168-2024, ND-168-2024, ND-168-2024, ND-168-2024, ND-168-2024`
- Matched chunks: `ND-168-2024::dieu_20::khoan_1::diem_m::0433, LAW-TTATGTDB-2024::dieu_45::khoan_2::diem_b::0224, LAW-TTATGTDB-2024::dieu_53::khoan_3::0295, ND-168-2024::dieu_20::khoan_5::diem_e::0430, LAW-DUONGBO-2024::dieu_56::khoan_10::0550, ND-168-2024::dieu_20::khoan_3::diem_dd::0420, ND-168-2024::dieu_20::0413, ND-168-2024::dieu_20::khoan_1::diem_k::0432, ND-168-2024::dieu_20::khoan_3::diem_h::0422, ND-168-2024::dieu_20::khoan_3::diem_b::0417`

## gqv2_dev_gqv2_new_dev_027_self_drive_rental_and_road_eligibility::enriched_text_full::normalized_rerank

- Query: `Khi doanh nghiệp giao ô tô tự lái cho khách, điều kiện GPLX nào vừa ràng buộc bên cho thuê vừa bảo đảm khách đủ điều kiện lái xe tham gia giao thông?`
- Mode: `bm25`
- Failure types: `wrong_doc`
- Expected docs: `LAW-DUONGBO-2024`
- Matched docs: `ND-168-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, ND-168-2024, LAW-DUONGBO-2024, ND-168-2024, ND-168-2024, ND-168-2024, ND-168-2024, ND-168-2024`
- Matched chunks: `ND-168-2024::dieu_20::khoan_1::diem_m::0433, LAW-TTATGTDB-2024::dieu_45::khoan_2::diem_b::0224, LAW-TTATGTDB-2024::dieu_53::khoan_3::0295, ND-168-2024::dieu_20::khoan_5::diem_e::0430, LAW-DUONGBO-2024::dieu_56::khoan_10::0550, ND-168-2024::dieu_20::khoan_3::diem_dd::0420, ND-168-2024::dieu_20::0413, ND-168-2024::dieu_20::khoan_1::diem_k::0432, ND-168-2024::dieu_20::khoan_3::diem_h::0422, ND-168-2024::dieu_20::khoan_3::diem_b::0417`

## gqv2_validation_gqv2_val_039_effective_dates_law_exception::enriched_text_lite::base

- Query: `Luật Trật tự, an toàn giao thông đường bộ 2024 có hiệu lực chung từ ngày nào, và quy định tại khoản 3 Điều 10 có cùng ngày hiệu lực không?`
- Mode: `bm25`
- Failure types: `missing`
- Expected docs: `LAW-TTATGTDB-2024`
- Matched docs: `TT-105-2026-BCA, LAW-TTATGTDB-2024, ND-241-2026, TT-105-2026-BCA, ND-241-2026, ND-241-2026, ND-241-2026, TT-105-2026-BCA, TT-47-2024-BGTVT, ND-241-2026`
- Matched chunks: `TT-105-2026-BCA::dieu_6::khoan_2::0025, LAW-TTATGTDB-2024::dieu_88::khoan_3::0620, ND-241-2026::dieu_2::khoan_2::0222, TT-105-2026-BCA::dieu_6::khoan_4::0028, ND-241-2026::dieu_1::0211, ND-241-2026::dieu_3::khoan_2::diem_d::0255, ND-241-2026::dieu_2::khoan_4::0227, TT-105-2026-BCA::dieu_6::khoan_6::0030, TT-47-2024-BGTVT::dieu_35::khoan_1::diem_g::0271, ND-241-2026::dieu_2::khoan_2::0224`

## gqv2_validation_gqv2_val_039_effective_dates_law_exception::enriched_text_lite::normalized

- Query: `Luật Trật tự, an toàn giao thông đường bộ 2024 có hiệu lực chung từ ngày nào, và quy định tại khoản 3 Điều 10 có cùng ngày hiệu lực không?`
- Mode: `bm25`
- Failure types: `missing`
- Expected docs: `LAW-TTATGTDB-2024`
- Matched docs: `TT-105-2026-BCA, LAW-TTATGTDB-2024, TT-105-2026-BCA, TT-47-2024-BGTVT, ND-241-2026, ND-241-2026, ND-241-2026, TT-105-2026-BCA, TT-47-2024-BGTVT, ND-241-2026`
- Matched chunks: `TT-105-2026-BCA::dieu_6::khoan_2::0025, LAW-TTATGTDB-2024::dieu_88::khoan_3::0620, TT-105-2026-BCA::dieu_6::khoan_4::0028, TT-47-2024-BGTVT::dieu_35::khoan_1::diem_g::0271, ND-241-2026::dieu_2::khoan_2::0222, ND-241-2026::dieu_1::0211, ND-241-2026::dieu_3::khoan_2::diem_d::0255, TT-105-2026-BCA::dieu_6::khoan_6::0030, TT-47-2024-BGTVT::dieu_35::khoan_1::diem_d::0268, ND-241-2026::dieu_2::khoan_4::0227`

## gqv2_validation_gqv2_val_039_effective_dates_law_exception::enriched_text_lite::normalized_rerank

- Query: `Luật Trật tự, an toàn giao thông đường bộ 2024 có hiệu lực chung từ ngày nào, và quy định tại khoản 3 Điều 10 có cùng ngày hiệu lực không?`
- Mode: `bm25`
- Failure types: `missing`
- Expected docs: `LAW-TTATGTDB-2024`
- Matched docs: `TT-105-2026-BCA, LAW-TTATGTDB-2024, TT-105-2026-BCA, TT-47-2024-BGTVT, ND-241-2026, ND-241-2026, ND-241-2026, TT-105-2026-BCA, TT-47-2024-BGTVT, ND-241-2026`
- Matched chunks: `TT-105-2026-BCA::dieu_6::khoan_2::0025, LAW-TTATGTDB-2024::dieu_88::khoan_3::0620, TT-105-2026-BCA::dieu_6::khoan_4::0028, TT-47-2024-BGTVT::dieu_35::khoan_1::diem_g::0271, ND-241-2026::dieu_2::khoan_2::0222, ND-241-2026::dieu_1::0211, ND-241-2026::dieu_3::khoan_2::diem_d::0255, TT-105-2026-BCA::dieu_6::khoan_6::0030, TT-47-2024-BGTVT::dieu_35::khoan_1::diem_d::0268, ND-241-2026::dieu_2::khoan_4::0227`

## gqv2_validation_gqv2_val_039_effective_dates_law_exception::enriched_text_full::base

- Query: `Luật Trật tự, an toàn giao thông đường bộ 2024 có hiệu lực chung từ ngày nào, và quy định tại khoản 3 Điều 10 có cùng ngày hiệu lực không?`
- Mode: `bm25`
- Failure types: `missing`
- Expected docs: `LAW-TTATGTDB-2024`
- Matched docs: `ND-241-2026, ND-241-2026, ND-241-2026, ND-241-2026, ND-241-2026, ND-241-2026, ND-241-2026, ND-241-2026, ND-241-2026, ND-241-2026`
- Matched chunks: `ND-241-2026::dieu_3::0250, ND-241-2026::dieu_2::khoan_2::0222, ND-241-2026::dieu_2::khoan_2::diem_e::0233, ND-241-2026::dieu_28::khoan_2::0210, ND-241-2026::dieu_1::0211, ND-241-2026::dieu_2::khoan_4::0227, ND-241-2026::dieu_2::0219, ND-241-2026::dieu_3::khoan_2::diem_d::0255, ND-241-2026::dieu_2::khoan_2::0224, ND-241-2026::dieu_3::0248`

## gqv2_validation_gqv2_val_039_effective_dates_law_exception::enriched_text_full::normalized

- Query: `Luật Trật tự, an toàn giao thông đường bộ 2024 có hiệu lực chung từ ngày nào, và quy định tại khoản 3 Điều 10 có cùng ngày hiệu lực không?`
- Mode: `bm25`
- Failure types: `missing`
- Expected docs: `LAW-TTATGTDB-2024`
- Matched docs: `ND-241-2026, ND-241-2026, ND-241-2026, ND-241-2026, ND-241-2026, ND-241-2026, ND-241-2026, ND-241-2026, ND-241-2026, ND-241-2026`
- Matched chunks: `ND-241-2026::dieu_1::0211, ND-241-2026::dieu_3::khoan_2::diem_d::0255, ND-241-2026::dieu_2::khoan_2::diem_e::0233, ND-241-2026::dieu_2::khoan_2::0222, ND-241-2026::dieu_3::0250, ND-241-2026::dieu_2::khoan_4::0227, ND-241-2026::dieu_28::khoan_2::0210, ND-241-2026::dieu_2::khoan_2::0224, ND-241-2026::dieu_2::0219, ND-241-2026::dieu_2::khoan_4::0237`

## gqv2_validation_gqv2_val_039_effective_dates_law_exception::enriched_text_full::normalized_rerank

- Query: `Luật Trật tự, an toàn giao thông đường bộ 2024 có hiệu lực chung từ ngày nào, và quy định tại khoản 3 Điều 10 có cùng ngày hiệu lực không?`
- Mode: `bm25`
- Failure types: `missing`
- Expected docs: `LAW-TTATGTDB-2024`
- Matched docs: `ND-241-2026, ND-241-2026, ND-241-2026, ND-241-2026, ND-241-2026, ND-241-2026, ND-241-2026, ND-241-2026, ND-241-2026, ND-241-2026`
- Matched chunks: `ND-241-2026::dieu_1::0211, ND-241-2026::dieu_3::khoan_2::diem_d::0255, ND-241-2026::dieu_2::khoan_2::diem_e::0233, ND-241-2026::dieu_2::khoan_2::0222, ND-241-2026::dieu_3::0250, ND-241-2026::dieu_2::khoan_4::0227, ND-241-2026::dieu_28::khoan_2::0210, ND-241-2026::dieu_2::khoan_2::0224, ND-241-2026::dieu_2::0219, ND-241-2026::dieu_2::khoan_4::0237`

## gqv2_validation_gqv2_val_041_old_a1_optional_exchange::text_only::base

- Query: `Hai mốc 30 ngày đối với việc thay đổi thông tin hoặc cải tạo xe và việc chuyển quyền sở hữu xe được tính từ đâu, và chủ xe phải thực hiện thủ tục gì trong từng trường hợp?`
- Mode: `bm25`
- Failure types: `validity_wrong`
- Expected docs: `TT-79-2024-BCA`
- Matched docs: `TT-79-2024-BCA, TT-79-2024-BCA, TT-47-2024-BGTVT, TT-47-2024-BGTVT, TT-47-2024-BGTVT, TT-47-2024-BGTVT, TT-47-2024-BGTVT, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA`
- Matched chunks: `TT-79-2024-BCA::dieu_6::khoan_5::diem_b::0046, TT-79-2024-BCA::dieu_6::khoan_4::0044, TT-47-2024-BGTVT::dieu_22::khoan_1::diem_h::0185, TT-47-2024-BGTVT::dieu_21::khoan_1::diem_i::0173, TT-47-2024-BGTVT::dieu_24::khoan_4::diem_b::0202, TT-47-2024-BGTVT::dieu_23::khoan_2::diem_b::0191, TT-47-2024-BGTVT::dieu_24::khoan_4::diem_a::0201, TT-79-2024-BCA::dieu_32::khoan_3::diem_b::0225, TT-79-2024-BCA::dieu_6::khoan_5::diem_a::0045, TT-79-2024-BCA::dieu_7::khoan_4::diem_a::0059`

## gqv2_validation_gqv2_val_041_old_a1_optional_exchange::text_only::normalized

- Query: `Hai mốc 30 ngày đối với việc thay đổi thông tin hoặc cải tạo xe và việc chuyển quyền sở hữu xe được tính từ đâu, và chủ xe phải thực hiện thủ tục gì trong từng trường hợp?`
- Mode: `bm25`
- Failure types: `validity_wrong`
- Expected docs: `TT-79-2024-BCA`
- Matched docs: `TT-79-2024-BCA, TT-79-2024-BCA, TT-47-2024-BGTVT, TT-47-2024-BGTVT, TT-47-2024-BGTVT, TT-47-2024-BGTVT, TT-79-2024-BCA, TT-47-2024-BGTVT, TT-79-2024-BCA, TT-47-2024-BGTVT`
- Matched chunks: `TT-79-2024-BCA::dieu_6::khoan_5::diem_b::0046, TT-79-2024-BCA::dieu_6::khoan_4::0044, TT-47-2024-BGTVT::dieu_22::khoan_1::diem_h::0185, TT-47-2024-BGTVT::dieu_24::khoan_4::diem_b::0202, TT-47-2024-BGTVT::dieu_21::khoan_1::diem_i::0173, TT-47-2024-BGTVT::dieu_23::khoan_2::diem_b::0191, TT-79-2024-BCA::dieu_32::khoan_3::diem_b::0225, TT-47-2024-BGTVT::dieu_24::khoan_4::diem_a::0201, TT-79-2024-BCA::dieu_6::khoan_5::diem_a::0045, TT-47-2024-BGTVT::dieu_24::khoan_5::diem_b::0204`

## gqv2_validation_gqv2_val_041_old_a1_optional_exchange::text_only::normalized_rerank

- Query: `Hai mốc 30 ngày đối với việc thay đổi thông tin hoặc cải tạo xe và việc chuyển quyền sở hữu xe được tính từ đâu, và chủ xe phải thực hiện thủ tục gì trong từng trường hợp?`
- Mode: `bm25`
- Failure types: `validity_wrong`
- Expected docs: `TT-79-2024-BCA`
- Matched docs: `TT-79-2024-BCA, TT-79-2024-BCA, TT-47-2024-BGTVT, TT-47-2024-BGTVT, TT-47-2024-BGTVT, TT-47-2024-BGTVT, TT-79-2024-BCA, TT-47-2024-BGTVT, TT-79-2024-BCA, TT-47-2024-BGTVT`
- Matched chunks: `TT-79-2024-BCA::dieu_6::khoan_5::diem_b::0046, TT-79-2024-BCA::dieu_6::khoan_4::0044, TT-47-2024-BGTVT::dieu_22::khoan_1::diem_h::0185, TT-47-2024-BGTVT::dieu_24::khoan_4::diem_b::0202, TT-47-2024-BGTVT::dieu_21::khoan_1::diem_i::0173, TT-47-2024-BGTVT::dieu_23::khoan_2::diem_b::0191, TT-79-2024-BCA::dieu_32::khoan_3::diem_b::0225, TT-47-2024-BGTVT::dieu_24::khoan_4::diem_a::0201, TT-79-2024-BCA::dieu_6::khoan_5::diem_a::0045, TT-47-2024-BGTVT::dieu_24::khoan_5::diem_b::0204`

## gqv2_validation_gqv2_val_041_old_a1_optional_exchange::enriched_text_lite::base

- Query: `Hai mốc 30 ngày đối với việc thay đổi thông tin hoặc cải tạo xe và việc chuyển quyền sở hữu xe được tính từ đâu, và chủ xe phải thực hiện thủ tục gì trong từng trường hợp?`
- Mode: `bm25`
- Failure types: `validity_wrong`
- Expected docs: `TT-79-2024-BCA`
- Matched docs: `TT-47-2024-BGTVT, TT-79-2024-BCA, TT-79-2024-BCA, TT-47-2024-BGTVT, TT-47-2024-BGTVT, TT-47-2024-BGTVT, TT-79-2024-BCA, TT-79-2024-BCA, TT-47-2024-BGTVT, TT-79-2024-BCA`
- Matched chunks: `TT-47-2024-BGTVT::dieu_23::khoan_2::diem_b::0191, TT-79-2024-BCA::dieu_6::khoan_5::diem_b::0046, TT-79-2024-BCA::dieu_32::khoan_3::diem_b::0225, TT-47-2024-BGTVT::dieu_24::khoan_5::diem_b::0204, TT-47-2024-BGTVT::dieu_24::khoan_4::diem_b::0202, TT-47-2024-BGTVT::dieu_24::khoan_4::diem_a::0201, TT-79-2024-BCA::dieu_6::khoan_4::0044, TT-79-2024-BCA::dieu_3::0355, TT-47-2024-BGTVT::dieu_22::khoan_1::diem_h::0185, TT-79-2024-BCA::dieu_32::khoan_3::diem_a::0224`

## gqv2_validation_gqv2_val_041_old_a1_optional_exchange::enriched_text_lite::normalized

- Query: `Hai mốc 30 ngày đối với việc thay đổi thông tin hoặc cải tạo xe và việc chuyển quyền sở hữu xe được tính từ đâu, và chủ xe phải thực hiện thủ tục gì trong từng trường hợp?`
- Mode: `bm25`
- Failure types: `validity_wrong`
- Expected docs: `TT-79-2024-BCA`
- Matched docs: `TT-47-2024-BGTVT, TT-79-2024-BCA, TT-79-2024-BCA, TT-47-2024-BGTVT, TT-47-2024-BGTVT, TT-79-2024-BCA, TT-79-2024-BCA, TT-47-2024-BGTVT, TT-47-2024-BGTVT, TT-47-2024-BGTVT`
- Matched chunks: `TT-47-2024-BGTVT::dieu_23::khoan_2::diem_b::0191, TT-79-2024-BCA::dieu_6::khoan_5::diem_b::0046, TT-79-2024-BCA::dieu_32::khoan_3::diem_b::0225, TT-47-2024-BGTVT::dieu_24::khoan_5::diem_b::0204, TT-47-2024-BGTVT::dieu_24::khoan_4::diem_b::0202, TT-79-2024-BCA::dieu_6::khoan_4::0044, TT-79-2024-BCA::dieu_3::0355, TT-47-2024-BGTVT::dieu_22::khoan_1::diem_h::0185, TT-47-2024-BGTVT::dieu_24::khoan_4::diem_a::0201, TT-47-2024-BGTVT::dieu_23::khoan_2::diem_a::0190`

## gqv2_validation_gqv2_val_041_old_a1_optional_exchange::enriched_text_lite::normalized_rerank

- Query: `Hai mốc 30 ngày đối với việc thay đổi thông tin hoặc cải tạo xe và việc chuyển quyền sở hữu xe được tính từ đâu, và chủ xe phải thực hiện thủ tục gì trong từng trường hợp?`
- Mode: `bm25`
- Failure types: `validity_wrong`
- Expected docs: `TT-79-2024-BCA`
- Matched docs: `TT-47-2024-BGTVT, TT-79-2024-BCA, TT-79-2024-BCA, TT-47-2024-BGTVT, TT-47-2024-BGTVT, TT-79-2024-BCA, TT-79-2024-BCA, TT-47-2024-BGTVT, TT-47-2024-BGTVT, TT-47-2024-BGTVT`
- Matched chunks: `TT-47-2024-BGTVT::dieu_23::khoan_2::diem_b::0191, TT-79-2024-BCA::dieu_6::khoan_5::diem_b::0046, TT-79-2024-BCA::dieu_32::khoan_3::diem_b::0225, TT-47-2024-BGTVT::dieu_24::khoan_5::diem_b::0204, TT-47-2024-BGTVT::dieu_24::khoan_4::diem_b::0202, TT-79-2024-BCA::dieu_6::khoan_4::0044, TT-79-2024-BCA::dieu_3::0355, TT-47-2024-BGTVT::dieu_22::khoan_1::diem_h::0185, TT-47-2024-BGTVT::dieu_24::khoan_4::diem_a::0201, TT-47-2024-BGTVT::dieu_23::khoan_2::diem_a::0190`

## gqv2_validation_gqv2_val_041_old_a1_optional_exchange::enriched_text_full::base

- Query: `Hai mốc 30 ngày đối với việc thay đổi thông tin hoặc cải tạo xe và việc chuyển quyền sở hữu xe được tính từ đâu, và chủ xe phải thực hiện thủ tục gì trong từng trường hợp?`
- Mode: `bm25`
- Failure types: `validity_wrong`
- Expected docs: `TT-79-2024-BCA`
- Matched docs: `TT-47-2024-BGTVT, TT-47-2024-BGTVT, TT-79-2024-BCA, TT-79-2024-BCA, TT-79-2024-BCA, TT-47-2024-BGTVT, TT-47-2024-BGTVT, TT-79-2024-BCA, TT-47-2024-BGTVT, TT-47-2024-BGTVT`
- Matched chunks: `TT-47-2024-BGTVT::dieu_23::khoan_2::diem_b::0191, TT-47-2024-BGTVT::dieu_24::khoan_5::diem_b::0204, TT-79-2024-BCA::dieu_6::khoan_5::diem_b::0046, TT-79-2024-BCA::dieu_6::khoan_4::0044, TT-79-2024-BCA::dieu_32::khoan_3::diem_b::0225, TT-47-2024-BGTVT::dieu_24::khoan_4::diem_b::0202, TT-47-2024-BGTVT::dieu_24::khoan_5::diem_a::0203, TT-79-2024-BCA::dieu_3::0355, TT-47-2024-BGTVT::dieu_21::khoan_1::diem_i::0173, TT-47-2024-BGTVT::dieu_22::khoan_1::diem_h::0185`

## gqv2_validation_gqv2_val_042_license_expired_or_withdrawn::text_only::base

- Query: `Giấy phép lái xe hết hạn hoặc bị thu hồi còn hiệu lực không, và người lái xe tham gia giao thông có được dùng một trong các giấy phép đó chỉ vì vẫn còn điểm không?`
- Mode: `bm25`
- Failure types: `missing`
- Expected docs: `LAW-TTATGTDB-2024`
- Matched docs: `ND-168-2024, ND-168-2024, ND-168-2024, ND-168-2024, ND-168-2024, LAW-DUONGBO-2024, LAW-TTATGTDB-2024, LAW-DUONGBO-2024, ND-168-2024, LAW-TTATGTDB-2024`
- Matched chunks: `ND-168-2024::dieu_18::khoan_8::diem_b::0407, ND-168-2024::dieu_18::khoan_7::diem_b::0400, ND-168-2024::dieu_18::khoan_5::diem_a::0395, ND-168-2024::dieu_50::khoan_2::diem_c::0934, ND-168-2024::dieu_19::khoan_2::0412, LAW-DUONGBO-2024::dieu_58::khoan_2::diem_g::0576, LAW-TTATGTDB-2024::dieu_58::khoan_3::0361, LAW-DUONGBO-2024::dieu_62::khoan_2::diem_b::0613, ND-168-2024::dieu_21::khoan_12::diem_c::0479, LAW-TTATGTDB-2024::dieu_57::khoan_8::diem_a::0353`

## gqv2_validation_gqv2_val_042_license_expired_or_withdrawn::text_only::normalized

- Query: `Giấy phép lái xe hết hạn hoặc bị thu hồi còn hiệu lực không, và người lái xe tham gia giao thông có được dùng một trong các giấy phép đó chỉ vì vẫn còn điểm không?`
- Mode: `bm25`
- Failure types: `missing`
- Expected docs: `LAW-TTATGTDB-2024`
- Matched docs: `ND-168-2024, ND-168-2024, ND-168-2024, ND-168-2024, LAW-DUONGBO-2024, ND-168-2024, LAW-TTATGTDB-2024, LAW-DUONGBO-2024, ND-168-2024, LAW-TTATGTDB-2024`
- Matched chunks: `ND-168-2024::dieu_18::khoan_8::diem_b::0407, ND-168-2024::dieu_18::khoan_5::diem_a::0395, ND-168-2024::dieu_18::khoan_7::diem_b::0400, ND-168-2024::dieu_50::khoan_2::diem_c::0934, LAW-DUONGBO-2024::dieu_58::khoan_2::diem_g::0576, ND-168-2024::dieu_19::khoan_2::0412, LAW-TTATGTDB-2024::dieu_58::khoan_3::0361, LAW-DUONGBO-2024::dieu_62::khoan_2::diem_b::0613, ND-168-2024::dieu_3::khoan_4::diem_b::0039, LAW-TTATGTDB-2024::dieu_62::khoan_5::diem_c::0408`

## gqv2_validation_gqv2_val_042_license_expired_or_withdrawn::text_only::normalized_rerank

- Query: `Giấy phép lái xe hết hạn hoặc bị thu hồi còn hiệu lực không, và người lái xe tham gia giao thông có được dùng một trong các giấy phép đó chỉ vì vẫn còn điểm không?`
- Mode: `bm25`
- Failure types: `missing`
- Expected docs: `LAW-TTATGTDB-2024`
- Matched docs: `ND-168-2024, ND-168-2024, ND-168-2024, ND-168-2024, LAW-DUONGBO-2024, ND-168-2024, LAW-TTATGTDB-2024, LAW-DUONGBO-2024, ND-168-2024, LAW-TTATGTDB-2024`
- Matched chunks: `ND-168-2024::dieu_18::khoan_8::diem_b::0407, ND-168-2024::dieu_18::khoan_5::diem_a::0395, ND-168-2024::dieu_18::khoan_7::diem_b::0400, ND-168-2024::dieu_50::khoan_2::diem_c::0934, LAW-DUONGBO-2024::dieu_58::khoan_2::diem_g::0576, ND-168-2024::dieu_19::khoan_2::0412, LAW-TTATGTDB-2024::dieu_58::khoan_3::0361, LAW-DUONGBO-2024::dieu_62::khoan_2::diem_b::0613, ND-168-2024::dieu_3::khoan_4::diem_b::0039, LAW-TTATGTDB-2024::dieu_62::khoan_5::diem_c::0408`

## gqv2_validation_gqv2_val_042_license_expired_or_withdrawn::enriched_text_lite::base

- Query: `Giấy phép lái xe hết hạn hoặc bị thu hồi còn hiệu lực không, và người lái xe tham gia giao thông có được dùng một trong các giấy phép đó chỉ vì vẫn còn điểm không?`
- Mode: `bm25`
- Failure types: `missing`
- Expected docs: `LAW-TTATGTDB-2024`
- Matched docs: `ND-168-2024, ND-168-2024, LAW-TTATGTDB-2024, ND-168-2024, ND-168-2024, ND-168-2024, LAW-TTATGTDB-2024, ND-168-2024, LAW-TTATGTDB-2024, ND-168-2024`
- Matched chunks: `ND-168-2024::dieu_3::khoan_4::diem_b::0039, ND-168-2024::dieu_19::khoan_2::0412, LAW-TTATGTDB-2024::dieu_58::khoan_3::0361, ND-168-2024::dieu_18::khoan_5::diem_a::0395, ND-168-2024::dieu_18::khoan_8::diem_b::0407, ND-168-2024::dieu_18::khoan_7::diem_b::0400, LAW-TTATGTDB-2024::dieu_62::khoan_5::diem_c::0408, ND-168-2024::dieu_51::khoan_2::diem_c::0945, LAW-TTATGTDB-2024::dieu_57::khoan_8::diem_a::0353, ND-168-2024::dieu_50::khoan_2::diem_c::0934`

## gqv2_validation_gqv2_val_042_license_expired_or_withdrawn::enriched_text_lite::normalized

- Query: `Giấy phép lái xe hết hạn hoặc bị thu hồi còn hiệu lực không, và người lái xe tham gia giao thông có được dùng một trong các giấy phép đó chỉ vì vẫn còn điểm không?`
- Mode: `bm25`
- Failure types: `missing`
- Expected docs: `LAW-TTATGTDB-2024`
- Matched docs: `ND-168-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, ND-168-2024, ND-168-2024, ND-168-2024, ND-168-2024, ND-168-2024, ND-168-2024, ND-168-2024`
- Matched chunks: `ND-168-2024::dieu_3::khoan_4::diem_b::0039, LAW-TTATGTDB-2024::dieu_62::khoan_5::diem_c::0408, LAW-TTATGTDB-2024::dieu_58::khoan_3::0361, ND-168-2024::dieu_19::khoan_2::0412, ND-168-2024::dieu_18::khoan_5::diem_a::0395, ND-168-2024::dieu_51::khoan_2::diem_c::0945, ND-168-2024::dieu_18::khoan_8::diem_b::0407, ND-168-2024::dieu_18::khoan_7::diem_b::0400, ND-168-2024::dieu_3::khoan_4::diem_a::0038, ND-168-2024::dieu_50::khoan_2::diem_c::0934`

## gqv2_validation_gqv2_val_042_license_expired_or_withdrawn::enriched_text_lite::normalized_rerank

- Query: `Giấy phép lái xe hết hạn hoặc bị thu hồi còn hiệu lực không, và người lái xe tham gia giao thông có được dùng một trong các giấy phép đó chỉ vì vẫn còn điểm không?`
- Mode: `bm25`
- Failure types: `missing`
- Expected docs: `LAW-TTATGTDB-2024`
- Matched docs: `ND-168-2024, LAW-TTATGTDB-2024, LAW-TTATGTDB-2024, ND-168-2024, ND-168-2024, ND-168-2024, ND-168-2024, ND-168-2024, ND-168-2024, ND-168-2024`
- Matched chunks: `ND-168-2024::dieu_3::khoan_4::diem_b::0039, LAW-TTATGTDB-2024::dieu_62::khoan_5::diem_c::0408, LAW-TTATGTDB-2024::dieu_58::khoan_3::0361, ND-168-2024::dieu_19::khoan_2::0412, ND-168-2024::dieu_18::khoan_5::diem_a::0395, ND-168-2024::dieu_51::khoan_2::diem_c::0945, ND-168-2024::dieu_18::khoan_8::diem_b::0407, ND-168-2024::dieu_18::khoan_7::diem_b::0400, ND-168-2024::dieu_3::khoan_4::diem_a::0038, ND-168-2024::dieu_50::khoan_2::diem_c::0934`

## gqv2_validation_gqv2_val_042_license_expired_or_withdrawn::enriched_text_full::base

- Query: `Giấy phép lái xe hết hạn hoặc bị thu hồi còn hiệu lực không, và người lái xe tham gia giao thông có được dùng một trong các giấy phép đó chỉ vì vẫn còn điểm không?`
- Mode: `bm25`
- Failure types: `missing`
- Expected docs: `LAW-TTATGTDB-2024`
- Matched docs: `ND-168-2024, LAW-TTATGTDB-2024, ND-168-2024, ND-168-2024, LAW-TTATGTDB-2024, ND-168-2024, ND-168-2024, ND-168-2024, ND-168-2024, LAW-TTATGTDB-2024`
- Matched chunks: `ND-168-2024::dieu_3::khoan_4::diem_b::0039, LAW-TTATGTDB-2024::dieu_62::khoan_5::diem_c::0408, ND-168-2024::dieu_3::khoan_4::diem_a::0038, ND-168-2024::dieu_19::khoan_2::0412, LAW-TTATGTDB-2024::dieu_58::khoan_3::0361, ND-168-2024::dieu_51::khoan_2::diem_c::0945, ND-168-2024::dieu_18::khoan_5::diem_a::0395, ND-168-2024::dieu_18::khoan_8::diem_b::0407, ND-168-2024::dieu_18::khoan_7::diem_b::0400, LAW-TTATGTDB-2024::dieu_62::khoan_2::diem_b::0399`

## gqv2_validation_gqv2_val_042_license_expired_or_withdrawn::enriched_text_full::normalized

- Query: `Giấy phép lái xe hết hạn hoặc bị thu hồi còn hiệu lực không, và người lái xe tham gia giao thông có được dùng một trong các giấy phép đó chỉ vì vẫn còn điểm không?`
- Mode: `bm25`
- Failure types: `missing`
- Expected docs: `LAW-TTATGTDB-2024`
- Matched docs: `ND-168-2024, ND-168-2024, LAW-TTATGTDB-2024, ND-168-2024, LAW-TTATGTDB-2024, ND-168-2024, ND-168-2024, TT-13-2025-BCA, ND-168-2024, TT-47-2024-BGTVT`
- Matched chunks: `ND-168-2024::dieu_3::khoan_4::diem_b::0039, ND-168-2024::dieu_3::khoan_4::diem_a::0038, LAW-TTATGTDB-2024::dieu_62::khoan_5::diem_c::0408, ND-168-2024::dieu_51::khoan_2::diem_c::0945, LAW-TTATGTDB-2024::dieu_58::khoan_3::0361, ND-168-2024::dieu_19::khoan_2::0412, ND-168-2024::dieu_51::khoan_2::diem_a::0943, TT-13-2025-BCA::dieu_14::khoan_4::0242, ND-168-2024::dieu_51::khoan_3::diem_c::0948, TT-47-2024-BGTVT::dieu_35::khoan_2::0290`

## gqv2_validation_gqv2_val_042_license_expired_or_withdrawn::enriched_text_full::normalized_rerank

- Query: `Giấy phép lái xe hết hạn hoặc bị thu hồi còn hiệu lực không, và người lái xe tham gia giao thông có được dùng một trong các giấy phép đó chỉ vì vẫn còn điểm không?`
- Mode: `bm25`
- Failure types: `missing`
- Expected docs: `LAW-TTATGTDB-2024`
- Matched docs: `ND-168-2024, ND-168-2024, LAW-TTATGTDB-2024, ND-168-2024, LAW-TTATGTDB-2024, ND-168-2024, ND-168-2024, TT-13-2025-BCA, ND-168-2024, TT-47-2024-BGTVT`
- Matched chunks: `ND-168-2024::dieu_3::khoan_4::diem_b::0039, ND-168-2024::dieu_3::khoan_4::diem_a::0038, LAW-TTATGTDB-2024::dieu_62::khoan_5::diem_c::0408, ND-168-2024::dieu_51::khoan_2::diem_c::0945, LAW-TTATGTDB-2024::dieu_58::khoan_3::0361, ND-168-2024::dieu_19::khoan_2::0412, ND-168-2024::dieu_51::khoan_2::diem_a::0943, TT-13-2025-BCA::dieu_14::khoan_4::0242, ND-168-2024::dieu_51::khoan_3::diem_c::0948, TT-47-2024-BGTVT::dieu_35::khoan_2::0290`

## gqv2_validation_gqv2_val_043_repeal_and_road_transition::enriched_text_full::base

- Query: `Khi Luật Trật tự, an toàn giao thông đường bộ 2024 có hiệu lực, Luật Giao thông đường bộ 2008 và Nghị quyết 73/2022/QH15 hết hiệu lực với những ngoại lệ chuyển tiếp nào?`
- Mode: `bm25`
- Failure types: `missing`
- Expected docs: `LAW-TTATGTDB-2024`
- Matched docs: `LAW-TTATGTDB-2024, ND-241-2026, ND-168-2024, ND-168-2024, LAW-DUONGBO-2024, ND-241-2026, ND-168-2024, ND-168-2024, TT-105-2026-BCA, ND-241-2026`
- Matched chunks: `LAW-TTATGTDB-2024::dieu_4::khoan_3::0029, ND-241-2026::dieu_28::khoan_1::0204, ND-168-2024::dieu_51::khoan_3::diem_a::0946, ND-168-2024::dieu_32::khoan_8::diem_dd::0606, LAW-DUONGBO-2024::dieu_85::khoan_3::0751, ND-241-2026::dieu_28::khoan_2::0210, ND-168-2024::dieu_32::khoan_12::diem_a::0620, ND-168-2024::dieu_32::khoan_1::0634, TT-105-2026-BCA::dieu_6::khoan_2::0025, ND-241-2026::dieu_28::khoan_3::0206`

## gqv2_validation_gqv2_val_043_repeal_and_road_transition::enriched_text_full::normalized

- Query: `Khi Luật Trật tự, an toàn giao thông đường bộ 2024 có hiệu lực, Luật Giao thông đường bộ 2008 và Nghị quyết 73/2022/QH15 hết hiệu lực với những ngoại lệ chuyển tiếp nào?`
- Mode: `bm25`
- Failure types: `missing`
- Expected docs: `LAW-TTATGTDB-2024`
- Matched docs: `LAW-DUONGBO-2024, LAW-DUONGBO-2024, LAW-TTATGTDB-2024, ND-241-2026, ND-241-2026, ND-168-2024, ND-168-2024, LAW-TTATGTDB-2024, TT-105-2026-BCA, ND-168-2024`
- Matched chunks: `LAW-DUONGBO-2024::dieu_85::khoan_3::0751, LAW-DUONGBO-2024::dieu_84::khoan_4::0747, LAW-TTATGTDB-2024::dieu_89::khoan_7::0651, ND-241-2026::dieu_28::khoan_2::0210, ND-241-2026::dieu_28::khoan_1::0204, ND-168-2024::dieu_32::khoan_8::diem_dd::0606, ND-168-2024::dieu_32::khoan_12::diem_a::0620, LAW-TTATGTDB-2024::dieu_4::khoan_3::0029, TT-105-2026-BCA::dieu_6::khoan_2::0025, ND-168-2024::dieu_32::khoan_1::0634`

## gqv2_validation_gqv2_val_043_repeal_and_road_transition::enriched_text_full::normalized_rerank

- Query: `Khi Luật Trật tự, an toàn giao thông đường bộ 2024 có hiệu lực, Luật Giao thông đường bộ 2008 và Nghị quyết 73/2022/QH15 hết hiệu lực với những ngoại lệ chuyển tiếp nào?`
- Mode: `bm25`
- Failure types: `missing`
- Expected docs: `LAW-TTATGTDB-2024`
- Matched docs: `LAW-DUONGBO-2024, LAW-DUONGBO-2024, LAW-TTATGTDB-2024, ND-241-2026, ND-241-2026, ND-168-2024, ND-168-2024, LAW-TTATGTDB-2024, TT-105-2026-BCA, ND-168-2024`
- Matched chunks: `LAW-DUONGBO-2024::dieu_85::khoan_3::0751, LAW-DUONGBO-2024::dieu_84::khoan_4::0747, LAW-TTATGTDB-2024::dieu_89::khoan_7::0651, ND-241-2026::dieu_28::khoan_2::0210, ND-241-2026::dieu_28::khoan_1::0204, ND-168-2024::dieu_32::khoan_8::diem_dd::0606, ND-168-2024::dieu_32::khoan_12::diem_a::0620, LAW-TTATGTDB-2024::dieu_4::khoan_3::0029, TT-105-2026-BCA::dieu_6::khoan_2::0025, ND-168-2024::dieu_32::khoan_1::0634`

## gqv2_validation_gqv2_val_046_delayed_traffic_rule::text_only::base

- Query: `Tại ngày 01/06/2025, có thể viện dẫn khoản 3 Điều 10 Luật Trật tự, an toàn giao thông đường bộ 2024 như một quy định đã có hiệu lực hay chưa?`
- Mode: `bm25`
- Failure types: `missing`
- Expected docs: `LAW-TTATGTDB-2024`
- Matched docs: `TT-105-2026-BCA, ND-241-2026, ND-241-2026, TT-105-2026-BCA, ND-241-2026, LAW-TTATGTDB-2024, TT-105-2026-BCA, TT-47-2024-BGTVT, TT-47-2024-BGTVT, ND-241-2026`
- Matched chunks: `TT-105-2026-BCA::dieu_6::khoan_2::0025, ND-241-2026::dieu_3::0250, ND-241-2026::dieu_28::khoan_2::0210, TT-105-2026-BCA::dieu_6::khoan_4::0028, ND-241-2026::dieu_1::0211, LAW-TTATGTDB-2024::dieu_88::khoan_3::0620, TT-105-2026-BCA::section_or_paragraph::0001, TT-47-2024-BGTVT::dieu_35::khoan_1::diem_g::0271, TT-47-2024-BGTVT::dieu_35::khoan_1::diem_c::0267, ND-241-2026::dieu_2::khoan_2::0222`

## gqv2_validation_gqv2_val_046_delayed_traffic_rule::text_only::normalized

- Query: `Tại ngày 01/06/2025, có thể viện dẫn khoản 3 Điều 10 Luật Trật tự, an toàn giao thông đường bộ 2024 như một quy định đã có hiệu lực hay chưa?`
- Mode: `bm25`
- Failure types: `missing`
- Expected docs: `LAW-TTATGTDB-2024`
- Matched docs: `TT-105-2026-BCA, ND-241-2026, ND-241-2026, TT-47-2024-BGTVT, TT-47-2024-BGTVT, TT-47-2024-BGTVT, TT-105-2026-BCA, ND-241-2026, LAW-TTATGTDB-2024, TT-65-2024-BCA`
- Matched chunks: `TT-105-2026-BCA::dieu_6::khoan_2::0025, ND-241-2026::dieu_3::0250, ND-241-2026::dieu_28::khoan_2::0210, TT-47-2024-BGTVT::dieu_35::khoan_1::diem_c::0267, TT-47-2024-BGTVT::dieu_35::khoan_1::diem_g::0271, TT-47-2024-BGTVT::dieu_35::khoan_1::diem_h::0272, TT-105-2026-BCA::dieu_6::khoan_4::0028, ND-241-2026::dieu_1::0211, LAW-TTATGTDB-2024::dieu_88::khoan_3::0620, TT-65-2024-BCA::dieu_10::0049`

## gqv2_validation_gqv2_val_046_delayed_traffic_rule::text_only::normalized_rerank

- Query: `Tại ngày 01/06/2025, có thể viện dẫn khoản 3 Điều 10 Luật Trật tự, an toàn giao thông đường bộ 2024 như một quy định đã có hiệu lực hay chưa?`
- Mode: `bm25`
- Failure types: `missing`
- Expected docs: `LAW-TTATGTDB-2024`
- Matched docs: `TT-105-2026-BCA, ND-241-2026, ND-241-2026, TT-47-2024-BGTVT, TT-47-2024-BGTVT, TT-47-2024-BGTVT, TT-105-2026-BCA, ND-241-2026, TT-65-2024-BCA, LAW-TTATGTDB-2024`
- Matched chunks: `TT-105-2026-BCA::dieu_6::khoan_2::0025, ND-241-2026::dieu_3::0250, ND-241-2026::dieu_28::khoan_2::0210, TT-47-2024-BGTVT::dieu_35::khoan_1::diem_c::0267, TT-47-2024-BGTVT::dieu_35::khoan_1::diem_g::0271, TT-47-2024-BGTVT::dieu_35::khoan_1::diem_h::0272, TT-105-2026-BCA::dieu_6::khoan_4::0028, ND-241-2026::dieu_1::0211, TT-65-2024-BCA::dieu_10::0049, LAW-TTATGTDB-2024::dieu_88::khoan_3::0620`

## gqv2_validation_gqv2_val_046_delayed_traffic_rule::enriched_text_lite::base

- Query: `Tại ngày 01/06/2025, có thể viện dẫn khoản 3 Điều 10 Luật Trật tự, an toàn giao thông đường bộ 2024 như một quy định đã có hiệu lực hay chưa?`
- Mode: `bm25`
- Failure types: `missing`
- Expected docs: `LAW-TTATGTDB-2024`
- Matched docs: `ND-241-2026, ND-241-2026, ND-241-2026, ND-241-2026, ND-241-2026, TT-13-2025-BCA, ND-241-2026, TT-105-2026-BCA, TT-13-2025-BCA, ND-241-2026`
- Matched chunks: `ND-241-2026::dieu_1::0211, ND-241-2026::dieu_2::khoan_4::0227, ND-241-2026::dieu_28::khoan_2::0210, ND-241-2026::dieu_28::khoan_4::diem_b::0208, ND-241-2026::dieu_3::khoan_2::diem_d::0255, TT-13-2025-BCA::dieu_5::khoan_2::0040, ND-241-2026::dieu_2::khoan_2::0222, TT-105-2026-BCA::dieu_6::khoan_2::0025, TT-13-2025-BCA::dieu_5::khoan_1::diem_c::0052, ND-241-2026::dieu_2::khoan_2::diem_e::0233`

## gqv2_validation_gqv2_val_046_delayed_traffic_rule::enriched_text_lite::normalized

- Query: `Tại ngày 01/06/2025, có thể viện dẫn khoản 3 Điều 10 Luật Trật tự, an toàn giao thông đường bộ 2024 như một quy định đã có hiệu lực hay chưa?`
- Mode: `bm25`
- Failure types: `missing`
- Expected docs: `LAW-TTATGTDB-2024`
- Matched docs: `ND-241-2026, ND-241-2026, ND-241-2026, TT-47-2024-BGTVT, TT-105-2026-BCA, ND-241-2026, TT-13-2025-BCA, TT-47-2024-BGTVT, ND-241-2026, ND-241-2026`
- Matched chunks: `ND-241-2026::dieu_1::0211, ND-241-2026::dieu_2::khoan_4::0227, ND-241-2026::dieu_28::khoan_2::0210, TT-47-2024-BGTVT::dieu_35::khoan_1::diem_c::0267, TT-105-2026-BCA::dieu_6::khoan_2::0025, ND-241-2026::dieu_3::khoan_2::diem_d::0255, TT-13-2025-BCA::dieu_5::khoan_2::0040, TT-47-2024-BGTVT::dieu_35::khoan_1::diem_g::0271, ND-241-2026::dieu_2::khoan_2::0222, ND-241-2026::dieu_28::khoan_4::diem_b::0208`

## gqv2_validation_gqv2_val_046_delayed_traffic_rule::enriched_text_lite::normalized_rerank

- Query: `Tại ngày 01/06/2025, có thể viện dẫn khoản 3 Điều 10 Luật Trật tự, an toàn giao thông đường bộ 2024 như một quy định đã có hiệu lực hay chưa?`
- Mode: `bm25`
- Failure types: `missing`
- Expected docs: `LAW-TTATGTDB-2024`
- Matched docs: `ND-241-2026, ND-241-2026, ND-241-2026, TT-47-2024-BGTVT, TT-105-2026-BCA, ND-241-2026, TT-13-2025-BCA, TT-47-2024-BGTVT, ND-241-2026, ND-241-2026`
- Matched chunks: `ND-241-2026::dieu_1::0211, ND-241-2026::dieu_2::khoan_4::0227, ND-241-2026::dieu_28::khoan_2::0210, TT-47-2024-BGTVT::dieu_35::khoan_1::diem_c::0267, TT-105-2026-BCA::dieu_6::khoan_2::0025, ND-241-2026::dieu_3::khoan_2::diem_d::0255, TT-13-2025-BCA::dieu_5::khoan_2::0040, TT-47-2024-BGTVT::dieu_35::khoan_1::diem_g::0271, ND-241-2026::dieu_2::khoan_2::0222, ND-241-2026::dieu_28::khoan_4::diem_b::0208`

## gqv2_validation_gqv2_val_046_delayed_traffic_rule::enriched_text_full::base

- Query: `Tại ngày 01/06/2025, có thể viện dẫn khoản 3 Điều 10 Luật Trật tự, an toàn giao thông đường bộ 2024 như một quy định đã có hiệu lực hay chưa?`
- Mode: `bm25`
- Failure types: `missing`
- Expected docs: `LAW-TTATGTDB-2024`
- Matched docs: `ND-241-2026, ND-241-2026, ND-241-2026, ND-241-2026, ND-168-2024, ND-241-2026, ND-168-2024, ND-241-2026, ND-241-2026, ND-241-2026`
- Matched chunks: `ND-241-2026::dieu_2::khoan_4::0227, ND-241-2026::dieu_1::0211, ND-241-2026::dieu_28::khoan_4::diem_b::0208, ND-241-2026::dieu_28::khoan_2::0210, ND-168-2024::dieu_26::khoan_4::diem_b::0520, ND-241-2026::dieu_3::khoan_2::diem_d::0255, ND-168-2024::dieu_52::khoan_1::0950, ND-241-2026::dieu_2::khoan_2::diem_e::0233, ND-241-2026::dieu_2::khoan_4::0237, ND-241-2026::dieu_25::0183`

## gqv2_validation_gqv2_val_046_delayed_traffic_rule::enriched_text_full::normalized

- Query: `Tại ngày 01/06/2025, có thể viện dẫn khoản 3 Điều 10 Luật Trật tự, an toàn giao thông đường bộ 2024 như một quy định đã có hiệu lực hay chưa?`
- Mode: `bm25`
- Failure types: `missing`
- Expected docs: `LAW-TTATGTDB-2024`
- Matched docs: `ND-241-2026, ND-241-2026, ND-241-2026, ND-241-2026, ND-241-2026, ND-241-2026, ND-168-2024, ND-241-2026, ND-241-2026, ND-241-2026`
- Matched chunks: `ND-241-2026::dieu_2::khoan_4::0227, ND-241-2026::dieu_1::0211, ND-241-2026::dieu_28::khoan_4::diem_b::0208, ND-241-2026::dieu_28::khoan_2::0210, ND-241-2026::dieu_3::khoan_2::diem_d::0255, ND-241-2026::dieu_2::khoan_2::diem_e::0233, ND-168-2024::dieu_26::khoan_4::diem_b::0520, ND-241-2026::dieu_2::khoan_4::0237, ND-241-2026::dieu_2::khoan_2::0222, ND-241-2026::dieu_25::0183`

## gqv2_validation_gqv2_val_046_delayed_traffic_rule::enriched_text_full::normalized_rerank

- Query: `Tại ngày 01/06/2025, có thể viện dẫn khoản 3 Điều 10 Luật Trật tự, an toàn giao thông đường bộ 2024 như một quy định đã có hiệu lực hay chưa?`
- Mode: `bm25`
- Failure types: `missing`
- Expected docs: `LAW-TTATGTDB-2024`
- Matched docs: `ND-241-2026, ND-241-2026, ND-241-2026, ND-241-2026, ND-241-2026, ND-241-2026, ND-168-2024, ND-241-2026, ND-241-2026, ND-241-2026`
- Matched chunks: `ND-241-2026::dieu_2::khoan_4::0227, ND-241-2026::dieu_1::0211, ND-241-2026::dieu_28::khoan_4::diem_b::0208, ND-241-2026::dieu_28::khoan_2::0210, ND-241-2026::dieu_3::khoan_2::diem_d::0255, ND-241-2026::dieu_2::khoan_2::diem_e::0233, ND-168-2024::dieu_26::khoan_4::diem_b::0520, ND-241-2026::dieu_2::khoan_4::0237, ND-241-2026::dieu_2::khoan_2::0222, ND-241-2026::dieu_25::0183`
