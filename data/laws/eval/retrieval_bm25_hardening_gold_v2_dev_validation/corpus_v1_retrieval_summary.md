# Corpus v1 retrieval evaluation summary

| Metric | Value |
|---|---:|
| Cases | 918 |
| Passed | 786 |
| Overall accuracy | 0.856 |
| Location accuracy | 1.000 |
| BM25 Recall@10 | 0.831 |
| BM25 MRR@10 | 0.637 |
| Empty result rate | 0.000 |

## Metrics by tag

| Tag | Cases | Passed | Accuracy |
|---|---:|---:|---:|
| `driver_license` | 42 | 33 | 0.786 |
| `exact_citation` | 135 | 135 | 1.000 |
| `gold_v2_dev` | 697 | 599 | 0.859 |
| `gold_v2_validation` | 221 | 187 | 0.846 |
| `inspection` | 75 | 71 | 0.947 |
| `license_points_recovery` | 123 | 114 | 0.927 |
| `multi_hop` | 279 | 236 | 0.846 |
| `road_infrastructure` | 84 | 73 | 0.869 |
| `sanctions` | 82 | 82 | 1.000 |
| `single_hop` | 515 | 448 | 0.870 |
| `temporal` | 124 | 102 | 0.823 |
| `traffic_rules` | 82 | 55 | 0.671 |
| `validity_action_required` | 52 | 45 | 0.865 |
| `validity_effective_date` | 51 | 28 | 0.549 |
| `validity_license` | 53 | 35 | 0.660 |
| `validity_repeal` | 54 | 45 | 0.833 |
| `validity_replacement` | 51 | 51 | 1.000 |
| `validity_transition` | 73 | 73 | 1.000 |
| `vehicle_registration` | 96 | 81 | 0.844 |

## Metrics by family

| Family | Cases | Passed | R@1 | R@5 | R@10 | MRR@10 |
|---|---:|---:|---:|---:|---:|---:|
| `exact_citation_lookup` | 135 | 135 | 1.000 | 1.000 | 1.000 | 1.000 |
| `natural_scenario_lookup` | 477 | 411 | 0.532 | 0.767 | 0.862 | 0.638 |
| `validity_lookup` | 306 | 240 | 0.533 | 0.768 | 0.807 | 0.635 |

## BM25 text modes

| Mode | Cases | Passed | R@1 | R@5 | R@10 |
|---|---:|---:|---:|---:|---:|
| `enriched_text_full` | 261 | 211 | 0.479 | 0.739 | 0.812 |
| `enriched_text_lite` | 261 | 218 | 0.548 | 0.785 | 0.847 |
| `text_only` | 261 | 222 | 0.571 | 0.778 | 0.862 |

## BM25 query strategies

| Strategy | Cases | Passed | R@1 | R@5 | R@10 |
|---|---:|---:|---:|---:|---:|
| `base` | 261 | 218 | 0.529 | 0.789 | 0.847 |
| `normalized` | 261 | 216 | 0.533 | 0.751 | 0.835 |
| `normalized_rerank` | 261 | 217 | 0.536 | 0.762 | 0.839 |

## BM25 mode x strategy

| Combo | Cases | Passed | R@10 |
|---|---:|---:|---:|
| `enriched_text_full::base` | 87 | 71 | 0.828 |
| `enriched_text_full::normalized` | 87 | 70 | 0.805 |
| `enriched_text_full::normalized_rerank` | 87 | 70 | 0.805 |
| `enriched_text_lite::base` | 87 | 73 | 0.851 |
| `enriched_text_lite::normalized` | 87 | 72 | 0.839 |
| `enriched_text_lite::normalized_rerank` | 87 | 73 | 0.851 |
| `text_only::base` | 87 | 74 | 0.862 |
| `text_only::normalized` | 87 | 74 | 0.862 |
| `text_only::normalized_rerank` | 87 | 74 | 0.862 |
