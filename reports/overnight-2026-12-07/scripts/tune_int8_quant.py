"""Test INT8 quantization options on A1_3_sharper_distill-epoch1 FP32 ONNX for high PyTorch parity."""
from __future__ import annotations

import sys
sys.dont_write_bytecode = True

import importlib.util
import json
import statistics
import time
from pathlib import Path

import numpy as np
import onnx
import onnxruntime as ort
from onnxruntime.quantization import QuantType, quantize_dynamic
from onnxruntime.quantization.shape_inference import quant_pre_process
from tokenizers import Tokenizer

BUNDLE = Path("reports/train431-learning-curve-v1/01-harness-preflight/bundle-v5")
OUT_DIR = Path("reports/overnight-2026-12-07/candidate-onnx")
FP32 = OUT_DIR / "model-fp32.onnx"
PT_SCORES_PATH = Path("reports/overnight-2026-12-07/colab-p5/runs_extracted/A1_3_sharper_distill/A1_3_sharper_distill-epoch1/validation-scores.jsonl")


def load_core():
    spec = importlib.util.spec_from_file_location("frozen_core", BUNDLE / "train431_learning_curve.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def main() -> None:
    core = load_core()
    validation = core.read_jsonl(BUNDLE / "validation.jsonl")
    roles = core.read_jsonl(BUNDLE / "validation-roles.jsonl")

    pt_scores = {
        (str(r["query_id"]), r["chunk_id"]): float(r["score"])
        for r in map(json.loads, PT_SCORES_PATH.read_text(encoding="utf-8").splitlines())
        if r
    }

    # Inspect MatMul nodes in FP32 ONNX
    model = onnx.load(str(FP32))
    matmuls = [n.name for n in model.graph.node if n.op_type in {"MatMul", "Gemm"}]
    print("Total MatMul/Gemm nodes:", len(matmuls), "Tail:", matmuls[-6:])

    pre_path = OUT_DIR / "model-fp32-prep.onnx"
    quant_pre_process(str(FP32), str(pre_path), skip_symbolic_shape=True)

    rust_tok = Tokenizer.from_file(str(OUT_DIR / "tokenizer.json"))
    rust_tok.enable_truncation(max_length=384)
    rust_tok.enable_padding(pad_id=1, pad_token="<pad>")

    def eval_path(p: Path, label: str):
        opts = ort.SessionOptions()
        opts.intra_op_num_threads = 2
        opts.inter_op_num_threads = 1
        opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
        sess = ort.InferenceSession(str(p), sess_options=opts, providers=["CPUExecutionProvider"])
        in_names = {i.name for i in sess.get_inputs()}
        scores = {}
        lats = []
        for row in validation:
            qid = str(row["query_id"])
            cands = row["candidates"]
            t0 = time.perf_counter()
            for start in range(0, len(cands), 16):
                batch = cands[start : start + 16]
                encs = rust_tok.encode_batch([(row["query"], c["passage"]) for c in batch])
                feed_all = {
                    "input_ids": np.asarray([e.ids for e in encs], dtype=np.int64),
                    "attention_mask": np.asarray([e.attention_mask for e in encs], dtype=np.int64),
                    "token_type_ids": np.asarray([e.type_ids for e in encs], dtype=np.int64),
                }
                feed = {k: v for k, v in feed_all.items() if k in in_names}
                out = sess.run(None, feed)[0].reshape(-1)
                for c, val in zip(batch, out, strict=True):
                    scores[(qid, c["chunk_id"])] = float(val)
            lats.append((time.perf_counter() - t0) * 1000.0)
        metrics = core.score_validation(validation, scores, roles)
        diffs = [abs(pt_scores[k] - scores[k]) for k in pt_scores]
        top1_eq = []
        for row in validation:
            qid = str(row["query_id"])
            cids = [c["chunk_id"] for c in row["candidates"]]
            r_top = max(cids, key=lambda cid: pt_scores[(qid, cid)])
            t_top = max(cids, key=lambda cid: scores[(qid, cid)])
            top1_eq.append(int(r_top == t_top))
        p95 = sorted(lats)[int(0.95 * len(lats))]
        print(
            f"[{label}] size={p.stat().st_size/(1024*1024):.1f}MB "
            f"MRR={metrics['macro']['mrr10']:.4f} nDCG={metrics['macro']['ndcg10']:.4f} "
            f"AllFact={metrics['macro']['all_fact_coverage10']:.4f} "
            f"max_diff={max(diffs):.4f} mean_diff={statistics.mean(diffs):.4f} "
            f"top1_agree={statistics.mean(top1_eq):.4f} p50={statistics.median(lats):.1f}ms p95={p95:.1f}ms"
        )
        return metrics, scores

    # Variant 1: pre-processed + per_channel=True + QUInt8
    v1 = OUT_DIR / "model-int8-v1.onnx"
    quantize_dynamic(str(pre_path), str(v1), weight_type=QuantType.QUInt8, per_channel=True, op_types_to_quantize=["MatMul", "Gemm"])
    eval_path(v1, "prep+per_chan+QUInt8")

    # Variant 2: pre-processed + per_channel=True + QInt8 + exclude classifier
    v2 = OUT_DIR / "model-int8-v2.onnx"
    exclude = [n for n in matmuls if "classifier" in n]
    quantize_dynamic(str(pre_path), str(v2), weight_type=QuantType.QInt8, per_channel=True, nodes_to_exclude=exclude, op_types_to_quantize=["MatMul", "Gemm"])
    eval_path(v2, "prep+per_chan+QInt8+no_cls")

    # Variant 3: pre-processed + per_channel=True + QUInt8 + exclude classifier + layer 11
    v3 = OUT_DIR / "model-int8-v3.onnx"
    exclude3 = [n for n in matmuls if "classifier" in n or "layer.11" in n]
    quantize_dynamic(str(pre_path), str(v3), weight_type=QuantType.QUInt8, per_channel=True, nodes_to_exclude=exclude3, op_types_to_quantize=["MatMul", "Gemm"])
    eval_path(v3, "prep+per_chan+QUInt8+no_cls_l11")


if __name__ == "__main__":
    main()
