"""Compile authoritative Direction A JSON & Markdown report from saved Colab & ONNX artifacts."""
from __future__ import annotations

import json
from pathlib import Path

p5_dir = Path("reports/overnight-2026-12-07/colab-p5")
cand_dir = Path("reports/overnight-2026-12-07/candidate-onnx")

step0 = json.loads((p5_dir / "step0_summary.json").read_text(encoding="utf-8"))
preflight = json.loads((p5_dir / "gpu-preflight.json").read_text(encoding="utf-8"))
int8_rep = json.loads((cand_dir / "int8_mg_report.json").read_text(encoding="utf-8"))
manifest = json.loads((cand_dir / "MANIFEST.json").read_text(encoding="utf-8"))
pt_parity_orig = json.loads((cand_dir / "onnx_parity_report.json").read_text(encoding="utf-8"))

runs = []
for mode in ["A1_1_listkl", "A1_2_marginmse", "A1_3_sharper_distill", "A2_1_pairmargin_rankanchor", "A2_2_hybrid_lowlr"]:
    d = json.loads((p5_dir / "runs_extracted" / mode / "run_summary.json").read_text(encoding="utf-8"))
    for r in d["runs"]:
        runs.append(
            {
                "run_id": r["run_id"],
                "mode": r["mode"],
                "epoch": r["epoch"],
                "lr": r["lr"],
                "optimizer_steps": r["optimizer_steps"],
                "elapsed_seconds": round(r["elapsed_seconds"], 2),
                "macro": r["macro"],
                "delta_ndcg10_ci95": r["delta_ndcg10_ci95"],
                "role_group_decision": r["role_group_decision"],
                "role_group_drops_count": len(r["role_group_drops"]),
                "strict_promotion_gate_pass": r["strict_promotion_gate_pass"],
                "v3_val_007_ranks": r["diag_ranks"]["v3-val-007"]["fact_first_ranks"],
                "v3_val_026_ranks": r["diag_ranks"]["v3-val-026"]["fact_first_ranks"],
            }
        )

