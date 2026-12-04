# P4 Evaluation — Label-Blind Claim-Wise Evidence Union (Validation70)

> **Scope note:** Architecture/orchestration experiment on top of the frozen baseline reranker (`optimizer_steps=0`, `locked_test_read=false`).

- **Device:** `NVIDIA GeForce GTX 1650` (`51.94s`, 320 forward batches)
- **Bundle manifest SHA-256:** `2aa09b3e92d0010551c5b0eac52740e54819bba96eb730bc58c4ed7a3033c23a`
- **Multi-claim queries detected:** 5/70 (v3-val-007, v3-val-012, v3-val-026, v3-val-028, v3-val-040)

## Overall Validation70 Results

| Arm | MRR@10 | nDCG@10 | All-fact@10 | All-fact@5 | All-fact@3 | Fact recall@5 | Doc mismatch@10 | Guarded drops |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Base | 0.864286 | 0.891102 | 1.0000 | 0.9714 | 0.9571 | 0.9786 | 0 | 0 |
| P4-A | 0.864286 | 0.891965 | 1.0000 | 0.9857 | 0.9714 | 0.9857 | 0 | 0 |
| P4-B | 0.864286 | 0.892225 | 1.0000 | 0.9857 | 0.9714 | 0.9857 | 0 | 0 |

## Multi-Claim Slice Results

| Arm (n=5) | MRR@10 | nDCG@10 | All-fact@10 | All-fact@5 | All-fact@3 | Fact recall@5 |
|---|---:|---:|---:|---:|---:|---:|
| Base | 0.000000 | 0.849138 | 1.0000 | 0.8000 | 0.6000 | 0.9000 |
| P4-A | 0.000000 | 0.861222 | 1.0000 | 1.0000 | 0.8000 | 1.0000 |
| P4-B | 0.000000 | 0.864852 | 1.0000 | 1.0000 | 0.8000 | 1.0000 |

## Paired Bootstrap 95% CI vs Base

- **P4-A**: nDCG@10 delta `+0.000863` (CI95 `[-0.002935, +0.005322]`), MRR@10 delta `+0.000000` (CI95 `[+0.000000, +0.000000]`), gate `SELECT_VALIDATION_WINNER`
- **P4-B**: nDCG@10 delta `+0.001122` (CI95 `[-0.002743, +0.005480]`), MRR@10 delta `+0.000000` (CI95 `[+0.000000, +0.000000]`), gate `SELECT_VALIDATION_WINNER`

## Diagnostic Ranks (`v3-val-007` and `v3-val-026`)

### v3-val-007
- **Base**: r1:khoan_4(SUPPORTS_PARTIAL,full=[1]), r6:khoan_1(SUPPORTS_PARTIAL,full=[0]), r8:phu_luc_xiii(SUPPORTS_PARTIAL,full=[]), r11:phu_luc_ii(SUPPORTS_PARTIAL,full=[]), r13:phu_luc_xiii(SUPPORTS_PARTIAL,full=[]), r17:phu_luc_xiii(SUPPORTS_PARTIAL,full=[])
- **P4-A**: r1:khoan_4(SUPPORTS_PARTIAL,full=[1]), r4:khoan_1(SUPPORTS_PARTIAL,full=[0]), r5:phu_luc_xiii(SUPPORTS_PARTIAL,full=[]), r10:phu_luc_ii(SUPPORTS_PARTIAL,full=[]), r13:phu_luc_xiii(SUPPORTS_PARTIAL,full=[]), r17:phu_luc_xiii(SUPPORTS_PARTIAL,full=[])
- **P4-B**: r1:khoan_4(SUPPORTS_PARTIAL,full=[1]), r4:khoan_1(SUPPORTS_PARTIAL,full=[0]), r5:phu_luc_xiii(SUPPORTS_PARTIAL,full=[]), r10:phu_luc_ii(SUPPORTS_PARTIAL,full=[]), r13:phu_luc_xiii(SUPPORTS_PARTIAL,full=[]), r17:phu_luc_xiii(SUPPORTS_PARTIAL,full=[])

### v3-val-026
- **Base**: r1:khoan_1(SUPPORTS_PARTIAL,full=[1]), r4:khoan_2(SUPPORTS_PARTIAL,full=[0])
- **P4-A**: r1:khoan_1(SUPPORTS_PARTIAL,full=[1]), r3:khoan_2(SUPPORTS_PARTIAL,full=[0])
- **P4-B**: r1:khoan_1(SUPPORTS_PARTIAL,full=[1]), r3:khoan_2(SUPPORTS_PARTIAL,full=[0])
