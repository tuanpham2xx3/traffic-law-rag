# Gold v2 answer evaluation summary

- Gold cases: `90`
- Evaluated cases: `90`
- Missing responses: `0`

## Overall

| Metric | Value |
|---|---:|
| Required fact recall | 0.725 |
| Forbidden claim rate | 0.000 |
| Citation recall | 0.759 |
| Citation precision | 0.778 |
| Refusal accuracy | 0.778 |
| Internal term leak rate | 0.000 |

## By Reasoning Type

| Reasoning type | Cases | Fact recall | Forbidden rate | Citation recall | Citation precision | Refusal accuracy | Leak rate |
|---|---:|---:|---:|---:|---:|---:|---:|
| `multi_hop` | 25 | 0.650 | 0.000 | 0.653 | 0.680 | 0.680 | 0.000 |
| `refusal` | 3 | 0.000 | 0.000 | 1.000 | 1.000 | 1.000 | 0.000 |
| `single_hop` | 50 | 0.840 | 0.000 | 0.840 | 0.840 | 0.840 | 0.000 |
| `temporal` | 12 | 0.583 | 0.000 | 0.583 | 0.667 | 0.667 | 0.000 |

## Failure Buckets

| Bucket | Cases |
|---|---:|
| `missing_citation` | 24 |
| `missing_fact` | 27 |
| `over_refusal` | 20 |