summary = {
    "schema": "direction-a-p5-summary-v1",
    "verdict": "CANDIDATE_READY_FOR_LOCKED_TEST_REVIEW",
    "colab": {
        "session_name": "p5-overnight",
        "gpu_provisioned": "Tesla T4 (after A100 -> L4 -> H100 -> T4 fallback)",
        "cu_before": 2496.30,
        "cu_after": 2494.91,
        "cu_spent": 1.39,
        "active_sessions_at_end": 0,
        "preflight_gate": preflight["gate"],
    },
    "data": {
        "bundle": "reports/train431-learning-curve-v1/01-harness-preflight/bundle-v5",
        "bundle_manifest_sha256": step0["bundle_manifest_sha256"],
        "train_queries": step0["train_queries"],
        "train_pairs_with_s431_bm25": step0["train_pairs_scored"],
        "teacher_model": step0["teacher_model"],
        "teacher_val70_macro": step0["teacher_val70_macro"],
        "teacher_val70_gate": step0["teacher_val70_selection_check"]["decision"],
        "teacher_v3_val_007_ranks": step0["teacher_diag"]["v3-val-007"]["fact_first_ranks"],
        "teacher_v3_val_026_ranks": step0["teacher_diag"]["v3-val-026"]["fact_first_ranks"],
    },
    "baseline_pytorch_macro": step0["baseline_macro"],
    "baseline_v3_val_007_ranks": step0["baseline_diag"]["v3-val-007"]["fact_first_ranks"],
    "baseline_v3_val_026_ranks": step0["baseline_diag"]["v3-val-026"]["fact_first_ranks"],
    "training_runs": runs,
    "selected_candidate": {
        "run_id": "A1_3_sharper_distill-epoch1",
        "pytorch_checkpoint": "reports/overnight-2026-12-07/colab-p5/checkpoints/A1_3_sharper_distill-epoch1",
        "onnx_dir": "reports/overnight-2026-12-07/candidate-onnx",
        "int8_onnx_sha256": manifest["files"][1]["sha256"],
        "int8_size_mb": int8_rep["size_mb"],
        "fp32_onnx_sha256": pt_parity_orig["fp32_onnx_sha256"],
        "fp32_vs_pytorch_parity": pt_parity_orig["parity_pt_vs_fp32"],
        "int8_macro": int8_rep["macro"],
        "int8_delta_ndcg10_ci95": int8_rep["delta_ci95"],
        "int8_role_group_decision": int8_rep["gate_vs_pytorch_baseline"]["decision"],
        "int8_v3_val_007_ranks": int8_rep["diag_ranks"]["v3-val-007"],
        "int8_v3_val_026_ranks": int8_rep["diag_ranks"]["v3-val-026"],
        "int8_vs_fp32_parity": int8_rep["parity_vs_fp32"],
        "int8_cpu_latency_50cands_ms": int8_rep["cpu_latency_50cands_ms"],
        "baseline_int8_cpu_latency_50cands_ms": {
            "p50": pt_parity_orig["cpu_latency_50cands_ms"]["baseline_int8_p50"],
            "p95": pt_parity_orig["cpu_latency_50cands_ms"]["baseline_int8_p95"],
        },
    },
    "seals": {
        "locked_test_read": False,
        "model_promoted": False,
        "test_open_authorized": False,
        "canonical_baseline_int8_untouched": True,
    },
}
(p5_dir / "DIRECTION_A_SUMMARY.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

lines = [
    "# Direction A (Colab Pro+ GPU P5 Reranker & Distillation) Report",
    "",
    "**Verdict:** `CANDIDATE_READY_FOR_LOCKED_TEST_REVIEW`",
    "**Seals:** `locked_test_read=false`, `model_promoted=false`, `test_open_authorized=false`, canonical `models/legal-reranker-int8/model-int8.onnx` untouched.",
    "",
    "## 1. Colab Compute & Safety",
    "",
    "- **GPU:** `Tesla T4` (`gpu-t4-s-use1c0-11jj3xfclycpt`) after `A100 -> L4 -> H100 -> T4` fallback.",
    "- **Compute Units:** `2496.30` before -> `2494.91` after (**`1.39` CU spent**).",
    "- **Sessions at completion:** `No active sessions found on server` (`0` leaked VMs).",
    "- **Training data:** Strictly `bundle-v5/S431` (431 queries) + BM25 hard candidates mined exclusively from the 456 unique S431 passages (`6,521` pairs, max 330 tokens, zero truncation, zero validation70/Gold/test overlap).",
    "- **Teacher:** `BAAI/bge-reranker-v2-m3` (`scale_ratio=0.9687`), scored on TRAIN431 only for distillation targets.",
    "",
    "## 2. Validation70 Run Table (All 17 Role Groups Checked)",
    "",
    "| Run / Model | MRR@10 | nDCG@10 | All-fact@10 | DocMis@10 | Role Gate (17 groups) | Drops | `v3-val-007` `{f1, f0}` | `v3-val-026` `{f1, f0}` |",
    "|---|---:|---:|---:|---:|---|---:|---|---|",
    f"| Base PyTorch (frozen) | {step0['baseline_macro']['mrr10']:.4f} | {step0['baseline_macro']['ndcg10']:.4f} | 70/70 (1.0000) | 0 | baseline | — | {step0['baseline_diag']['v3-val-007']['fact_first_ranks']} | {step0['baseline_diag']['v3-val-026']['fact_first_ranks']} |",
    f"| Teacher zero-shot (`BAAI/bge-reranker-v2-m3`) | {step0['teacher_val70_macro']['mrr10']:.4f} | {step0['teacher_val70_macro']['ndcg10']:.4f} | 70/70 (1.0000) | 0 | {step0['teacher_val70_selection_check']['decision']} | >0 | {step0['teacher_diag']['v3-val-007']['fact_first_ranks']} | {step0['teacher_diag']['v3-val-026']['fact_first_ranks']} |",
]
for r in runs:
    cov = f"{round(r['macro']['all_fact_coverage10']*70)}/70 ({r['macro']['all_fact_coverage10']:.4f})"
    lines.append(
        f"| `{r['run_id']}` | {r['macro']['mrr10']:.4f} | {r['macro']['ndcg10']:.4f} | {cov} | {int(r['macro']['document_mismatch10'])} | {r['role_group_decision']} | {r['role_group_drops_count']} | {r['v3_val_007_ranks']} | {r['v3_val_026_ranks']} |"
    )

lines.extend([
    f"| **`A1_3_epoch1` FP32 ONNX** | {pt_parity_orig['fp32_onnx_macro']['mrr10']:.4f} | {pt_parity_orig['fp32_onnx_macro']['ndcg10']:.4f} | 70/70 (1.0000) | 0 | `SELECT_VALIDATION_WINNER` | 0 | — | — |",
    f"| **`A1_3_epoch1` INT8 ONNX (`model-int8.onnx`, {int8_rep['size_mb']} MB)** | **{int8_rep['macro']['mrr10']:.4f}** | **{int8_rep['macro']['ndcg10']:.4f}** | **70/70 (1.0000)** | **0** | **`{int8_rep['gate_vs_pytorch_baseline']['decision']}`** | **0** | `{int8_rep['diag_ranks']['v3-val-007']}` | `{int8_rep['diag_ranks']['v3-val-026']}` |",
    "",
    "## 3. Direction A3: ONNX Export, Parity & CPU Latency",
    "",
    "- **PyTorch -> FP32 ONNX parity:** `max_abs_diff = 1.96e-5`, `mean_abs_diff = 2.11e-6`, `min_spearman = 1.0`, `top1_agreement = 1.0`, `top10_jaccard = 1.0`.",
    f"- **Quantization method:** `quant_pre_process(..., skip_symbolic_shape=True)` + `quantize_dynamic(..., weight_type=QInt8, per_channel=True, op_types_to_quantize=['MatMul', 'Gather'])` (`112.96 MB`, SHA-256 `{manifest['files'][1]['sha256']}`).",
    f"- **INT8 ONNX vs FP32 parity (`rust_tok`, `batch_size=4`):** `mean_abs_diff = {int8_rep['parity_vs_fp32']['mean_abs_diff']:.4f}`, `max_abs_diff = {int8_rep['parity_vs_fp32']['max_abs_diff']:.4f}`, `mean_spearman = {int8_rep['parity_vs_fp32']['mean_spearman']:.4f}`, `min_spearman = {int8_rep['parity_vs_fp32']['min_spearman']:.4f}`, `top1_agreement = {int8_rep['parity_vs_fp32']['top1_agreement']:.4f}`, `mean_top10_jaccard = {int8_rep['parity_vs_fp32']['mean_top10_jaccard']:.4f}`.",
    f"- **nDCG@10 bootstrap vs PyTorch baseline:** `mean_delta = +{int8_rep['delta_ci95']['mean_delta']:.4f}`, 95% CI `[+{int8_rep['delta_ci95']['ci95_low']:.4f}, +{int8_rep['delta_ci95']['ci95_high']:.4f}]` (`5000` resamples).",
    f"- **CPU Latency (50 candidates/query, `threads=2, bs=4`):** Candidate INT8 `P50 = {int8_rep['cpu_latency_50cands_ms']['p50']} ms`, `P95 = {int8_rep['cpu_latency_50cands_ms']['p95']} ms` (vs baseline INT8 `P50 = {pt_parity_orig['cpu_latency_50cands_ms']['baseline_int8_p50']} ms`, `P95 = {pt_parity_orig['cpu_latency_50cands_ms']['baseline_int8_p95']} ms`).",
    "",
    "## 4. Artifact Paths",
    "",
    "- Candidate ONNX derivative: `reports/overnight-2026-12-07/candidate-onnx/` (`model-int8.onnx`, `model-fp32.onnx`, `MANIFEST.json`, `int8_mg_report.json`, `onnx_parity_report.json`, tokenizer files).",
    "- Winning PyTorch checkpoint: `reports/overnight-2026-12-07/colab-p5/checkpoints/A1_3_sharper_distill-epoch1/` (and backup `epoch2/`).",
    "- Run metrics & Step 0 cache: `reports/overnight-2026-12-07/colab-p5/runs_extracted/`, `step0_summary.json`, `train431_teacher_cache.jsonl`, `gpu-preflight.json`, `DIRECTION_A_SUMMARY.json`.",
    "- Helper scripts: `reports/overnight-2026-12-07/scripts/`.",
])
(p5_dir / "DIRECTION_A_REPORT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
print("Wrote DIRECTION_A_SUMMARY.json and DIRECTION_A_REPORT.md")
