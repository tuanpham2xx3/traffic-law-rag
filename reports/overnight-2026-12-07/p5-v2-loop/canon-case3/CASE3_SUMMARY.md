# Case 3 (`p5-canon-case3`) Multi-Teacher Summary

- **Branch / Output Dir:** `feat/overnight-2026-12-07` / `reports/overnight-2026-12-07/p5-v2-loop/canon-case3/`
- **Seal Status:** `locked_test_read=false`, `model_promoted=false`, `test_open_authorized=false`, `sessions=0` (`p5-case3` stopped and verified terminated).
- **Hardware:** `Tesla T4` (`A100` and `H100` timed out at 120s; `L4` hit allocation refusal/timeout).
- **CU Balance:** Started `2470.53` CU (before `p5-case3` launch, with 1-2 sibling Colab sessions active concurrently) -> Ended `2460.72` CU (`-9.81` CU account-wide delta during the window).

## 1. Step 0 Multi-Teacher Scoring (`Canonical FP32 + BGE-M3 + Jina-v2`)

Teachers scored on Colab GPU (`elapsed_seconds=486.65`):
- `Canonical FP32` (`e6abec10d64d0a4d1516711a0fa06b1bfa6002c3ba750a213fa275185f9fd489`)
- `BAAI/bge-reranker-v2-m3` (FP16 on Replay; cached BGE-M3 logits on S431)
- `jinaai/jina-reranker-v2-base-multilingual` (FP16 with `trust_remote_code=True` and `create_position_ids_from_input_ids` compatibility shim for `transformers 5.24.0`)

Logit statistics (`s431_step0_summary.json` / `replay_step0_summary.json`):
- **S431 (431 queries / 6,521 pairs):**
  - `canon_fp32`: mean `-6.3602`, std `3.2470`
  - `bge`: mean `-2.6202`, std `4.2931`
  - `jina`: mean `-1.2430`, std `1.1614`
- **920 Replay (920 queries / 13,800 pairs):**
  - `canon_fp32`: mean `-3.7863`, std `3.1250`
  - `bge`: mean `1.3680`, std `3.1091`
  - `jina`: mean `-0.2190`, std `0.9939`

## 2. Training Runs (from `Canonical FP32`, z-score normalized multi-teacher targets)

Baseline (`Canonical INT8` on `validation70`): `MRR=0.8643`, `nDCG=0.8911`, `AllFact=1.0000` (`70/70`), `DocMismatch=0`.

| Run | Epoch | LR | Replay Mix (`Canon/BGE/Jina`, `anch`) | S431 Mix (`BGE/Jina`, `anch`) | Val MRR@10 | Val nDCG@10 | AllFact@10 | Drops | Gate 1 | `007` | `026` |
|---|---|---|---|---|---|---|---|---|---|---|---|
| `Case3A_MultiTeacher_Canon65` | 1 | `8e-6` | `0.65/0.20/0.15`, `0.45` | `0.65/0.35`, `0.05` | `0.8595` | `0.8928` | `1.0000` | `1` (`style:scenario`, `-0.0247`) | `False` | `1, 4` | `1, 2` |
| `Case3A_MultiTeacher_Canon65` | 2 | `8e-6` | `0.65/0.20/0.15`, `0.45` | `0.65/0.35`, `0.05` | `0.8595` | `0.8936` | `1.0000` | `1` (`style:scenario`, `-0.0247`) | `False` | `1, 4` | `1, 2` |
| `Case3B_MultiTeacher_LowLR_3ep` | 1 | `5e-6` | `0.70/0.15/0.15`, `0.50` | `0.60/0.40`, `0.05` | `0.8500` | `0.8890` | `1.0000` | `1` (`style:scenario`, `-0.0243`) | `False` | `1, 4` | `1, 2` |
| `Case3B_MultiTeacher_LowLR_3ep` | 2 | `5e-6` | `0.70/0.15/0.15`, `0.50` | `0.60/0.40`, `0.05` | `0.8595` | `0.8935` | `1.0000` | `1` (`style:scenario`, `-0.0247`) | `False` | `1, 4` | `1, 2` |
| `Case3B_MultiTeacher_LowLR_3ep` | 3 | `5e-6` | `0.70/0.15/0.15`, `0.50` | `0.60/0.40`, `0.05` | `0.8595` | `0.8934` | `1.0000` | `1` (`style:scenario`, `-0.0247`) | `False` | `1, 4` | `1, 2` |

## 3. WiSE-FT GPU Soup Sweep (`lam in {0.40, 0.55, 0.70, 0.85, 1.00}` + `{0.25, 0.32}` fallback)

- **Gate-1 Passes in FP32:** `0 / 35` soup points (`soup_val70_results.json`).
- Across every checkpoint (`Case3A-ep1/ep2`, `Case3B-ep1/ep2/ep3`), lower `lam` degraded `MRR` and increased role-group drops (`lam=0.25` -> `MRR=0.8250..0.8314`, `6-8` drops; `lam=0.40` -> `MRR=0.8405..0.8476`, `2-5` drops; `lam=1.00` -> `MRR=0.8595`, `nDCG=0.8934..0.8936`, `1` drop `style:scenario` `-0.0247`).
- Best near-pass FP32 candidates selected before fast-close: `Case3A-ep2-lam100` (`MRR=0.8595, nDCG=0.8936`), `Case3B-ep2-lam100` (`MRR=0.8595, nDCG=0.8935`), `Case3B-ep3-lam100` (`MRR=0.8595, nDCG=0.8934`).
- Per coordinator fast-close directive (`#288`), skipped full ONNX export/Gate 2 eval (`case3_eval_summary.json` not generated), downloaded all JSON/log summaries into `extracted/`, terminated `p5-case3` (`canon3_sessions = 0`), and kept `models/legal-reranker-int8/` untouched.
