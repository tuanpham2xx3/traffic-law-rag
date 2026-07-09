# RF10 Retrieval-Only Benchmark Summary

Decision: `rf10_retrieval_only_benchmark_complete`
Mode: `retrieval-only`
Answer generation enabled: `False`
Gemini model lock: `gemini-3.1-flash-lite`
Cases: `334`
Top-k: `10`
Best variant: `B_parser_only_router_guard`
Graphiti rebuild attempted: `False`

## Overall

| Variant | Hit@K | MRR | Doc Hit | Exact Citation | Location Token | Fallback | Avg ms | P95 ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `A_no_parser_no_framework` | 0.919 | 0.447 | 0.991 | 0.919 | 0.991 | 0.000 | 37.697 | 82.075 |
| `B_parser_only_router_guard` | 0.940 | 0.487 | 0.991 | 0.940 | 0.997 | 0.000 | 25.955 | 78.817 |
| `C_parser_framework` | 0.934 | 0.479 | 0.994 | 0.934 | 0.988 | 0.593 | 22.739 | 68.470 |
| `D_parser_framework_graphiti_frozen` | 0.934 | 0.479 | 0.994 | 0.934 | 0.988 | 0.593 | 23.284 | 73.587 |

## Query Groups

### A_no_parser_no_framework

| Query group | Cases | Hit@K | MRR | Doc Hit |
|---|---:|---:|---:|---:|
| `ambiguous` | 8 | 1.000 | 0.000 | 1.000 |
| `exact_guard` | 148 | 0.959 | 0.634 | 1.000 |
| `exception` | 6 | 0.833 | 0.000 | 1.000 |
| `low_confidence` | 2 | 1.000 | 0.000 | 1.000 |
| `multi_issue` | 24 | 1.000 | 0.083 | 1.000 |
| `natural_scenario` | 96 | 0.885 | 0.387 | 1.000 |
| `scenario_validity` | 22 | 0.909 | 0.511 | 1.000 |
| `validity_guard` | 28 | 0.750 | 0.185 | 0.893 |

### B_parser_only_router_guard

| Query group | Cases | Hit@K | MRR | Doc Hit |
|---|---:|---:|---:|---:|
| `ambiguous` | 8 | 1.000 | 0.000 | 1.000 |
| `exact_guard` | 148 | 0.959 | 0.677 | 1.000 |
| `exception` | 6 | 1.000 | 0.167 | 1.000 |
| `low_confidence` | 2 | 1.000 | 0.000 | 1.000 |
| `multi_issue` | 24 | 1.000 | 0.083 | 1.000 |
| `natural_scenario` | 96 | 0.906 | 0.426 | 0.990 |
| `scenario_validity` | 22 | 0.864 | 0.443 | 0.909 |
| `validity_guard` | 28 | 0.929 | 0.314 | 1.000 |

### C_parser_framework

| Query group | Cases | Hit@K | MRR | Doc Hit |
|---|---:|---:|---:|---:|
| `ambiguous` | 8 | 1.000 | 0.000 | 1.000 |
| `exact_guard` | 148 | 0.959 | 0.677 | 1.000 |
| `exception` | 6 | 1.000 | 0.083 | 1.000 |
| `low_confidence` | 2 | 1.000 | 0.000 | 1.000 |
| `multi_issue` | 24 | 1.000 | 0.083 | 1.000 |
| `natural_scenario` | 96 | 0.896 | 0.397 | 0.979 |
| `scenario_validity` | 22 | 0.909 | 0.489 | 1.000 |
| `validity_guard` | 28 | 0.857 | 0.298 | 1.000 |

### D_parser_framework_graphiti_frozen

| Query group | Cases | Hit@K | MRR | Doc Hit |
|---|---:|---:|---:|---:|
| `ambiguous` | 8 | 1.000 | 0.000 | 1.000 |
| `exact_guard` | 148 | 0.959 | 0.677 | 1.000 |
| `exception` | 6 | 1.000 | 0.083 | 1.000 |
| `low_confidence` | 2 | 1.000 | 0.000 | 1.000 |
| `multi_issue` | 24 | 1.000 | 0.083 | 1.000 |
| `natural_scenario` | 96 | 0.896 | 0.397 | 0.979 |
| `scenario_validity` | 22 | 0.909 | 0.489 | 1.000 |
| `validity_guard` | 28 | 0.857 | 0.298 | 1.000 |

## Excluded Stale Gold Cases

Excluded cases: `4` of `338`.
These cases were not evaluated because their expected citations are not present in the frozen corpus.

- `framework_scenario_answer_gold_v1::rf1_exact_citation_bypass_fixture`: `ND-168-2024::dieu_32::khoan_1::diem_b::0583`
- `framework_scenario_answer_gold_v1::rf1_multi_issue_different_type_fixture`: `ND-168-2024::dieu_7::khoan_2::diem_l::0155`
- `framework_scenario_answer_gold_v1::rf1_validity_doc_only_bypass_fixture`: `ND-168-2024::validity::0001`
- `framework_scenario_answer_gold_v1::rf1_mixed_exact_citation_plus_scenario_fixture`: `ND-168-2024::dieu_32::khoan_1::diem_b::0583`
