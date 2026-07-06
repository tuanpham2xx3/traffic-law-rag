# Corpus v1 retrieval evaluation summary

| Metric | Value |
|---|---:|
| Cases | 261 |
| Passed | 218 |
| Overall accuracy | 0.835 |
| Location accuracy | 1.000 |
| BM25 Recall@10 | 0.835 |
| BM25 MRR@10 | 0.637 |
| Empty result rate | 0.000 |

## Metrics by tag

| Tag | Cases | Passed | Accuracy |
|---|---:|---:|---:|
| `driver_license` | 12 | 9 | 0.750 |
| `gold_v2_dev` | 201 | 170 | 0.846 |
| `gold_v2_validation` | 60 | 48 | 0.800 |
| `inspection` | 21 | 21 | 1.000 |
| `license_points_recovery` | 33 | 30 | 0.909 |
| `multi_hop` | 75 | 60 | 0.800 |
| `road_infrastructure` | 24 | 20 | 0.833 |
| `sanctions` | 24 | 24 | 1.000 |
| `single_hop` | 150 | 130 | 0.867 |
| `temporal` | 36 | 28 | 0.778 |
| `traffic_rules` | 24 | 15 | 0.625 |
| `validity_action_required` | 15 | 12 | 0.800 |
| `validity_effective_date` | 15 | 6 | 0.400 |
| `validity_license` | 15 | 9 | 0.600 |
| `validity_repeal` | 15 | 12 | 0.800 |
| `validity_replacement` | 15 | 15 | 1.000 |
| `validity_transition` | 21 | 21 | 1.000 |
| `vehicle_registration` | 27 | 24 | 0.889 |

## Metrics by family

| Family | Cases | Passed | R@1 | R@5 | R@10 | MRR@10 |
|---|---:|---:|---:|---:|---:|---:|
| `natural_scenario_lookup` | 159 | 140 | 0.528 | 0.811 | 0.881 | 0.643 |
| `validity_lookup` | 102 | 78 | 0.529 | 0.755 | 0.794 | 0.628 |

## BM25 text modes

| Mode | Cases | Passed | R@1 | R@5 | R@10 |
|---|---:|---:|---:|---:|---:|
| `enriched_text_full` | 87 | 71 | 0.471 | 0.770 | 0.828 |
| `enriched_text_lite` | 87 | 73 | 0.529 | 0.805 | 0.851 |
| `text_only` | 87 | 74 | 0.586 | 0.793 | 0.862 |
