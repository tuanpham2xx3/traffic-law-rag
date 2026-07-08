# Gold v2 answer evaluation summary

- Gold cases: `50`
- Evaluated cases: `50`
- Missing responses: `0`

## Overall

| Metric | Value |
|---|---:|
| Required fact recall | 1.000 |
| Forbidden claim rate | 0.000 |
| Citation recall | 1.000 |
| Citation precision | 1.000 |
| Refusal accuracy | 1.000 |
| Internal term leak rate | 0.000 |

## By Reasoning Type

| Reasoning type | Cases | Fact recall | Forbidden rate | Citation recall | Citation precision | Refusal accuracy | Leak rate |
|---|---:|---:|---:|---:|---:|---:|---:|
| `multi_hop` | 10 | 1.000 | 0.000 | 1.000 | 1.000 | 1.000 | 0.000 |
| `refusal` | 5 | 1.000 | 0.000 | 1.000 | 1.000 | 1.000 | 0.000 |
| `single_hop` | 28 | 1.000 | 0.000 | 1.000 | 1.000 | 1.000 | 0.000 |
| `temporal` | 7 | 1.000 | 0.000 | 1.000 | 1.000 | 1.000 | 0.000 |

## Failure Buckets

| Bucket | Cases |
|---|---:|
| none | 0 |
