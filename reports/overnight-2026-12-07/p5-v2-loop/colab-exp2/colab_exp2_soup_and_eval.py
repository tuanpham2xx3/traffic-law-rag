"""WiSE-FT soup + Gate 1 ONNX INT8 + Gate 2 Expanded90/P4/Unseen Slang evaluator on Colab VM."""
from __future__ import annotations

import sys
sys.dont_write_bytecode = True

import argparse
import gc
import hashlib
import inspect
import json
import os
import shutil
import subprocess
from pathlib import Path
from typing import Any

import onnx
import torch
from onnxruntime.quantization import QuantType, quantize_dynamic
from onnxruntime.quantization.shape_inference import quant_pre_process
from transformers import AutoModelForSequenceClassification, AutoTokenizer


REPO_ROOT = Path("/content/exp2/repo")
SCRIPTS_DIR = REPO_ROOT / "reports" / "overnight-2026-12-07" / "p5-v2-loop" / "scripts"
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from eval_gate1 import DEFAULT_BASE_METRICS, evaluate_gate1, load_core  # noqa: E402


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def predict_validation_fast(model: Any, tokenizer: Any, validation: list[dict[str, Any]], device: str, batch_size: int = 16) -> dict[tuple[str, str], float]:
    model.eval()
    score_map: dict[tuple[str, str], float] = {}
    with torch.inference_mode():
        for row in validation:
            candidates = row["candidates"]
            qid = str(row["query_id"])
            for start in range(0, len(candidates), batch_size):
                batch = candidates[start : start + batch_size]
                encoded = tokenizer(
                    [row["query"]] * len(batch),
                    [x["passage"] for x in batch],
                    padding=True,
                    truncation=True,
                    max_length=384,
                    return_tensors="pt",
                ).to(device)
                logits = model(**encoded).logits.reshape(-1).float().cpu().tolist()
                for item, score in zip(batch, logits):
                    score_map[(qid, item["chunk_id"])] = float(score)
    return score_map


def interpolate_state_dicts(sd_a: dict[str, torch.Tensor], sd_b: dict[str, torch.Tensor], lam: float) -> dict[str, torch.Tensor]:
    if set(sd_a) != set(sd_b):
        raise ValueError(f"State dict key mismatch: {set(sd_a) ^ set(sd_b)}")
    soup_sd: dict[str, torch.Tensor] = {}
    for k in sd_a:
        ta, tb = sd_a[k], sd_b[k]
        if torch.is_floating_point(ta):
            soup_sd[k] = ((1.0 - lam) * ta.float() + lam * tb.float()).to(ta.dtype)
        else:
            soup_sd[k] = ta.clone()
    return soup_sd


