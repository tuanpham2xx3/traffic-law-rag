# RF10-D Framework Fallback Analysis

Conclusion: `framework_fallback_mostly_protective`
Fallback cases hit expected: `372`
Fallback cases miss expected: `24`

## By Query Group

| Group | Cases | Fallback | Rate | Hit | Miss |
|---|---:|---:|---:|---:|---:|
| `ambiguous` | 16 | 0 | 0.000 | 0 | 0 |
| `exact_guard` | 296 | 296 | 1.000 | 284 | 12 |
| `exception` | 12 | 0 | 0.000 | 0 | 0 |
| `low_confidence` | 4 | 0 | 0.000 | 0 | 0 |
| `multi_issue` | 48 | 0 | 0.000 | 0 | 0 |
| `natural_scenario` | 192 | 0 | 0.000 | 0 | 0 |
| `scenario_validity` | 44 | 44 | 1.000 | 40 | 4 |
| `validity_guard` | 56 | 56 | 1.000 | 48 | 8 |

## Fallback Reasons

- `protected_validity_or_location_delegate`: `396`
