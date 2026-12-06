"""Direction A3: Export PyTorch checkpoint -> FP32 ONNX -> INT8 ONNX, verify validation70 parity and CPU latency."""
from __future__ import annotations

import sys
sys.dont_write_bytecode = True

import argparse
import hashlib
import importlib.util
import json
import shutil
import statistics
import time
from pathlib import Path
from typing import Any

import numpy as np
import onnx
import onnxruntime as ort
import torch
from onnxruntime.quantization import QuantType, quantize_dynamic
from tokenizers import Tokenizer
from transformers import AutoModelForSequenceClassification, AutoTokenizer


def load_core(bundle: Path):
    spec = importlib.util.spec_from_file_location("frozen_core", bundle / "train431_learning_curve.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.verify_bundle(bundle)
    return module


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def spearman_corr(a: list[float], b: list[float]) -> float:
    def rankdata(x: list[float]) -> np.ndarray:
        order = np.argsort(x)
        ranks = np.empty(len(x), dtype=np.float64)
        ranks[order] = np.arange(len(x), dtype=np.float64)
        return ranks

    ra = rankdata(a)
    rb = rankdata(b)
    ra -= ra.mean()
    rb -= rb.mean()
    denom = float(np.sqrt((ra * ra).sum() * (rb * rb).sum()))
    return float((ra * rb).sum() / denom) if denom > 0 else 0.0


def diag_ranks(validation: list[dict[str, Any]], scores: dict[tuple[str, str], float]) -> dict[str, Any]:
    out = {}
    for qid in ("v3-val-007", "v3-val-026"):
        row = next(r for r in validation if str(r["query_id"]) == qid)
        ranked = sorted(
            row["candidates"],
            key=lambda c: (-float(scores[(qid, c["chunk_id"])]), int(c.get("rank", 10**9)), c["chunk_id"]),
        )
        fact_ranks: dict[int, int] = {}
        for idx, c in enumerate(ranked, 1):
            for fi in c.get("fully_supported_fact_indices", []):
                fact_ranks.setdefault(int(fi), idx)
        out[qid] = fact_ranks
    return out


def eval_ort_session(
    session: ort.InferenceSession,
    tokenizer: Tokenizer,
    validation: list[dict[str, Any]],
    *,
    batch_size: int = 16,
) -> tuple[dict[tuple[str, str], float], list[float]]:
    input_names = {i.name for i in session.get_inputs()}
    scores: dict[tuple[str, str], float] = {}
    latencies_ms: list[float] = []
    for row in validation:
        qid = str(row["query_id"])
        cands = row["candidates"]
        t0 = time.perf_counter()
        for start in range(0, len(cands), batch_size):
            batch = cands[start : start + batch_size]
            encs = tokenizer.encode_batch([(row["query"], c["passage"]) for c in batch])
            feed_all = {
                "input_ids": np.asarray([e.ids for e in encs], dtype=np.int64),
                "attention_mask": np.asarray([e.attention_mask for e in encs], dtype=np.int64),
                "token_type_ids": np.asarray([e.type_ids for e in encs], dtype=np.int64),
            }
            feed = {k: v for k, v in feed_all.items() if k in input_names}
            out = session.run(None, feed)[0].reshape(-1)
            for c, val in zip(batch, out, strict=True):
                scores[(qid, c["chunk_id"])] = float(val)
        latencies_ms.append((time.perf_counter() - t0) * 1000.0)
    return scores, latencies_ms


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--checkpoint", type=Path, required=True)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--baseline-int8", type=Path, default=Path("models/legal-reranker-int8/model-int8.onnx"))
    args = parser.parse_args()

    core = load_core(args.bundle)
    validation = core.read_jsonl(args.bundle / "validation.jsonl")
    roles = core.read_jsonl(args.bundle / "validation-roles.jsonl")

    args.out_dir.mkdir(parents=True, exist_ok=True)
    fp32_path = args.out_dir / "model-fp32.onnx"
    int8_path = args.out_dir / "model-int8.onnx"

    # Copy tokenizer assets matching models/legal-reranker-int8/
    for fname in ("config.json", "sentencepiece.bpe.model", "special_tokens_map.json", "tokenizer.json", "tokenizer_config.json"):
        src_tok = args.bundle / "tokenizer" / fname
        if src_tok.is_file():
            shutil.copy2(src_tok, args.out_dir / fname)

    pt_tok = AutoTokenizer.from_pretrained(args.bundle / "tokenizer", local_files_only=True)
    pt_model = AutoModelForSequenceClassification.from_pretrained(args.checkpoint, local_files_only=True).cpu().eval()

    # Export FP32 ONNX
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

    # Quantize dynamic INT8
    quantize_dynamic(str(fp32_path), str(int8_path), weight_type=QuantType.QInt8)

    # Evaluate PyTorch on validation70
    pt_scores = core.predict_validation(pt_model, pt_tok, validation, {"max_length": 384}, "cpu")
    pt_metrics = core.score_validation(validation, pt_scores, roles)

    # Evaluate FP32 & INT8 ONNX on validation70 with Rust Tokenizer + ORT CPU threads=2
    rust_tok = Tokenizer.from_file(str(args.out_dir / "tokenizer.json"))
    rust_tok.enable_truncation(max_length=384)
    rust_tok.enable_padding(pad_id=1, pad_token="<pad>")

    def make_sess(p: Path) -> ort.InferenceSession:
        opts = ort.SessionOptions()
        opts.intra_op_num_threads = 2
        opts.inter_op_num_threads = 1
        opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
        return ort.InferenceSession(str(p), sess_options=opts, providers=["CPUExecutionProvider"])

    fp32_scores, fp32_lat = eval_ort_session(make_sess(fp32_path), rust_tok, validation, batch_size=4)
    int8_scores, int8_lat = eval_ort_session(make_sess(int8_path), rust_tok, validation, batch_size=4)
    base_int8_scores, base_int8_lat = eval_ort_session(make_sess(args.baseline_int8), rust_tok, validation, batch_size=4)

    fp32_metrics = core.score_validation(validation, fp32_scores, roles)
    int8_metrics = core.score_validation(validation, int8_scores, roles)
    base_int8_metrics = core.score_validation(validation, base_int8_scores, roles)

    def parity(ref: dict[tuple[str, str], float], test: dict[tuple[str, str], float]) -> dict[str, Any]:
        keys = sorted(ref)
        diffs = [abs(ref[k] - test[k]) for k in keys]
        spearmans = []
        top1_eq = []
        top10_jacc = []
        for row in validation:
            qid = str(row["query_id"])
            cids = [c["chunk_id"] for c in row["candidates"]]
            r_vals = [ref[(qid, cid)] for cid in cids]
            t_vals = [test[(qid, cid)] for cid in cids]
            spearmans.append(spearman_corr(r_vals, t_vals))
            r_order = [cids[i] for i in sorted(range(len(cids)), key=lambda i: -r_vals[i])]
            t_order = [cids[i] for i in sorted(range(len(cids)), key=lambda i: -t_vals[i])]
            top1_eq.append(int(r_order[0] == t_order[0]))
            top10_jacc.append(len(set(r_order[:10]) & set(t_order[:10])) / len(set(r_order[:10]) | set(t_order[:10])))
        return {
            "max_abs_logit_diff": max(diffs),
            "mean_abs_logit_diff": statistics.mean(diffs),
            "min_spearman": min(spearmans),
            "mean_spearman": statistics.mean(spearmans),
            "top1_agreement": statistics.mean(top1_eq),
            "mean_top10_jaccard": statistics.mean(top10_jacc),
        }

    gate = core.choose_validation_winner(
        base_int8_metrics,
        [{"run_id": "candidate-int8", "train_query_count": 431, "epoch": 1, "metrics": int8_metrics}],
    )

    report = {
        "schema": "train431-p5-a3-onnx-parity-v1",
        "checkpoint": str(args.checkpoint),
        "fp32_onnx_sha256": sha256_file(fp32_path),
        "int8_onnx_sha256": sha256_file(int8_path),
        "int8_size_mb": round(int8_path.stat().st_size / (1024 * 1024), 2),
        "baseline_int8_sha256": sha256_file(args.baseline_int8),
        "pytorch_macro": pt_metrics["macro"],
        "fp32_onnx_macro": fp32_metrics["macro"],
        "int8_onnx_macro": int8_metrics["macro"],
        "baseline_int8_macro": base_int8_metrics["macro"],
        "parity_pt_vs_fp32": parity(pt_scores, fp32_scores),
        "parity_pt_vs_int8": parity(pt_scores, int8_scores),
        "diag_ranks_int8": diag_ranks(validation, int8_scores),
        "diag_ranks_baseline_int8": diag_ranks(validation, base_int8_scores),
        "role_group_gate_int8_vs_base": gate,
        "cpu_latency_50cands_ms": {
            "baseline_int8_p50": round(statistics.median(base_int8_lat), 2),
            "baseline_int8_p95": round(sorted(base_int8_lat)[int(0.95 * len(base_int8_lat))], 2),
            "candidate_int8_p50": round(statistics.median(int8_lat), 2),
            "candidate_int8_p95": round(sorted(int8_lat)[int(0.95 * len(int8_lat))], 2),
        },
        "locked_test_read": False,
        "model_promoted": False,
    }
    (args.out_dir / "onnx_parity_report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
