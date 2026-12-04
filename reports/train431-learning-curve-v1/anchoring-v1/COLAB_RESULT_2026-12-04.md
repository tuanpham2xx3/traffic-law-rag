# Colab anchoring-v1 result — 2026-12-04

Terminal decision: **`RETAIN_BASELINE_FINAL`**.
Locked test remains unopened (`locked_test_read=false`, `model_promoted=false`, `test_open_authorized=false`).

## Execution & Environment

- **Runner**: `tools/eval/train431_anchored.py` (unmodified), invoked with `python -B` (`PYTHONDONTWRITEBYTECODE=1`) so `verify_bundle` sees zero unmanifested `__pycache__` files.
- **Bundle**: `train431-bundle-v5.zip` (archive SHA-256 `c23eb092b362d53140c8d98481f3dea2723fdb572f88325dba61f77da37f668a`, manifest SHA-256 `2aa09b3e92d0010551c5b0eac52740e54819bba96eb730bc58c4ed7a3033c23a`).
- **Colab hardware**: Requested `H100` → `A100 --high-mem` → `A100` → `G4` → `T4 --high-mem` → `L4`, all of which returned HTTP `503 Service Unavailable` from Colab `/tun/m/assign`. Provisioned and executed on **Tesla T4** (`gpu-t4-s-usw4b0-g1uumxgao21n`, CUDA `13.0`, Torch `2.14.1+cu130`, Transformers `4.57.6`).
- **Preflight**: `PASS_COLAB_GPU_PREFLIGHT`, `optimizer_steps=0`, `test_labels_exported=false`.
- **Contract config**: `S431` (431 queries / 1,349 pairs), 2 epochs, `lr=2e-5`, `max_length=384`, `batch_size=4`, `gradient_accumulation=2`, `seed=20261105`, objective `BCE(student, label) + 0.1 * MSE(student_logit, frozen_base_logit)`.
- **Saved artifacts**: `reports/train431-learning-curve-v1/anchoring-v1/colab-result-2026-12-04/anchored-reports.zip` and `extracted/`.

## Validation70 Macro Results

| Model | MRR@10 | nDCG@10 | All-fact coverage@10 | Fact recall@10 | Doc mismatch@10 | Steps | Time (s) | Last step loss (bce / anchor / total) |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| Base (frozen) | 0.864286 | 0.891102 | 70/70 (1.0000) | 1.0000 | 0 | 0 | — | — |
| S431-anchor-epoch1 | 0.864762 | 0.897372 | 69/70 (0.9857) | 0.9929 | 0 | 169 | 49.59 | 0.00048 / 0.03748 / 0.00423 |
| S431-anchor-epoch2 | 0.875000 | 0.902979 | 69/70 (0.9857) | 0.9929 | 0 | 338 | 51.93 | 0.00122 / 0.65750 / 0.06697 |

## Diagnostic Ranks (`v3-val-007` and `v3-val-026`)

| Query | Evidence chunk | Base rank | Unanchored S431e2 rank | Anchored e1 rank | Anchored e2 rank |
|---|---|---:|---:|---:|---:|
| `v3-val-007` | `ND-158-2024-PART1::dieu_10::khoan_4::0106` (phù hiệu, `full=[1]`) | 1 | 1 | 1 | 1 |
| `v3-val-007` | `ND-158-2024-PART1::dieu_10::khoan_1::0103` (giấy phép KDVT, `full=[0]`) | 6 | 23 | **15** | **11** |
| `v3-val-026` | `ND-168-2024::dieu_25::khoan_1::0569` (phạt tiền, `full=[1]`) | 1 | 1 | 1 | 1 |
| `v3-val-026` | `ND-168-2024::dieu_25::khoan_2::0570` (trừ điểm GPLX, `full=[0]`) | 4 | 12 | **4** | **4** |

- Anchoring fully recovered `v3-val-026` (4 → 4) and improved macro `MRR@10` (+0.0107) and `nDCG@10` (+0.0119) with zero document mismatch.
- Only `v3-val-007` still missed `all_fact_coverage10` (rank 11 in epoch2, displaced from Top-10 by three `phu_luc_xiii` partial passages at ranks 7–9 that all support fact `[1]`).
- Per the predeclared D3/P3 stop rule in `docs/superpowers/plans/2026-11-06-train431-colab-pro-plus-roadmap.md`, any coverage loss (< 70/70) terminates reranker fine-tuning at **`RETAIN_BASELINE_FINAL`** and moves the project to **P4 (claim-wise decomposition & evidence union)** on top of the retained baseline.

## Selection Receipt (`selection.json`)

```json
{
  "decision": "RETAIN_BASELINE_FINAL",
  "eligible": [],
  "reason": "No candidate passed full-validation and adequately sized role-group gates.",
  "guarded_group_count": 17,
  "minimum_group_n": 5,
  "locked_test_read": false,
  "model_promoted": false,
  "test_open_authorized": false,
  "runs_sha256": "5ed55b2ba34bb763059091bce630c6b3f8536d5534532ac84ca511c7d752ae94"
}
```
