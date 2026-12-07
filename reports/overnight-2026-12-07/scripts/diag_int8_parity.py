import importlib.util
import json
from pathlib import Path
import numpy as np
import onnxruntime as ort
from tokenizers import Tokenizer
from transformers import AutoTokenizer

bundle = Path("reports/train431-learning-curve-v1/01-harness-preflight/bundle-v5")
spec = importlib.util.spec_from_file_location("frozen_core", bundle / "train431_learning_curve.py")
core = importlib.util.module_from_spec(spec)
spec.loader.exec_module(core)
val = core.read_jsonl(bundle / "validation.jsonl")
roles = core.read_jsonl(bundle / "validation-roles.jsonl")

pt_tok = AutoTokenizer.from_pretrained(bundle / "tokenizer", local_files_only=True)
rust_tok = Tokenizer.from_file(str(bundle / "tokenizer/tokenizer.json"))
rust_tok.enable_truncation(max_length=384)
rust_tok.enable_padding(pad_id=1, pad_token="<pad>")

# Check token parity on first 5 queries (batched)
mismatches = 0
for row in val[:10]:
    cands = row["candidates"][:4]
    pt_ids = pt_tok([row["query"]] * 4, [c["passage"] for c in cands], padding=True, truncation=True, max_length=384)["input_ids"]
    r_ids = [e.ids for e in rust_tok.encode_batch([(row["query"], c["passage"]) for c in cands])]
    if pt_ids != r_ids:
        mismatches += 1
        if mismatches == 1:
            print("Sample mismatch len:", len(pt_ids[0]), len(r_ids[0]))
print("Batch token mismatches in first 10 queries:", mismatches)

# Test baseline INT8 with AutoTokenizer!
opts = ort.SessionOptions()
opts.intra_op_num_threads = 2
opts.inter_op_num_threads = 1
sess = ort.InferenceSession("models/legal-reranker-int8/model-int8.onnx", sess_options=opts, providers=["CPUExecutionProvider"])
in_names = {i.name for i in sess.get_inputs()}
print("Baseline INT8 inputs:", in_names)

scores_pt_tok = {}
for row in val:
    qid = str(row["query_id"])
    cands = row["candidates"]
    for start in range(0, len(cands), 16):
        batch = cands[start:start+16]
        enc = pt_tok([row["query"]]*len(batch), [c["passage"] for c in batch], padding=True, truncation=True, max_length=384, return_tensors="np")
        feed = {k: v.astype(np.int64) for k, v in enc.items() if k in in_names}
        out = sess.run(None, feed)[0].reshape(-1)
        for c, v in zip(batch, out):
            scores_pt_tok[(qid, c["chunk_id"])] = float(v)

m = core.score_validation(val, scores_pt_tok, roles)
print("Baseline INT8 with AutoTokenizer macro:", m["macro"])

# Also test candidate FP32 vs INT8 with AutoTokenizer
cand_sess = ort.InferenceSession("reports/overnight-2026-12-07/candidate-onnx/model-int8.onnx", sess_options=opts, providers=["CPUExecutionProvider"])
in_names2 = {i.name for i in cand_sess.get_inputs()}
scores_cand = {}
for row in val:
    qid = str(row["query_id"])
    cands = row["candidates"]
    for start in range(0, len(cands), 16):
        batch = cands[start:start+16]
        enc = pt_tok([row["query"]]*len(batch), [c["passage"] for c in batch], padding=True, truncation=True, max_length=384, return_tensors="np")
        feed = {k: v.astype(np.int64) for k, v in enc.items() if k in in_names2}
        out = cand_sess.run(None, feed)[0].reshape(-1)
        for c, v in zip(batch, out):
            scores_cand[(qid, c["chunk_id"])] = float(v)
m2 = core.score_validation(val, scores_cand, roles)
print("Candidate INT8 with AutoTokenizer macro:", m2["macro"])
