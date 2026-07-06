# Corpus v1 retrieval evaluation summary

| Metric | Value |
|---|---:|
| Cases | 17 |
| Passed | 14 |
| Overall accuracy | 0.824 |
| Location accuracy | 1.000 |
| BM25 Recall@10 | 0.800 |
| BM25 MRR@10 | 0.558 |
| Empty result rate | 0.000 |

## Metrics by tag

| Tag | Cases | Passed | Accuracy |
|---|---:|---:|---:|
| `amendment_mapping` | 6 | 5 | 0.833 |
| `exact_citation` | 2 | 2 | 1.000 |
| `natural_scenario` | 3 | 2 | 0.667 |
| `p0` | 14 | 12 | 0.857 |
| `p1` | 3 | 2 | 0.667 |
| `special_case` | 4 | 3 | 0.750 |
| `validity` | 6 | 5 | 0.833 |

## Metrics by family

| Family | Cases | Passed | R@1 | R@5 | R@10 | MRR@10 |
|---|---:|---:|---:|---:|---:|---:|
| `amendment_mapping_lookup` | 6 | 5 | 0.333 | 0.833 | 0.833 | 0.506 |
| `exact_citation_lookup` | 2 | 2 | 1.000 | 1.000 | 1.000 | 1.000 |
| `natural_scenario_lookup` | 3 | 2 | 0.333 | 0.667 | 0.667 | 0.500 |
| `validity_lookup` | 6 | 5 | 0.500 | 0.833 | 0.833 | 0.639 |

## BM25 text modes

| Mode | Cases | Passed | R@1 | R@5 | R@10 |
|---|---:|---:|---:|---:|---:|
| `enriched_text_full` | 5 | 5 | 0.800 | 1.000 | 1.000 |
| `enriched_text_lite` | 5 | 4 | 0.200 | 0.800 | 0.800 |
| `text_only` | 5 | 3 | 0.200 | 0.600 | 0.600 |
