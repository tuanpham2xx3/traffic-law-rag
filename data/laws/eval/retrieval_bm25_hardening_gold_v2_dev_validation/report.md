# Corpus v1 retrieval evaluation summary

| Metric | Value |
|---|---:|
| Cases | 918 |
| Passed | 799 |
| Overall accuracy | 0.870 |
| Location accuracy | 1.000 |
| BM25 Recall@10 | 0.848 |
| BM25 MRR@10 | 0.643 |
| Empty result rate | 0.000 |

## Metrics by tag

| Tag | Cases | Passed | Accuracy |
|---|---:|---:|---:|
| `driver_license` | 42 | 33 | 0.786 |
| `exact_citation` | 135 | 135 | 1.000 |
| `gold_v2_dev` | 697 | 602 | 0.864 |
| `gold_v2_validation` | 221 | 197 | 0.891 |
| `inspection` | 75 | 71 | 0.947 |
| `license_points_recovery` | 123 | 114 | 0.927 |
| `multi_hop` | 279 | 245 | 0.878 |
| `road_infrastructure` | 84 | 73 | 0.869 |
| `sanctions` | 82 | 82 | 1.000 |
| `single_hop` | 515 | 450 | 0.874 |
| `temporal` | 124 | 104 | 0.839 |
| `traffic_rules` | 82 | 56 | 0.683 |
| `validity_action_required` | 52 | 52 | 1.000 |
| `validity_effective_date` | 51 | 30 | 0.588 |
| `validity_license` | 53 | 35 | 0.660 |
| `validity_repeal` | 54 | 48 | 0.889 |
| `validity_replacement` | 51 | 51 | 1.000 |
| `validity_transition` | 73 | 73 | 1.000 |
| `vehicle_registration` | 96 | 81 | 0.844 |

## Metrics by family

| Family | Cases | Passed | R@1 | R@5 | R@10 | MRR@10 |
|---|---:|---:|---:|---:|---:|---:|
| `exact_citation_lookup` | 135 | 135 | 1.000 | 1.000 | 1.000 | 1.000 |
| `natural_scenario_lookup` | 477 | 411 | 0.532 | 0.769 | 0.862 | 0.639 |
| `validity_lookup` | 306 | 253 | 0.549 | 0.781 | 0.827 | 0.651 |

## BM25 text modes

| Mode | Cases | Passed | R@1 | R@5 | R@10 |
|---|---:|---:|---:|---:|---:|
| `enriched_text_full` | 261 | 214 | 0.479 | 0.743 | 0.820 |
| `enriched_text_lite` | 261 | 222 | 0.559 | 0.789 | 0.851 |
| `text_only` | 261 | 228 | 0.579 | 0.789 | 0.874 |

## BM25 query strategies

| Strategy | Cases | Passed | R@1 | R@5 | R@10 |
|---|---:|---:|---:|---:|---:|
| `base` | 261 | 221 | 0.529 | 0.789 | 0.847 |
| `normalized` | 261 | 218 | 0.533 | 0.751 | 0.835 |
| `normalized_rerank` | 261 | 225 | 0.556 | 0.782 | 0.862 |

## BM25 mode x strategy

| Combo | Cases | Passed | R@10 |
|---|---:|---:|---:|
| `enriched_text_full::base` | 87 | 72 | 0.828 |
| `enriched_text_full::normalized` | 87 | 70 | 0.805 |
| `enriched_text_full::normalized_rerank` | 87 | 72 | 0.828 |
| `enriched_text_lite::base` | 87 | 74 | 0.851 |
| `enriched_text_lite::normalized` | 87 | 73 | 0.839 |
| `enriched_text_lite::normalized_rerank` | 87 | 75 | 0.862 |
| `text_only::base` | 87 | 75 | 0.862 |
| `text_only::normalized` | 87 | 75 | 0.862 |
| `text_only::normalized_rerank` | 87 | 78 | 0.897 |
