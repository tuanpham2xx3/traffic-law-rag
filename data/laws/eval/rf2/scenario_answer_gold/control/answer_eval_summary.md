# Gold v2 answer evaluation summary

- Gold cases: `50`
- Evaluated cases: `50`
- Missing responses: `0`

## Overall

| Metric | Value |
|---|---:|
| Required fact recall | 0.770 |
| Forbidden claim rate | 0.000 |
| Citation recall | 0.770 |
| Citation precision | 0.840 |
| Refusal accuracy | 0.840 |
| Internal term leak rate | 0.000 |

## By Reasoning Type

| Reasoning type | Cases | Fact recall | Forbidden rate | Citation recall | Citation precision | Refusal accuracy | Leak rate |
|---|---:|---:|---:|---:|---:|---:|---:|
| `multi_hop` | 10 | 0.550 | 0.000 | 0.550 | 0.900 | 0.900 | 0.000 |
| `refusal` | 5 | 1.000 | 0.000 | 1.000 | 1.000 | 1.000 | 0.000 |
| `single_hop` | 28 | 0.750 | 0.000 | 0.750 | 0.750 | 0.750 | 0.000 |
| `temporal` | 7 | 1.000 | 0.000 | 1.000 | 1.000 | 1.000 | 0.000 |

## Failure Buckets

| Bucket | Cases |
|---|---:|
| `missing_citation` | 15 |
| `missing_fact` | 15 |
| `over_refusal` | 8 |
