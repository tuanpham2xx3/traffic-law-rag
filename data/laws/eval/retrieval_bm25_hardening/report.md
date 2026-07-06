# Corpus v1 retrieval evaluation summary

| Metric | Value |
|---|---:|
| Cases | 47 |
| Passed | 40 |
| Overall accuracy | 0.851 |
| Location accuracy | 1.000 |
| BM25 Recall@10 | 0.844 |
| BM25 MRR@10 | 0.594 |
| Empty result rate | 0.000 |

## Metrics by tag

| Tag | Cases | Passed | Accuracy |
|---|---:|---:|---:|
| `amendment_mapping` | 18 | 16 | 0.889 |
| `exact_citation` | 2 | 2 | 1.000 |
| `natural_scenario` | 9 | 6 | 0.667 |
| `p0` | 38 | 34 | 0.895 |
| `p1` | 9 | 6 | 0.667 |
| `special_case` | 10 | 8 | 0.800 |
| `validity` | 18 | 16 | 0.889 |

## Metrics by family

| Family | Cases | Passed | R@1 | R@5 | R@10 | MRR@10 |
|---|---:|---:|---:|---:|---:|---:|
| `amendment_mapping_lookup` | 18 | 16 | 0.333 | 0.833 | 0.889 | 0.515 |
| `exact_citation_lookup` | 2 | 2 | 1.000 | 1.000 | 1.000 | 1.000 |
| `natural_scenario_lookup` | 9 | 6 | 0.556 | 0.667 | 0.667 | 0.611 |
| `validity_lookup` | 18 | 16 | 0.556 | 0.833 | 0.889 | 0.665 |

## BM25 text modes

| Mode | Cases | Passed | R@1 | R@5 | R@10 |
|---|---:|---:|---:|---:|---:|
| `enriched_text_full` | 15 | 15 | 0.933 | 1.000 | 1.000 |
| `enriched_text_lite` | 15 | 11 | 0.200 | 0.733 | 0.733 |
| `text_only` | 15 | 12 | 0.267 | 0.667 | 0.800 |

## BM25 query strategies

| Strategy | Cases | Passed | R@1 | R@5 | R@10 |
|---|---:|---:|---:|---:|---:|
| `base` | 15 | 12 | 0.400 | 0.800 | 0.800 |
| `normalized` | 15 | 12 | 0.467 | 0.733 | 0.800 |
| `normalized_rerank` | 15 | 14 | 0.533 | 0.867 | 0.933 |

## BM25 mode x strategy

| Combo | Cases | Passed | R@10 |
|---|---:|---:|---:|
| `enriched_text_full::base` | 5 | 5 | 1.000 |
| `enriched_text_full::normalized` | 5 | 5 | 1.000 |
| `enriched_text_full::normalized_rerank` | 5 | 5 | 1.000 |
| `enriched_text_lite::base` | 5 | 4 | 0.800 |
| `enriched_text_lite::normalized` | 5 | 3 | 0.600 |
| `enriched_text_lite::normalized_rerank` | 5 | 4 | 0.800 |
| `text_only::base` | 5 | 3 | 0.600 |
| `text_only::normalized` | 5 | 4 | 0.800 |
| `text_only::normalized_rerank` | 5 | 5 | 1.000 |
