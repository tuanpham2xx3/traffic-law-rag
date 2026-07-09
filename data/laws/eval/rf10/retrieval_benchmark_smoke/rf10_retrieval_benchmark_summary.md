# RF10 Retrieval-Only Benchmark Summary

Decision: `rf10_retrieval_only_benchmark_complete`
Mode: `retrieval-only`
Answer generation enabled: `False`
Gemini model lock: `gemini-3.1-flash-lite`
Cases: `338`
Top-k: `10`
Best variant: `A_no_parser_no_framework`
Graphiti rebuild attempted: `False`

## Overall

| Variant | Hit@K | MRR | Doc Hit | Exact Citation | Location Token | Fallback | Avg ms | P95 ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `A_no_parser_no_framework` | 0.843 | 0.396 | 0.991 | 0.843 | 0.991 | 0.000 | 37.710 | 80.605 |

## Query Groups

### A_no_parser_no_framework

| Query group | Cases | Hit@K | MRR | Doc Hit |
|---|---:|---:|---:|---:|
| `ambiguous` | 8 | 1.000 | 0.000 | 1.000 |
| `exact_guard` | 150 | 0.840 | 0.556 | 1.000 |
| `exception` | 6 | 0.833 | 0.000 | 1.000 |
| `low_confidence` | 2 | 1.000 | 0.000 | 1.000 |
| `multi_issue` | 25 | 0.920 | 0.040 | 1.000 |
| `natural_scenario` | 96 | 0.854 | 0.356 | 1.000 |
| `scenario_validity` | 22 | 0.864 | 0.466 | 1.000 |
| `validity_guard` | 29 | 0.690 | 0.167 | 0.897 |

## Missing Expected Citations In Corpus

- `ND-168-2024::dieu_32::khoan_1::diem_b::0583`
- `ND-168-2024::dieu_50::khoan_2::diem_d::0935`
- `ND-168-2024::dieu_50::khoan_2::diem_dd::0936`
- `ND-168-2024::dieu_51::khoan_3::diem_a::0946`
- `ND-168-2024::dieu_53::khoan_2::0982`
- `ND-168-2024::dieu_7::khoan_2::diem_l::0155`
- `ND-168-2024::dieu_7::khoan_3::diem_a::0149`
- `ND-168-2024::dieu_7::khoan_4::diem_c::0158`
- `ND-168-2024::validity::0001`
- `TT-79-2024-BCA::dieu_14::khoan_2::diem_b::0099`
- `TT-79-2024-BCA::dieu_17::khoan_1::diem_a::0118`
- `TT-79-2024-BCA::dieu_38::khoan_1::0319`
- `TT-79-2024-BCA::dieu_38::khoan_2::diem_a::0320`
- `TT-79-2024-BCA::dieu_38::khoan_2::diem_b::0321`
- `TT-79-2024-BCA::dieu_39::khoan_7::0329`
- `TT-79-2024-BCA::dieu_6::khoan_2::0042`
- `TT-79-2024-BCA::dieu_6::khoan_3::0043`
- `TT-79-2024-BCA::dieu_6::khoan_4::0044`
- `TT-79-2024-BCA::dieu_6::khoan_5::diem_b::0046`
- `TT-79-2024-BCA::dieu_7::khoan_1::diem_b::0052`
- `TT-79-2024-BCA::dieu_7::khoan_2::diem_c::0055`
