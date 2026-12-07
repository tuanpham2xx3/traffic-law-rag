# Iter 3 Colab GPU Summary (`p5-iter3-colab-4`)

- **Session / Hardware**: `p5-iter3` (`gpu-l4-s-usw4a0-39glfqrr5bw1q`, NVIDIA L4, config `/root/.config/colab-cli/iter3-sessions.json`)
- **CU Accounting**:
  - Account balance before launch (14:41 ICT): `2482.71` CU
  - Account balance after stop (16:24 ICT): `2471.88` CU (account-wide delta `-10.83` CU across concurrent sessions; `iter3-sessions.json` verified `{}` after `stop -s p5-iter3`)
  - Local heavy compute: `0` (training, ONNX export, `MatMul`-only INT8 quantization, Gate 1, and Gate 2 ran 100% on Colab VM)
- **Seals**: `locked_test_read=false`, `model_promoted=false`, `test_open_authorized=false`. No ONNX binary downloaded locally (`gate1_pass && gate2_pass == false`).

## Step 0 & Preflight
- `gpu-preflight.json`: `PASS_COLAB_GPU_PREFLIGHT`, `bundle_manifest_sha256=2aa09b3e92d0010551c5b0eac52740e54819bba96eb730bc58c4ed7a3033c23a`, `optimizer_steps=0`, `test_labels_exported=false`.
- `replay_step0_summary.json`: `920` groups / `13,800` candidates scored on NVIDIA L4 in `136.13s` (`BAAI/bge-reranker-v2-m3` + `base-model` + `models/legal-reranker-int8/model-int8.onnx`), `base_mean=0.5185 std=3.3667`, `teacher_mean=1.3680 std=3.1091`, `canon_mean=-3.7869 std=2.7975`, `cache_sha256=2ae1ce92a0dbb0f2365803de68e9d66d3162d69c1b554cb84f8b5d70657fe6f8`.

## Training Runs (PyTorch, `validation70` Gate 1)
Baseline (`bundle-v5/base-model`): `MRR@10=0.864286`, `nDCG@10=0.891102`, `AllFact@10=1.0000`, `DocMis=0`.

| Run | Epoch | MRR@10 | nDCG@10 | AllFact@10 | Role Drops | Gate 1 Strict |
| --- | --- | --- | --- | --- | --- | --- |
| `I3A_base_dual50` | 1 | 0.8719 | 0.9048 | 1.0000 | 0 | PASS |
| `I3A_base_dual50` | 2 | 0.8798 | 0.9104 | 1.0000 | 0 | PASS |
| `I3A_base_dual50` | 3 | 0.8810 | 0.9127 | 1.0000 | 0 | PASS |
| `I3B_r1warm_dual65` | 1 | 0.8798 | 0.9095 | 1.0000 | 0 | PASS |
| `I3B_r1warm_dual65` | 2 | 0.8798 | 0.9089 | 1.0000 | 0 | PASS |
| `I3C_base_canon75` | 1 | 0.8655 | 0.9050 | 1.0000 | 0 | PASS |
| `I3C_base_canon75` | 2 | 0.8810 | 0.9123 | 1.0000 | 0 | PASS |
| `I3C_base_canon75` | 3 | 0.8810 | 0.9121 | 1.0000 | 0 | PASS |

## MatMul-Only INT8 ONNX Gate 1 + Gate 2 (`Expanded90 + P4 + Unseen Slang`, `--skip-v83 --skip-load-test`)
Gate 2 thresholds: `unit_recall_at_10 >= 0.906130`, `unit_all_hit_at_10 >= 0.850575`, `unit_mrr_at_10 >= 0.879693`, `unit_ndcg_at_10 >= 0.855529`, `87/87` answerable, `3/3` refusal, `0` forbidden claims, `16/16` unseen slang, `0` >5000ms, `P95 < 5000ms`, `0` fallback.

| Run ID | G1 Pass (Drops) | G1 MRR@10 | G1 nDCG@10 | G2 Pass | Recall@10 | AllHit@10 | MRR@10 | nDCG@10 | 87/3/0/16 | P95 (ms) | ONNX SHA-256 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `I3A_base_dual50-epoch3` | False (1: `style/resolved_followup` `-0.0451`) | 0.8833 | 0.9157 | False | 0.890805 | 0.839080 | 0.858142 | 0.828961 | 87/3/0/16 | 3629.6 | `d883232e...` |
| `I3B_r1warm_dual65-epoch1` | True (0) | 0.8726 | 0.9071 | False | 0.881226 | 0.827586 | 0.850684 | 0.822785 | 87/3/0/16 | 3631.6 | `c92e8b33...` |
| `I3B_r1warm_dual65-epoch2` | True (0) | 0.8857 | 0.9186 | False | 0.888889 | 0.839080 | 0.858602 | 0.833292 | 87/3/0/16 | 3645.2 | `9f30d2c5...` |
| `I3C_base_canon75-epoch2` | True (0) | 0.8762 | 0.9114 | False | 0.888889 | 0.839080 | 0.863825 | 0.834618 | 87/3/0/16 | 3669.3 | `53343c36...` |
| `I3C_base_canon75-epoch3` | True (0) | 0.8762 | 0.9112 | False | 0.888889 | 0.839080 | 0.852490 | 0.827301 | 87/3/0/16 | 3617.7 | `ce7d2176...` |

**Outcome**: `I3B-epoch1/2` and `I3C-epoch2/3` MatMul-only INT8 ONNX cleanly passed Gate 1 (`0/17` role drops, `AllFact=1.0000`, `MRR` up to `0.8857`, `nDCG` up to `0.9186`) and cleared all safety/latency checks on Gate 2 (`87/87`, `3/3`, `0` forbidden, `16/16` unseen slang, `0` >5s, `P95 ~3.62-3.67s`, `0` fallback), but none reached Canonical's `Expanded90` retrieval floor (`Recall@10` `0.8889-0.8908` vs `0.906130`; `MRR@10` `0.8638` vs `0.879693`). Best dual-teacher Iter 3 checkpoint on combined Gate 1 + Gate 2 was `I3C_base_canon75-epoch2` (higher `canon_weight=0.75` helped `Gate 2 MRR@10=0.8638`, supporting `p5-canon-bridge` / `colab-exp2` direct Canonical initialization or weight-space bridging).

## Artifacts Downloaded Locally
- [export_manifest.json](file:///c:/PROJECT/GP/reports/overnight-2026-12-07/p5-v2-loop/iter3-colab/extracted/export_manifest.json)
- [iter3_eval_summary.json](file:///c:/PROJECT/GP/reports/overnight-2026-12-07/p5-v2-loop/iter3-colab/extracted/reports/eval_onnx/iter3_eval_summary.json)
- [gpu-preflight.json](file:///c:/PROJECT/GP/reports/overnight-2026-12-07/p5-v2-loop/iter3-colab/extracted/reports/gpu-preflight.json)
- [replay_step0_summary.json](file:///c:/PROJECT/GP/reports/overnight-2026-12-07/p5-v2-loop/iter3-colab/extracted/reports/step0_replay/replay_step0_summary.json)
- [iter3_driver.log](file:///c:/PROJECT/GP/reports/overnight-2026-12-07/p5-v2-loop/iter3-colab/extracted/iter3_driver.log)
