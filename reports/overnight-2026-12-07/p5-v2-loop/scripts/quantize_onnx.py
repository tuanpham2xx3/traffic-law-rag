"""Export a PyTorch sequence-classification checkpoint to FP32 ONNX and INT8 ONNX variants."""
from __future__ import annotations

import sys
sys.dont_write_bytecode = True

import argparse
import hashlib
import json
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import onnx
import torch
from onnxruntime.quantization import QuantType, quantize_dynamic
from onnxruntime.quantization.shape_inference import quant_pre_process
from transformers import AutoModelForSequenceClassification, AutoTokenizer

from eval_gate1 import eval_onnx_validation, eval_pytorch_validation, evaluate_gate1, load_core, DEFAULT_BUNDLE, DEFAULT_BASE_METRICS


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def export_and_quantize(
    *,
    checkpoint_dir: Path,
    bundle_dir: Path,
    out_dir: Path,
    run_id: str,
    quant_modes: tuple[str, ...] = ("matmul", "matmul_gather"),
    write_manifest_for: str | None = None,
    source_label: str | None = None,
    teacher_label: str = "BAAI/bge-reranker-v2-m3",
    skip_pt_eval: bool = False,
    skip_fp32_eval: bool = False,
) -> dict[str, Any]:
    out_dir.mkdir(parents=True, exist_ok=True)
    tok_dir = bundle_dir / "tokenizer"
    for fname in ("config.json", "sentencepiece.bpe.model", "special_tokens_map.json", "tokenizer.json", "tokenizer_config.json"):
        src_tok = tok_dir / fname
        if src_tok.is_file():
            shutil.copy2(src_tok, out_dir / fname)

    pt_tok = AutoTokenizer.from_pretrained(tok_dir, local_files_only=True)
    pt_model = AutoModelForSequenceClassification.from_pretrained(checkpoint_dir, local_files_only=True).cpu().eval()

    fp32_path = out_dir / "model-fp32.onnx"
    prep_path = out_dir / "model-fp32-prep.onnx"

    dummy = pt_tok(
        ["Đây là câu hỏi mẫu về luật giao thông đường bộ."],
        ["Điều 10 quy định về kinh doanh vận tải."],
        padding=True,
        truncation=True,
        max_length=384,
        return_tensors="pt",
    )
    torch.onnx.export(
        pt_model,
        (dummy["input_ids"], dummy["attention_mask"]),
        str(fp32_path),
        input_names=["input_ids", "attention_mask"],
        output_names=["logits"],
        dynamic_axes={
            "input_ids": {0: "batch", 1: "seq"},
            "attention_mask": {0: "batch", 1: "seq"},
            "logits": {0: "batch"},
        },
        opset_version=17,
        do_constant_folding=True,
    )
    onnx.checker.check_model(str(fp32_path))
    quant_pre_process(str(fp32_path), str(prep_path), skip_symbolic_shape=True)

    core = load_core(bundle_dir)
    validation = core.read_jsonl(bundle_dir / "validation.jsonl")
    roles = core.read_jsonl(bundle_dir / "validation-roles.jsonl")
    baseline_metrics = json.loads(DEFAULT_BASE_METRICS.read_text(encoding="utf-8"))["baseline"]

    pt_report: dict[str, Any] | None = None
    pt_scores: dict[tuple[str, str], float] | None = None
    if not skip_pt_eval:
        device = "cuda" if torch.cuda.is_available() else "cpu"
        pt_scores = core.predict_validation(pt_model.to(device), pt_tok, validation, {"max_length": 384}, device)
        pt_report = evaluate_gate1(
            run_id=f"{run_id}-pt",
            scores=pt_scores,
            validation=validation,
            roles=roles,
            core=core,
            baseline_metrics=baseline_metrics,
        )

    fp32_scores: dict[tuple[str, str], float] | None = None
    fp32_report: dict[str, Any] | None = None
    if not skip_fp32_eval:
        fp32_scores, fp32_lat = eval_onnx_validation(fp32_path, out_dir, validation, batch_size=4, threads=2)
        fp32_report = evaluate_gate1(
            run_id=f"{run_id}-fp32",
            scores=fp32_scores,
            validation=validation,
            roles=roles,
            core=core,
            baseline_metrics=baseline_metrics,
            ref_scores=pt_scores,
            latencies_ms=fp32_lat,
        )

    int8_reports: dict[str, Any] = {}
    mode_to_ops = {
        "matmul": (["MatMul"], out_dir / "model-int8-matmul.onnx"),
        "matmul_gather": (["MatMul", "Gather"], out_dir / "model-int8-mg.onnx"),
    }
    for mode in quant_modes:
        ops, target_path = mode_to_ops[mode]
        quantize_dynamic(
            str(prep_path),
            str(target_path),
            weight_type=QuantType.QInt8,
            per_channel=True,
            op_types_to_quantize=ops,
        )
        int8_scores, int8_lat = eval_onnx_validation(target_path, out_dir, validation, batch_size=4, threads=2)
        rep = evaluate_gate1(
            run_id=f"{run_id}-int8-{mode}",
            scores=int8_scores,
            validation=validation,
            roles=roles,
            core=core,
            baseline_metrics=baseline_metrics,
            ref_scores=fp32_scores,
            latencies_ms=int8_lat,
        )
        rep["size_mb"] = round(target_path.stat().st_size / (1024 * 1024), 2)
        rep["onnx_path"] = str(target_path)
        rep["sha256"] = sha256_file(target_path)
        int8_reports[mode] = rep

    if prep_path.exists():
        prep_path.unlink()

    if write_manifest_for is not None:
        chosen = mode_to_ops[write_manifest_for][1]
        final_int8 = out_dir / "model-int8.onnx"
        shutil.copy2(chosen, final_int8)
        tracked_files = [
            "config.json",
            "model-int8.onnx",
            "sentencepiece.bpe.model",
            "special_tokens_map.json",
            "tokenizer.json",
            "tokenizer_config.json",
        ]
        manifest = {
            "schema_version": "model-manifest-v1",
            "model_id": f"legal-reranker-{run_id}-int8",
            "created_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "model_file": "model-int8.onnx",
            "quantization": f"dynamic_qint8_per_channel_{write_manifest_for}_pre_processed",
            "source_checkpoint": source_label or str(checkpoint_dir),
            "teacher_model": teacher_label,
            "locked_test_read": False,
            "model_promoted": False,
            "test_open_authorized": False,
            "tokenizer_files": [f for f in tracked_files if f != "model-int8.onnx"],
            "files": [
                {
                    "path": fname,
                    "sha256": sha256_file(out_dir / fname),
                    "size_bytes": (out_dir / fname).stat().st_size,
                }
                for fname in tracked_files
            ],
        }
        (out_dir / "MANIFEST.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

    summary = {
        "run_id": run_id,
        "checkpoint": str(checkpoint_dir),
        "fp32_onnx_sha256": sha256_file(fp32_path),
        "pytorch": pt_report,
        "fp32_onnx": fp32_report,
        "int8_variants": int8_reports,
        "locked_test_read": False,
        "model_promoted": False,
    }
    (out_dir / "onnx_export_report.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return summary


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--checkpoint", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--bundle", type=Path, default=DEFAULT_BUNDLE)
    parser.add_argument("--modes", nargs="+", default=["matmul", "matmul_gather"], choices=("matmul", "matmul_gather"))
    parser.add_argument("--write-manifest-for", choices=("matmul", "matmul_gather"))
    parser.add_argument("--skip-pt-eval", action="store_true")
    parser.add_argument("--skip-fp32-eval", action="store_true")
    args = parser.parse_args()

    summary = export_and_quantize(
        checkpoint_dir=args.checkpoint,
        bundle_dir=args.bundle,
        out_dir=args.out_dir,
        run_id=args.run_id,
        quant_modes=tuple(args.modes),
        write_manifest_for=args.write_manifest_for,
        skip_pt_eval=args.skip_pt_eval,
        skip_fp32_eval=args.skip_fp32_eval,
    )
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
