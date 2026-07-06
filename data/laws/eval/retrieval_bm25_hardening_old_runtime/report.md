# Corpus v1 retrieval evaluation summary

| Metric | Value |
|---|---:|
| Cases | 918 |
| Passed | 823 |
| Overall accuracy | 0.897 |
| Location accuracy | 1.000 |
| BM25 Recall@10 | 0.879 |
| BM25 MRR@10 | 0.680 |
| Empty result rate | 0.000 |

## Metrics by tag

| Tag | Cases | Passed | Accuracy |
|---|---:|---:|---:|
| `driver_license` | 42 | 33 | 0.786 |
| `exact_citation` | 135 | 135 | 1.000 |
| `gold_v2_dev` | 697 | 613 | 0.879 |
| `gold_v2_validation` | 221 | 210 | 0.950 |
| `inspection` | 75 | 71 | 0.947 |
| `license_points_recovery` | 123 | 114 | 0.927 |
| `multi_hop` | 279 | 252 | 0.903 |
| `road_infrastructure` | 84 | 71 | 0.845 |
| `sanctions` | 82 | 82 | 1.000 |
| `single_hop` | 515 | 452 | 0.878 |
| `temporal` | 124 | 119 | 0.960 |
| `traffic_rules` | 82 | 62 | 0.756 |
| `validity_action_required` | 52 | 52 | 1.000 |
| `validity_effective_date` | 51 | 46 | 0.902 |
| `validity_license` | 53 | 35 | 0.660 |
| `validity_repeal` | 54 | 54 | 1.000 |
| `validity_replacement` | 51 | 51 | 1.000 |
| `validity_transition` | 73 | 73 | 1.000 |
| `vehicle_registration` | 96 | 79 | 0.823 |

## Metrics by family

| Family | Cases | Passed | R@1 | R@5 | R@10 | MRR@10 |
|---|---:|---:|---:|---:|---:|---:|
| `exact_citation_lookup` | 135 | 135 | 1.000 | 1.000 | 1.000 | 1.000 |
| `natural_scenario_lookup` | 477 | 407 | 0.543 | 0.771 | 0.853 | 0.647 |
| `validity_lookup` | 306 | 281 | 0.627 | 0.863 | 0.918 | 0.733 |

## BM25 text modes

| Mode | Cases | Passed | R@1 | R@5 | R@10 |
|---|---:|---:|---:|---:|---:|
| `enriched_text_full` | 261 | 227 | 0.567 | 0.789 | 0.870 |
| `enriched_text_lite` | 261 | 227 | 0.575 | 0.805 | 0.870 |
| `text_only` | 261 | 234 | 0.586 | 0.828 | 0.897 |

## BM25 query strategies

| Strategy | Cases | Passed | R@1 | R@5 | R@10 |
|---|---:|---:|---:|---:|---:|
| `base` | 261 | 229 | 0.567 | 0.808 | 0.877 |
| `normalized` | 261 | 228 | 0.571 | 0.797 | 0.874 |
| `normalized_rerank` | 261 | 231 | 0.590 | 0.816 | 0.885 |

## BM25 mode x strategy

| Combo | Cases | Passed | R@10 |
|---|---:|---:|---:|
| `enriched_text_full::base` | 87 | 75 | 0.862 |
| `enriched_text_full::normalized` | 87 | 75 | 0.862 |
| `enriched_text_full::normalized_rerank` | 87 | 77 | 0.885 |
| `enriched_text_lite::base` | 87 | 76 | 0.874 |
| `enriched_text_lite::normalized` | 87 | 75 | 0.862 |
| `enriched_text_lite::normalized_rerank` | 87 | 76 | 0.874 |
| `text_only::base` | 87 | 78 | 0.897 |
| `text_only::normalized` | 87 | 78 | 0.897 |
| `text_only::normalized_rerank` | 87 | 78 | 0.897 |
