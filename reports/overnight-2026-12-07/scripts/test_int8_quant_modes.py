import importlib.util
import json
import statistics
import time
from pathlib import Path

import numpy as np
import onnxruntime as ort
from onnxruntime.quantization import QuantType, quantize_dynamic
from onnxruntime.quantization.shape_inference import quant_pre_process
from tokenizers import Tokenizer
from transformers import AutoTokenizer

bundle = Path("reports/train431-learning-curve-v1/01-harness-preflight/bundle-v5")
out_dir = Path("reports/overnight-2026-12-07/candidate-onnx")
spec = importlib.util.spec_from_file_location("frozen_core", bundle / "train431_learning_curve.py")
core = importlib.util.module_from_spec(spec)
spec.loader.exec_module(core)
val = core.read_jsonl(bundle / "validation.jsonl")
roles = core.read_jsonl(bundle / "validation-roles.jsonl")

pt_tok = AutoTokenizer.from_pretrained(bundle / "tokenizer", local_files_only=True)
rust_tok = Tokenizer.from_file(str(out_dir / "tokenizer.json"))
rust_tok.enable_truncation(max_length=384)
rust_tok.enable_padding(pad_id=1, pad_token="<pad>")

# 1. Check all 70 queries for ANY token mismatch between AutoTokenizer and rust_tok at bs=4
mismatches = 0
for row in val:
    cands = row["candidates"]
    for s in range(0, len(cands), 4):
        b = cands[s : s + 4]
        pt_ids = pt_tok([row["query"]] * len(b), [c["passage"] for c in b], padding=True, truncation=True, max_length=384)["input_ids"]
        r_ids = [e.ids for e in rust_tok.encode_batch([(row["query"], c["passage"]) for c in b])]
        if pt_ids != r_ids:
            mismatches += 1
print("Total bs=4 batch token mismatches across 70 queries:", mismatches, flush=True)

# 2. Pre-process FP32 ONNX and quantize with per_channel=True, op_types_to_quantize=['MatMul']
fp32_path = out_dir / "model-fp32.onnx"
prep_path = out_dir / "model-fp32-prep.onnx"
int8_pc_path = out_dir / "model-int8-perchannel.onnx"
quant_pre_process(str(fp32_path), str(prep_path), skip_symbolic_shape=True)
quantize_dynamic(
    str(prep_path),
    str(int8_pc_path),
    weight_type=QuantType.QInt8,
    per_channel=True,
    op_types_to_quantize=["MatMul"],
)
print("Built per-channel MatMul-only INT8:", round(int8_pc_path.stat().st_size / (1024 * 1024), 2), "MB", flush=True)

def make_sess(p: Path) -> ort.InferenceSession:
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = 2
    opts.inter_op_num_threads = 1
    opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
    return ort.InferenceSession(str(p), sess_options=opts, providers=["CPUExecutionProvider"])

def eval_rust(sess: ort.InferenceSession, bs: int = 4):
    in_names = {i.name for i in sess.get_inputs()}
    scores = {}
    lats = []
    for row in val:
        qid = str(row["query_id"])
        cands = row["candidates"]
        t0 = time.perf_counter()
        for s in range(0, len(cands), bs):
            b = cands[s : s + bs]
            encs = rust_tok.encode_batch([(row["query"], c["passage"]) for c in b])
            feed = {k: v for k, v in {
                "input_ids": np.asarray([e.ids for e in encs], dtype=np.int64),
                "attention_mask": np.asarray([e.attention_mask for e in encs], dtype=np.int64),
            }.items() if k in in_names}
            out = sess.run(None, feed)[0].reshape(-1)
            for c, v in zip(b, out):
                scores[(qid, c["chunk_id"])] = float(v)
        lats.append((time.perf_counter() - t0) * 1000.0)
    return scores, lats

pt_ref_path = Path("reports/overnight-2026-12-07/colab-p5/runs_extracted/A1_3_sharper_distill/A1_3_sharper_distill-epoch1/validation-scores.jsonl")
fp32_scores = {(str(r["query_id"]), r["chunk_id"]): float(r["score"]) for r in map(json.loads, pt_ref_path.read_text(encoding="utf-8").splitlines()) if r}
pc_scores, pc_lats = eval_rust(make_sess(int8_pc_path), bs=4)

fp32_m = core.score_validation(val, fp32_scores, roles)
pc_m = core.score_validation(val, pc_scores, roles)
diffs = [abs(fp32_scores[k] - pc_scores[k]) for k in fp32_scores]

print("FP32 (rust_tok bs=4) macro:", fp32_m["macro"], flush=True)
print("INT8-perchannel (rust_tok bs=4) macro:", pc_m["macro"], flush=True)
print("max_abs_diff:", max(diffs), "mean_abs_diff:", statistics.mean(diffs), flush=True)
print("INT8-perchannel P50/P95 ms (50 cands):", round(statistics.median(pc_lats), 2), round(sorted(pc_lats)[int(0.95*len(pc_lats))], 2), flush=True)
