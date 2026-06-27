# Gold v2 answer evaluation summary

- Gold cases: `120`
- Evaluated cases: `120`
- Missing responses: `0`

## Overall

| Metric | Value |
|---|---:|
| Required fact recall | 0.748 |
| Forbidden claim rate | 0.000 |
| Citation recall | 0.874 |
| Citation precision | 0.892 |
| Refusal accuracy | 0.892 |
| Internal term leak rate | 0.000 |

## By Reasoning Type

| Reasoning type | Cases | Fact recall | Forbidden rate | Citation recall | Citation precision | Refusal accuracy | Leak rate |
|---|---:|---:|---:|---:|---:|---:|---:|
| `adversarial` | 10 | 0.800 | 0.000 | 0.800 | 0.800 | 0.800 | 0.000 |
| `multi_hop` | 25 | 0.830 | 0.000 | 0.833 | 0.880 | 0.880 | 0.000 |
| `refusal` | 15 | 0.000 | 0.000 | 1.000 | 1.000 | 1.000 | 0.000 |
| `single_hop` | 50 | 0.880 | 0.000 | 0.880 | 0.880 | 0.880 | 0.000 |
| `temporal` | 20 | 0.850 | 0.000 | 0.850 | 0.900 | 0.900 | 0.000 |

## Failure Buckets

| Bucket | Cases |
|---|---:|
| `missing_citation` | 18 |
| `missing_fact` | 33 |
| `over_refusal` | 13 |
