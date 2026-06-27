# Gold v2 answer evaluation summary

- Gold cases: `30`
- Evaluated cases: `30`
- Missing responses: `0`

## Overall

| Metric | Value |
|---|---:|
| Required fact recall | 0.733 |
| Forbidden claim rate | 0.000 |
| Citation recall | 0.733 |
| Citation precision | 0.733 |
| Refusal accuracy | 0.733 |
| Internal term leak rate | 0.000 |

## By Reasoning Type

| Reasoning type | Cases | Fact recall | Forbidden rate | Citation recall | Citation precision | Refusal accuracy | Leak rate |
|---|---:|---:|---:|---:|---:|---:|---:|
| `multi_hop` | 4 | 0.750 | 0.000 | 0.750 | 0.750 | 0.750 | 0.000 |
| `single_hop` | 26 | 0.731 | 0.000 | 0.731 | 0.731 | 0.731 | 0.000 |

## Failure Buckets

| Bucket | Cases |
|---|---:|
| `missing_citation` | 8 |
| `missing_fact` | 8 |
| `over_refusal` | 8 |
