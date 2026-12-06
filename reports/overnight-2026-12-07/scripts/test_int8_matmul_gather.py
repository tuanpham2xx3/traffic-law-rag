import importlib.util
import json
import shutil
import statistics
import time
from pathlib import Path

import numpy as np
import onnxruntime as ort
from onnxruntime.quantization import QuantType, quantize_dynamic
from tokenizers import Tokenizer

bundle = Path("reports/train431-learning-curve-v1/01-harness-preflight/bundle-v5")
out_dir = Path("reports/overnight-2026-12-07/candidate-onnx")
spec = importlib.util.spec_from_file_location("frozen_core", bundle / "train431_learning_curve.py")
core = importlib.util.module_from_spec(spec)
spec.loader.exec_module(core)
val = core.read_jsonl(bundle / "validation.jsonl")
roles = core.read_jsonl(bundle / "validation-roles.jsonl")

rust_tok = Tokenizer.from_file(str(out_dir / "tokenizer.json"))
rust_tok.enable_truncation(max_length=384)
rust_tok.enable_padding(pad_id=1, pad_token="<pad>")

prep_path = out_dir / "model-fp32-prep.onnx"
int8_mg_path = out_dir / "model-int8-mg.onnx"
quantize_dynamic(
    str(prep_path),
    str(int8_mg_path),
    weight_type=QuantType.QInt8,
    per_channel=True,
    op_types_to_quantize=["MatMul", "Gather"],
)
size_mb = round(int8_mg_path.stat().st_size / (1024 * 1024), 2)
print("Built per-channel MatMul+Gather INT8:", size_mb, "MB", flush=True)

opts = ort.SessionOptions()
opts.intra_op_num_threads = 2
opts.inter_op_num_threads = 1
opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
sess = ort.InferenceSession(str(int8_mg_path), sess_options=opts, providers=["CPUExecutionProvider"])
in_names = {i.name for i in sess.get_inputs()}

scores = {}
lats = []
for row in val:
    qid = str(row["query_id"])
    cands = row["candidates"]
    t0 = time.perf_counter()
    for s in range(0, len(cands), 4):
        b = cands[s : s + 4]
        encs = rust_tok.encode_batch([(row["query"], c["passage"]) for c in b])
        feed = {k: v for k, v in {
            "input_ids": np.asarray([e.ids for e in encs], dtype=np.int64),
            "attention_mask": np.asarray([e.attention_mask for e in encs], dtype=np.int64),
        }.items() if k in in_names}
        out = sess.run(None, feed)[0].reshape(-1)
        for c, v in zip(b, out):
            scores[(qid, c["chunk_id"])] = float(v)
    lats.append((time.perf_counter() - t0) * 1000.0)

pt_ref_path = Path("reports/overnight-2026-12-07/colab-p5/runs_extracted/A1_3_sharper_distill/A1_3_sharper_distill-epoch1/validation-scores.jsonl")
fp32_scores = {(str(r["query_id"]), r["chunk_id"]): float(r["score"]) for r in map(json.loads, pt_ref_path.read_text(encoding="utf-8").splitlines()) if r}

# Compare against PyTorch baseline (frozen base-model)
base_pt_path = Path("reports/train431-learning-curve-v1/anchoring-v1/colab-result-2026-12-04/extracted/anchored-runs/runs.json")
base_pt_metrics = json.loads(base_pt_path.read_text(encoding="utf-8"))["baseline"]

cand_metrics = core.score_validation(val, scores, roles)
gate = core.choose_validation_winner(
    base_pt_metrics,
    [{"run_id": "A1_3_epoch1_int8_mg", "train_query_count": 431, "epoch": 1, "metrics": cand_metrics}],
)

diffs = [abs(fp32_scores[k] - scores[k]) for k in fp32_scores]

def diag_ranks(rows, sc):
    res = {}
    for qid in ("v3-val-007", "v3-val-026"):
        r = next(x for x in rows if str(x["query_id"]) == qid)
        ranked = sorted(r["candidates"], key=lambda c: (-float(sc[(qid, c["chunk_id"])]), int(c.get("rank", 10**9)), c["chunk_id"]))
        fr = {}
        for idx, c in enumerate(ranked, 1):
            for fi in c.get("fully_supported_fact_indices", []):
                fr.setdefault(int(fi), idx)
        res[qid] = fr
    return res

spearmans = []
top1_eq = []
top10_jacc = []
for row in val:
    qid = str(row["query_id"])
    cids = [c["chunk_id"] for c in row["candidates"]]
    rv = np.array([fp32_scores[(qid, cid)] for cid in cids])
    tv = np.array([scores[(qid, cid)] for cid in cids])
    rr = np.argsort(np.argsort(rv)).astype(np.float64)
    tr = np.argsort(np.argsort(tv)).astype(np.float64)
    rr -= rr.mean(); tr -= tr.mean()
    spearmans.append(float((rr * tr).sum() / np.sqrt((rr * rr).sum() * (tr * tr).sum())))
    ro = [cids[i] for i in np.argsort(-rv)]
    to = [cids[i] for i in np.argsort(-tv)]
    top1_eq.append(int(ro[0] == to[0]))
    top10_jacc.append(len(set(ro[:10]) & set(to[:10])) / len(set(ro[:10]) | set(to[:10])))

out_report = {
    "size_mb": size_mb,
    "macro": cand_metrics["macro"],
    "gate_vs_pytorch_baseline": {k: v for k, v in gate.items() if k != "winner"},
    "winner_summary": {k: v for k, v in (gate.get("winner") or {}).items() if k != "delta_ci95"},
    "delta_ci95": {k: v for k, v in ((gate.get("winner") or {}).get("delta_ci95") or {}).items() if k != "bootstrap_samples"},
    "diag_ranks": diag_ranks(val, scores),
    "parity_vs_fp32": {
        "max_abs_diff": max(diffs),
        "mean_abs_diff": statistics.mean(diffs),
        "min_spearman": min(spearmans),
        "mean_spearman": statistics.mean(spearmans),
        "top1_agreement": statistics.mean(top1_eq),
        "mean_top10_jaccard": statistics.mean(top10_jacc),
    },
    "cpu_latency_50cands_ms": {
        "p50": round(statistics.median(lats), 2),
        "p95": round(sorted(lats)[int(0.95 * len(lats))], 2),
    },
}
(out_dir / "int8_mg_report.json").write_text(json.dumps(out_report, indent=2) + "\n", encoding="utf-8")
print(json.dumps(out_report, indent=2), flush=True)