def export_matmul_int8_local_tok(
    *,
    checkpoint_dir: Path,
    out_dir: Path,
    run_id: str,
    bundle_dir: Path,
    core: Any,
    validation: list[dict[str, Any]],
    roles: list[dict[str, Any]],
    baseline_metrics: dict[str, Any],
) -> dict[str, Any]:
    """Export PyTorch checkpoint -> FP32 ONNX -> MatMul-only INT8 ONNX using checkpoint's own tokenizer."""
    from eval_gate1 import eval_onnx_validation

    out_dir.mkdir(parents=True, exist_ok=True)
    # Copy tokenizer artifacts from checkpoint_dir (works for both mMiniLMv2 and custom backbones!)
    tok_src = checkpoint_dir if (checkpoint_dir / "tokenizer.json").is_file() else (bundle_dir / "tokenizer")
    for fname in ("config.json", "sentencepiece.bpe.model", "special_tokens_map.json", "tokenizer.json", "tokenizer_config.json"):
        src = tok_src / fname
        if src.is_file():
            shutil.copy2(src, out_dir / fname)

    pt_tok = AutoTokenizer.from_pretrained(tok_src, local_files_only=True)
    pt_model = AutoModelForSequenceClassification.from_pretrained(checkpoint_dir, local_files_only=True).cpu().eval()

    fp32_path = out_dir / "model-fp32.onnx"
    prep_path = out_dir / "model-fp32-prep.onnx"
    int8_path = out_dir / "model-int8-matmul.onnx"

    dummy = pt_tok(
        ["Đây là câu hỏi mẫu về luật giao thông đường bộ."],
        ["Điều 10 quy định về kinh doanh vận tải."],
        padding=True,
        truncation=True,
        max_length=384,
        return_tensors="pt",
    )
    input_names = [k for k in ("input_ids", "attention_mask", "token_type_ids") if k in dummy]
    input_tuple = tuple(dummy[k] for k in input_names)
    dynamic_axes = {k: {0: "batch", 1: "seq"} for k in input_names}
    dynamic_axes["logits"] = {0: "batch"}

    export_kwargs: dict[str, Any] = {
        "input_names": input_names,
        "output_names": ["logits"],
        "dynamic_axes": dynamic_axes,
        "opset_version": 17,
        "do_constant_folding": True,
    }
    if "dynamo" in inspect.signature(torch.onnx.export).parameters:
        export_kwargs["dynamo"] = False

    torch.onnx.export(
        pt_model,
        input_tuple,
        str(fp32_path),
        **export_kwargs,
    )
    del pt_model
    gc.collect()
    onnx.checker.check_model(str(fp32_path))
    quant_pre_process(str(fp32_path), str(prep_path), skip_symbolic_shape=True)
    quantize_dynamic(
        str(prep_path),
        str(int8_path),
        weight_type=QuantType.QInt8,
        per_channel=True,
        op_types_to_quantize=["MatMul"],
    )
    if prep_path.exists():
        prep_path.unlink()

    int8_scores, int8_lat = eval_onnx_validation(int8_path, out_dir, validation, batch_size=4, threads=2)
    rep = evaluate_gate1(
        run_id=f"{run_id}-int8-matmul",
        scores=int8_scores,
        validation=validation,
        roles=roles,
        core=core,
        baseline_metrics=baseline_metrics,
        latencies_ms=int8_lat,
    )
    rep["size_mb"] = round(int8_path.stat().st_size / (1024 * 1024), 2)
    rep["onnx_path"] = str(int8_path)
    rep["sha256"] = sha256_file(int8_path)
    (out_dir / "gate1_int8_report.json").write_text(json.dumps(rep, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    # Remove FP32 ONNX after quantization to save disk space
    if fp32_path.exists():
        fp32_path.unlink()
    return rep


def run_gate2_subprocess(model_path: Path, out_dir: Path, *, full: bool = False) -> dict[str, Any]:
    out_dir.mkdir(parents=True, exist_ok=True)
    cmd = [
        sys.executable,
        "-B",
        str(SCRIPTS_DIR / "eval_gate2.py"),
        "--model-path",
        str(model_path),
        "--output",
        str(out_dir),
    ]
    if not full:
        cmd.extend(["--skip-v83", "--skip-load-test"])
    env = dict(os.environ)
    env["PYTHONPATH"] = f"{REPO_ROOT}:{SCRIPTS_DIR}"
    env["ORT_NUM_THREADS"] = "2"
    print(f"RUN Gate2 ({'FULL' if full else 'FAST'}): {model_path.parent.name}", flush=True)
    proc = subprocess.run(cmd, cwd=str(REPO_ROOT), env=env, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"Gate2 failed rc={proc.returncode} for {model_path}")
    summary = json.loads((out_dir / "summary.json").read_text(encoding="utf-8"))
    return summary["gate2"]


def build_soups(
    *,
    bundle_dir: Path,
    r1_dir: Path,
    runs_dir: Path,
    soup_out_dir: Path,
    core: Any,
    validation: list[dict[str, Any]],
    roles: list[dict[str, Any]],
    baseline_metrics: dict[str, Any],
    run_names: list[str],
) -> list[dict[str, Any]]:
    device = "cuda" if torch.cuda.is_available() else "cpu"
    tok = AutoTokenizer.from_pretrained(bundle_dir / "tokenizer", local_files_only=True)
    base_model = AutoModelForSequenceClassification.from_pretrained(bundle_dir / "base-model", local_files_only=True)
    base_sd = {k: v.cpu().clone() for k, v in base_model.state_dict().items()}
    r1_model = AutoModelForSequenceClassification.from_pretrained(r1_dir, local_files_only=True)
    r1_sd = {k: v.cpu().clone() for k, v in r1_model.state_dict().items()}
    del r1_model
    eval_model = base_model.to(device).eval()

    soup_results: list[dict[str, Any]] = []
    soup_out_dir.mkdir(parents=True, exist_ok=True)

    for rname in run_names:
        rdir = runs_dir / rname
        if not rdir.is_dir():
            continue
        # Pick last epoch and highest-MRR epoch for souping
        ep_summaries = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(rdir.glob("*/summary.json"))]
        if not ep_summaries:
            continue
        cand_epochs: dict[str, Path] = {}
        last_ep = max(ep_summaries, key=lambda x: int(x["epoch"]))
        cand_epochs[last_ep["run_id"]] = rdir / last_ep["run_id"] / "checkpoint"
        best_val = max(ep_summaries, key=lambda x: float(x["macro"]["mrr10"]) + float(x["macro"]["ndcg10"]))
        cand_epochs[best_val["run_id"]] = rdir / best_val["run_id"] / "checkpoint"

        for src_id, ckpt_path in cand_epochs.items():
            ft_model = AutoModelForSequenceClassification.from_pretrained(ckpt_path, local_files_only=True)
            ft_sd = {k: v.cpu().clone() for k, v in ft_model.state_dict().items()}
            del ft_model
            gc.collect()

            anchors = [("r1", r1_sd, [0.35, 0.50, 0.65, 0.80])]
            if "E1_" in src_id:
                anchors.append(("base", base_sd, [0.55, 0.70, 0.85]))

            for anchor_name, anchor_sd, lambdas in anchors:
                for lam in lambdas:
                    soup_id = f"soup-{src_id}-to-{anchor_name}-lam{int(round(lam * 100)):02d}"
                    # lam is weight on ft_sd: (1-lam)*anchor + lam*ft
                    soup_sd = interpolate_state_dicts(anchor_sd, ft_sd, lam)
                    eval_model.load_state_dict(soup_sd, strict=True)
                    scores = predict_validation_fast(eval_model, tok, validation, device, batch_size=16)
                    rep = evaluate_gate1(
                        run_id=soup_id,
                        scores=scores,
                        validation=validation,
                        roles=roles,
                        core=core,
                        baseline_metrics=baseline_metrics,
                    )
                    rep["anchor"] = anchor_name
                    rep["lambda_ft"] = lam
                    rep["source_run_id"] = src_id
                    rep["source_ckpt"] = str(ckpt_path)
                    rep["checkpoint_dir"] = None
                    del soup_sd
                    soup_results.append(rep)
                    m = rep["macro"]
                    print(
                        f"  [SOUP {soup_id}] gate1={rep['gate1_pass']} MRR={m['mrr10']:.4f} nDCG={m['ndcg10']:.4f} Drops={len(rep['role_group_drops'])}",
                        flush=True,
                    )
                    gc.collect()
                    if torch.cuda.is_available():
                        torch.cuda.empty_cache()

    del eval_model, base_sd, r1_sd
    gc.collect()
    if torch.cuda.is_available():
        torch.cuda.empty_cache()
    return soup_results


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--work-dir", type=Path, default=Path("/content/exp2"))
    parser.add_argument("--run-names", nargs="+", required=True)
    parser.add_argument("--skip-soup", action="store_true")
    parser.add_argument("--max-gate2", type=int, default=8)
    args = parser.parse_args()

    bundle_dir = REPO_ROOT / "reports" / "train431-learning-curve-v1" / "01-harness-preflight" / "bundle-v5"
    r1_dir = args.work_dir / "r1_warmstart"
    runs_dir = args.work_dir / "runs"
    soup_dir = args.work_dir / "soups"
    onnx_dir = args.work_dir / "onnx"
    gate2_dir = args.work_dir / "gate2"
    reports_dir = args.work_dir / "reports"
    reports_dir.mkdir(parents=True, exist_ok=True)

    core = load_core(bundle_dir)
    validation = core.read_jsonl(bundle_dir / "validation.jsonl")
    roles = core.read_jsonl(bundle_dir / "validation-roles.jsonl")
    baseline_metrics = json.loads(DEFAULT_BASE_METRICS.read_text(encoding="utf-8"))["baseline"]

    # Collect raw Gate-1 passing checkpoints from requested runs
    candidates: list[dict[str, Any]] = []
    for rname in args.run_names:
        rdir = runs_dir / rname
        for sp in sorted(rdir.glob("*/summary.json")):
            s = json.loads(sp.read_text(encoding="utf-8"))
            if s.get("strict_promotion_gate_pass"):
                candidates.append(
                    {
                        "id": s["run_id"],
                        "group": rname,
                        "kind": "trained",
                        "epoch": int(s["epoch"]),
                        "val_mrr10": float(s["macro"]["mrr10"]),
                        "val_ndcg10": float(s["macro"]["ndcg10"]),
                        "checkpoint_dir": str(sp.parent / "checkpoint"),
                    }
                )

    soup_results: list[dict[str, Any]] = []
    if not args.skip_soup:
        # Only soup mMiniLMv2 runs (compatible architecture with R1/base)
        compat_names = [r for r in args.run_names if not r.startswith("E3b_")]
        if compat_names:
            soup_results = build_soups(
                bundle_dir=bundle_dir,
                r1_dir=r1_dir,
                runs_dir=runs_dir,
                soup_out_dir=soup_dir,
                core=core,
                validation=validation,
                roles=roles,
                baseline_metrics=baseline_metrics,
                run_names=compat_names,
            )
            (reports_dir / "soup_val70_results.json").write_text(
                json.dumps({"results": soup_results, "locked_test_read": False}, indent=2, ensure_ascii=False) + "\n",
                encoding="utf-8",
            )
            for rep in soup_results:
                if rep.get("gate1_pass"):
                    candidates.append(
                        {
                            "id": rep["run_id"],
                            "group": rep["source_run_id"],
                            "kind": "soup",
                            "lambda_ft": rep["lambda_ft"],
                            "anchor": rep["anchor"],
                            "source_ckpt": rep["source_ckpt"],
                            "val_mrr10": float(rep["macro"]["mrr10"]),
                            "val_ndcg10": float(rep["macro"]["ndcg10"]),
                            "checkpoint_dir": str(soup_dir / rep["run_id"] / "checkpoint"),
                        }
                    )

    # Group by top-level run_name so each config gets fair Gate-2 coverage
    selected_map: dict[str, dict[str, Any]] = {}
    by_run: dict[str, list[dict[str, Any]]] = {}
    for c in candidates:
        run_root = c["group"].split("-epoch")[0] if "-epoch" in c["group"] else c["group"]
        by_run.setdefault(run_root, []).append(c)

    primary_list: list[dict[str, Any]] = []
    secondary_list: list[dict[str, Any]] = []
    for rroot, items in sorted(by_run.items()):
        trained_items = sorted([x for x in items if x["kind"] == "trained"], key=lambda x: x["val_mrr10"] + x["val_ndcg10"], reverse=True)
        soup_items = sorted([x for x in items if x["kind"] == "soup"], key=lambda x: x["val_mrr10"] + x["val_ndcg10"], reverse=True)
        if trained_items:
            primary_list.append(trained_items[0])
            secondary_list.extend(trained_items[1:2])
        if soup_items:
            primary_list.append(soup_items[0])
            secondary_list.extend(soup_items[1:2])

    seen_ids: set[str] = set()
    selected: list[dict[str, Any]] = []
    for item in primary_list + secondary_list:
        if item["id"] not in seen_ids:
            seen_ids.add(item["id"])
            selected.append(item)
    selected = selected[: args.max_gate2]
    print(f"Selected {len(selected)} Gate-1 passing candidates for ONNX + Gate 2:", [x["id"] for x in selected], flush=True)

    # Materialize checkpoints ONLY for selected soups (saves ~8GB disk writes & minutes of I/O)
    selected_soups = [c for c in selected if c["kind"] == "soup" and not (Path(c["checkpoint_dir"]) / "model.safetensors").is_file()]
    if selected_soups:
        tok = AutoTokenizer.from_pretrained(bundle_dir / "tokenizer", local_files_only=True)
        base_sd = {k: v.cpu().clone() for k, v in AutoModelForSequenceClassification.from_pretrained(bundle_dir / "base-model", local_files_only=True).state_dict().items()}
        r1_sd = {k: v.cpu().clone() for k, v in AutoModelForSequenceClassification.from_pretrained(r1_dir, local_files_only=True).state_dict().items()}
        save_m = AutoModelForSequenceClassification.from_pretrained(bundle_dir / "base-model", local_files_only=True)
        for c in selected_soups:
            anchor_sd = r1_sd if c["anchor"] == "r1" else base_sd
            ft_sd = {k: v.cpu().clone() for k, v in AutoModelForSequenceClassification.from_pretrained(c["source_ckpt"], local_files_only=True).state_dict().items()}
            soup_sd = interpolate_state_dicts(anchor_sd, ft_sd, float(c["lambda_ft"]))
            ckpt_out = Path(c["checkpoint_dir"])
            ckpt_out.mkdir(parents=True, exist_ok=True)
            save_m.load_state_dict(soup_sd, strict=True)
            save_m.save_pretrained(ckpt_out, safe_serialization=True)
            tok.save_pretrained(ckpt_out)
            del ft_sd, soup_sd
        del base_sd, r1_sd, save_m
        gc.collect()

    eval_records: list[dict[str, Any]] = []
    out_path = reports_dir / "exp2_eval_summary.json"
    for cand in selected:
        cid = cand["id"]
        out_onnx = onnx_dir / cid
        if not (out_onnx / "gate1_int8_report.json").is_file():
            g1_rep = export_matmul_int8_local_tok(
                checkpoint_dir=Path(cand["checkpoint_dir"]),
                out_dir=out_onnx,
                run_id=cid,
                bundle_dir=bundle_dir,
                core=core,
                validation=validation,
                roles=roles,
                baseline_metrics=baseline_metrics,
            )
        else:
            g1_rep = json.loads((out_onnx / "gate1_int8_report.json").read_text(encoding="utf-8"))

        rec: dict[str, Any] = {
            "id": cid,
            "kind": cand["kind"],
            "group": cand["group"],
            "checkpoint_dir": cand["checkpoint_dir"],
            "onnx_path": str(out_onnx / "model-int8-matmul.onnx"),
            "onnx_sha256": g1_rep["sha256"],
            "size_mb": g1_rep["size_mb"],
            "gate1_int8_pass": bool(g1_rep["gate1_pass"]),
            "gate1_mrr10": float(g1_rep["macro"]["mrr10"]),
            "gate1_ndcg10": float(g1_rep["macro"]["ndcg10"]),
            "gate1_all_fact10": float(g1_rep["macro"]["all_fact_coverage10"]),
            "gate1_drops": len(g1_rep["role_group_drops"]),
            "gate2_pass": False,
            "gate2": None,
        }
        if rec["gate1_int8_pass"]:
            g2_out = gate2_dir / cid
            if not (g2_out / "summary.json").is_file():
                g2_res = run_gate2_subprocess(out_onnx / "model-int8-matmul.onnx", g2_out, full=False)
            else:
                g2_res = json.loads((g2_out / "summary.json").read_text(encoding="utf-8"))["gate2"]
            rec["gate2_pass"] = bool(g2_res["gate2_pass"])
            rec["gate2"] = g2_res
            print(
                f"  [EVAL {cid}] G1={rec['gate1_int8_pass']} (MRR={rec['gate1_mrr10']:.4f} nDCG={rec['gate1_ndcg10']:.4f}) | "
                f"G2={rec['gate2_pass']} (URec={g2_res['observed']['unit_recall_at_10']:.4f} "
                f"UHit={g2_res['observed']['unit_all_hit_at_10']:.4f} UMRR={g2_res['observed']['unit_mrr_at_10']:.4f} "
                f"UnDCG={g2_res['observed']['unit_ndcg_at_10']:.4f} P95={g2_res['observed']['latency_ms_p95']:.1f}ms)",
                flush=True,
            )
        else:
            print(f"  [EVAL {cid}] G1_INT8=FAIL (MRR={rec['gate1_mrr10']:.4f} nDCG={rec['gate1_ndcg10']:.4f} drops={rec['gate1_drops']})", flush=True)
        eval_records.append(rec)
        winners_so_far = [r for r in eval_records if r["gate1_int8_pass"] and r["gate2_pass"]]
        out_path.write_text(
            json.dumps(
                {
                    "evaluated": eval_records,
                    "winners_count": len(winners_so_far),
                    "any_both_gates_pass": bool(winners_so_far),
                    "locked_test_read": False,
                    "model_promoted": False,
                },
                indent=2,
                ensure_ascii=False,
            )
            + "\n",
            encoding="utf-8",
        )

    # For winning candidate(s) passing BOTH Gate 1 + Gate 2, run FULL Gate 2 (with v83-Base + load test)
    winners = [r for r in eval_records if r["gate1_int8_pass"] and r["gate2_pass"]]
    if winners:
        best_winner = max(
            winners,
            key=lambda r: (
                r["gate2"]["observed"]["unit_mrr_at_10"] + r["gate2"]["observed"]["unit_recall_at_10"],
                r["gate1_mrr10"] + r["gate1_ndcg10"],
            ),
        )
        full_out = gate2_dir / f"{best_winner['id']}_full"
        if not (full_out / "BENCHMARK_REPORT.md").is_file():
            full_g2 = run_gate2_subprocess(Path(best_winner["onnx_path"]), full_out, full=True)
            best_winner["gate2_full"] = full_g2
            best_winner["gate2_full_pass"] = bool(full_g2["gate2_pass"])
        print("BEST WINNER FULL GATE 2:", best_winner["id"], "PASS=", best_winner.get("gate2_full_pass"), flush=True)

    eval_summary = {
        "evaluated": eval_records,
        "winners_count": len(winners),
        "any_both_gates_pass": bool(winners),
        "locked_test_read": False,
        "model_promoted": False,
    }
    out_path = reports_dir / "exp2_eval_summary.json"
    out_path.write_text(json.dumps(eval_summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({"winners_count": len(winners), "any_both_gates_pass": bool(winners)}, indent=2), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
