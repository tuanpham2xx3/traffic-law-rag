# Colab validation result — 2026-11-06

User supplied runs.json content in attachment `10885ef7-6111-42cf-a5ad-08dd0fce1ac2` and selection.json in chat. This is a reported-result audit; checkpoint bytes and full output receipts have not been retrieved independently.

Decision: RETAIN_BASELINE. Six checkpoint summaries present. Run gate TRAINING_COMPLETE_VALIDATION_ONLY. Test unread, no promotion. Bundle manifest and validation-role hashes match the current v5 contract.

| Model | MRR@10 | nDCG@10 | All-fact coverage@10 |
|---|---:|---:|---:|
| Base | 0.864286 | 0.891102 | 70/70 |
| S150 epoch1 | 0.853571 | 0.883264 | 70/70 |
| S150 epoch2 | 0.860000 | 0.887568 | 69/70 |
| S300 epoch1 | 0.838095 | 0.875912 | 69/70 |
| S300 epoch2 | 0.850000 | 0.874053 | 68/70 |
| S431 epoch1 | 0.859524 | 0.889661 | 68/70 |
| S431 epoch2 | 0.869048 | 0.894230 | 68/70 |

All six fail at least one known global gate: five have nDCG below base; S431 epoch2 gains 0.003128 nDCG but loses 2/70 complete-fact queries (2.857 percentage points, beyond the predeclared 1-point limit). S300 epoch2 and S431 epoch1 also increase document mismatch to 1/70. The aggregate tradeoff alone explains rejection without attributing unexamined group-specific failures.

S431 epoch2 training loss falls from 0.119266 to 0.040990. Improved training loss and slightly improved aggregate rank metrics do not establish improved complete-evidence coverage. This pattern is compatible with an objective/data mismatch or overfitting, but neither cause has been established by this audit.

Next diagnostic: compare the two S431 epoch2 validation queries losing complete-fact coverage against base using per-query metrics and ranked candidate scores. Inspect TRAIN negative difficulty and partial-label handling before proposing another experiment. Do not loosen the existing gate or open locked test for this failed selection. GPU capacity is not the observed blocker: peak allocated CUDA memory was about 2.23 GiB.
