"""C4 Fast Screening & Dual-Gate Sweep on warm p5-canon L4 VM (uses threads=6 for 3x faster screening, then threads=2 confirmation on any dual-gate winner)."""
from __future__ import annotations

import gc
import hashlib
import inspect
import json
import os
import shutil
import subprocess
import sys
import time
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
os.environ["PYTHONUNBUFFERED"] = "1"
sys.dont_write_bytecode = True

WORK = Path("/content/canon")
BUNDLE = WORK / "bundle-v5"
REPO = WORK / "repo"
CANON_DIR = WORK / "canonical_fp32"
SCRIPTS_DIR = REPO / "reports" / "overnight-2026-12-07" / "p5-v2-loop" / "scripts"

if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def run_streamed(cmd: list[str], cwd: Path | None = None, env: dict[str, str] | None = None) -> None:
    print("RUN:", " ".join(cmd), flush=True)
    proc = subprocess.Popen(
        cmd,
        cwd=str(cwd) if cwd else None,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
    )
    assert proc.stdout is not None
    for line in proc.stdout:
        print(line, end="", flush=True)
    rc = proc.wait()
    if rc != 0:
        raise RuntimeError(f"Command exited {rc}: {' '.join(cmd)}")


def blend_state_dicts(sd_canon: dict[str, Any], terms: list[tuple[dict[str, Any], float]]) -> dict[str, Any]:
    import torch

    w_canon = 1.0 - sum(w for _, w in terms)
    assert w_canon >= -1e-6, f"Weights exceed 1.0: {w_canon}"
    out: dict[str, Any] = {}
    for k, tc in sd_canon.items():
        if torch.is_floating_point(tc):
            acc = w_canon * tc.float()
            for sd_t, wt in terms:
                if k in sd_t:
                    acc = acc + wt * sd_t[k].float()
            out[k] = acc.to(tc.dtype)
        else:
            out[k] = tc.clone()
    return out


def export_int8_variants(ckpt_dir: Path, out_dir: Path, tok_dir: Path, modes: tuple[str, ...] = ("matmul",)) -> dict[str, Path]:
    import onnx
    import torch
    from onnxruntime.quantization import QuantType, quantize_dynamic
    from onnxruntime.quantization.shape_inference import quant_pre_process
    from transformers import AutoModelForSequenceClassification, AutoTokenizer

    out_dir.mkdir(parents=True, exist_ok=True)
    for fname in ("config.json", "sentencepiece.bpe.model", "special_tokens_map.json", "tokenizer.json", "tokenizer_config.json"):
        src = tok_dir / fname
        if src.is_file():
            shutil.copy2(src, out_dir / fname)

    pt_tok = AutoTokenizer.from_pretrained(tok_dir, local_files_only=True)
    pt_model = AutoModelForSequenceClassification.from_pretrained(ckpt_dir, local_files_only=True).cpu().eval()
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
    export_kwargs: dict[str, Any] = {
        "input_names": ["input_ids", "attention_mask"],
        "output_names": ["logits"],
        "dynamic_axes": {"input_ids": {0: "batch", 1: "seq"}, "attention_mask": {0: "batch", 1: "seq"}, "logits": {0: "batch"}},
        "opset_version": 17,
        "do_constant_folding": True,
    }
    if "dynamo" in inspect.signature(torch.onnx.export).parameters:
        export_kwargs["dynamo"] = False

    torch.onnx.export(pt_model, (dummy["input_ids"], dummy["attention_mask"]), str(fp32_path), **export_kwargs)
    del pt_model
    gc.collect()
    onnx.checker.check_model(str(fp32_path))
    quant_pre_process(str(fp32_path), str(prep_path), skip_symbolic_shape=True)

    mode_to_ops = {
        "matmul": (["MatMul"], out_dir / "model-int8-matmul.onnx"),
        "matmul_gather": (["MatMul", "Gather"], out_dir / "model-int8-mg.onnx"),
    }
    out_paths: dict[str, Path] = {}
    for m in modes:
        ops, target = mode_to_ops[m]
        quantize_dynamic(str(prep_path), str(target), weight_type=QuantType.QInt8, per_channel=True, op_types_to_quantize=ops)
        out_paths[m] = target
    if prep_path.exists():
        prep_path.unlink()
    if fp32_path.exists():
        fp32_path.unlink()
    return out_paths


def fast_gate2_eval(model_path: Path, out_dir: Path, threads: int = 6) -> dict[str, Any]:
    from eval_gate2 import check_gate2
    from tools.eval import run_phase4_final_benchmark as p4bench
    from traffic_rag.runtime.onnx_reranker import OnnxCrossEncoderReranker
    from traffic_rag.runtime.retriever import RETRIEVER_BM25_SAFE_ROUTER

    class _NullV83:
        def retrieve(self, query: str, request_id: str = "", query_date: str | None = None) -> dict[str, Any]:
            return {"retrieved_chunk_ids": [], "latency_ms": 0.0, "reranker": {"applied": False, "fallback": None, "latency_ms": 0.0}}

    out_dir.mkdir(parents=True, exist_ok=True)
    cases = p4bench.load_expanded90_cases()
    suite = p4bench.build_unseen_slang_suite(expanded90_cases=cases)

    p4_ret = p4bench.build_shared_retriever(
        variant=RETRIEVER_BM25_SAFE_ROUTER,
        chunks_path=p4bench.RUNTIME_CORPUS_PATH,
        model_path=model_path,
        top_k=20,
        candidate_k=50,
        reranker_candidate_k=20,
        reranker_max_latency_ms=15000.0,
        claim_evidence_union_enabled=True,
        article_clause_expansion_enabled=True,
        article_clause_pull_max_per_article=3,
    )
    if threads != 2:
        p4_ret._reranker = OnnxCrossEncoderReranker(
            model_path,
            tokenizer_dir=model_path.parent,
            batch_size=4,
            max_length=384,
            intra_op_threads=threads,
        )
    p4_rt = p4bench.build_shared_retriever(
        variant=RETRIEVER_BM25_SAFE_ROUTER,
        chunks_path=p4bench.RUNTIME_CORPUS_PATH,
        model_path=model_path,
        top_k=10,
        candidate_k=50,
        reranker_candidate_k=20,
        reranker_max_latency_ms=15000.0,
        claim_evidence_union_enabled=True,
        article_clause_expansion_enabled=True,
        article_clause_pull_max_per_article=3,
        donor=p4_ret,
    )
    gen = p4bench.OfflineGroundedGenerator(strict_overlap_refusal=True)
    with p4bench.temporary_env(p4bench.PHASE2_RUNTIME_ENV):
        rt = p4bench.build_phase2_runtime(
            base_retriever=p4_rt,
            chunks_path=p4bench.RUNTIME_CORPUS_PATH,
            model_path=model_path,
            reranker_max_latency_ms=15000.0,
            generator=gen,
        )
        exp90 = p4bench.run_expanded90_benchmark(cases=cases, v83_retriever=_NullV83(), p4_retriever=p4_ret, runtime=rt)
        unseen = p4bench.run_unseen_slang_benchmark(suite=suite, p4_retriever=p4_rt, runtime=rt)

    summary = {
        "schema_version": 1,
        "generated_at_utc": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "threads": threads,
        "expanded90": exp90["summary"],
        "unseen_slang_suite": unseen["summary"],
    }
    g2 = check_gate2(summary)
    summary["gate2"] = g2
    (out_dir / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return g2


def main() -> None:
    os.environ["ORT_NUM_THREADS"] = "6"
    os.environ["TRAFFIC_RAG_RERANKER_THREADS"] = "6"

    import torch
    from transformers import AutoModelForSequenceClassification, AutoTokenizer
    from eval_gate1 import DEFAULT_BASE_METRICS, eval_onnx_validation, evaluate_gate1, load_core

    c3_sum_path = WORK / "eval_c3" / "c3_eval_summary.json"
    if c3_sum_path.is_file():
        c3_rows = json.loads(c3_sum_path.read_text(encoding="utf-8"))
        if any(r.get("gate1_pass") and r.get("gate2_pass") for r in c3_rows):
            print("C3 already has a dual-gate winner; skipping C4.", flush=True)
            return

    core = load_core(BUNDLE)
    validation = core.read_jsonl(BUNDLE / "validation.jsonl")
    roles = core.read_jsonl(BUNDLE / "validation-roles.jsonl")
    baseline_metrics = json.loads(DEFAULT_BASE_METRICS.read_text(encoding="utf-8"))["baseline"]

    tok = AutoTokenizer.from_pretrained(CANON_DIR, local_files_only=True)
    sd_canon = {k: v.cpu().clone() for k, v in AutoModelForSequenceClassification.from_pretrained(CANON_DIR, local_files_only=True).state_dict().items()}
    sd_c1a = {k: v.cpu().clone() for k, v in AutoModelForSequenceClassification.from_pretrained(WORK / "runs" / "C1a_canon_lr1e5_anch35" / "C1a_canon_lr1e5_anch35-epoch2" / "checkpoint", local_files_only=True).state_dict().items()}
    sd_c1b = {k: v.cpu().clone() for k, v in AutoModelForSequenceClassification.from_pretrained(WORK / "runs" / "C1b_canon_lr15e5_anch20_f4" / "C1b_canon_lr15e5_anch20_f4-epoch1" / "checkpoint", local_files_only=True).state_dict().items()}
    sd_r1 = {k: v.cpu().clone() for k, v in AutoModelForSequenceClassification.from_pretrained(WORK / "r1_warmstart", local_files_only=True).state_dict().items()}

    # Build candidate recipes:
    # 1. Canonical + R1 fine-grained around 0.42 (especially 0.30..0.40 with MORE Canonical, + 0.46..0.55)
    # 2. 3-way Pareto soups: Canonical + C1a_ep2 + R1_ep2
    # 3. Canonical + C1a_ep2 at {0.35, 0.50, 0.60, 0.70} (per coordinator #226)
    recipes: list[tuple[str, list[tuple[dict[str, Any], float]], bool, tuple[str, ...]]] = [
        ("c4-R1-lam038", [(sd_r1, 0.38)], False, ("matmul",)),
        ("c4-R1-lam035", [(sd_r1, 0.35)], False, ("matmul",)),
        ("c4-R1-lam030", [(sd_r1, 0.30)], False, ("matmul",)),
        ("c4-3way-c35-a40-r25", [(sd_c1a, 0.40), (sd_r1, 0.25)], True, ("matmul", "matmul_gather")),
        ("c4-3way-c30-a45-r25", [(sd_c1a, 0.45), (sd_r1, 0.25)], True, ("matmul", "matmul_gather")),
        ("c4-3way-c35-a35-r30", [(sd_c1a, 0.35), (sd_r1, 0.30)], True, ("matmul",)),
        ("c4-3way-c40-a35-r25", [(sd_c1a, 0.35), (sd_r1, 0.25)], True, ("matmul",)),
        ("c4-3way-c30-a40-r30", [(sd_c1a, 0.40), (sd_r1, 0.30)], True, ("matmul",)),
        ("c4-C1a-lam070", [(sd_c1a, 0.70)], True, ("matmul", "matmul_gather")),
        ("c4-C1a-lam060", [(sd_c1a, 0.60)], True, ("matmul", "matmul_gather")),
        ("c4-C1a-lam050", [(sd_c1a, 0.50)], False, ("matmul", "matmul_gather")),
        ("c4-C1a-lam035", [(sd_c1a, 0.35)], False, ("matmul",)),
        ("c4-C1b-lam060", [(sd_c1b, 0.60)], False, ("matmul",)),
        ("c4-C1b-lam070", [(sd_c1b, 0.70)], False, ("matmul",)),
        ("c4-R1-lam050", [(sd_r1, 0.50)], False, ("matmul",)),
    ]

    c4_root = WORK / "eval_c4"
    c4_root.mkdir(parents=True, exist_ok=True)
    c4_results: list[dict[str, Any]] = []
    verified_winner: dict[str, Any] | None = None

    for rid, terms, force_g2, modes in recipes:
        ckpt_dir = c4_root / rid / "checkpoint"
        onnx_dir = c4_root / rid / "onnx"
        if not (ckpt_dir / "model.safetensors").is_file():
            ckpt_dir.mkdir(parents=True, exist_ok=True)
            sd = blend_state_dicts(sd_canon, terms)
            m = AutoModelForSequenceClassification.from_pretrained(CANON_DIR, local_files_only=True)
            m.load_state_dict(sd, strict=False)
            m.save_pretrained(ckpt_dir, safe_serialization=True)
            tok.save_pretrained(ckpt_dir)
            del m, sd
            gc.collect()

        onnx_paths = export_int8_variants(ckpt_dir, onnx_dir, BUNDLE / "tokenizer", modes=modes)
        for mode, opath in onnx_paths.items():
            scores, lats = eval_onnx_validation(opath, onnx_dir, validation, batch_size=4, threads=6)
            g1_rep = evaluate_gate1(
                run_id=f"{rid}-{mode}",
                scores=scores,
                validation=validation,
                roles=roles,
                core=core,
                baseline_metrics=baseline_metrics,
                latencies_ms=lats,
            )
            g1_pass = bool(g1_rep["gate1_pass"])
            run_g2 = g1_pass or (force_g2 and mode == "matmul" and g1_rep["macro"]["mrr10"] >= 0.855)
            g2_rep = None
            if run_g2:
                g2_rep = fast_gate2_eval(opath, c4_root / rid / f"gate2_fast_{mode}", threads=6)

            rec = {
                "run_id": rid,
                "mode": mode,
                "variant_id": f"{rid}-{mode}",
                "gate1_pass": g1_pass,
                "gate1_mrr10": g1_rep["macro"]["mrr10"],
                "gate1_ndcg10": g1_rep["macro"]["ndcg10"],
                "gate1_all_fact10": g1_rep["macro"]["all_fact_coverage10"],
                "gate1_drops": len(g1_rep["role_group_drops"]),
                "gate2_fast_pass": bool(g2_rep["gate2_pass"]) if g2_rep else False,
                "gate2_fast_checks": g2_rep["checks"] if g2_rep else None,
                "gate2_fast_observed": g2_rep["observed"] if g2_rep else None,
                "onnx_dir": str(onnx_dir),
                "onnx_file": opath.name,
                "onnx_sha256": sha256_file(opath),
            }
            c4_results.append(rec)
            g2s = (
                f"G2_FAST={rec['gate2_fast_pass']} Rec={g2_rep['observed']['unit_recall_at_10']:.6f} "
                f"Hit={g2_rep['observed']['unit_all_hit_at_10']:.6f} MRR={g2_rep['observed']['unit_mrr_at_10']:.6f} "
                f"nDCG={g2_rep['observed']['unit_ndcg_at_10']:.6f} P95={g2_rep['observed']['latency_ms_p95']:.1f}ms"
                if g2_rep
                else "G2_SKIPPED"
            )
            print(
                f"[C4 {rid} {mode}] G1={g1_pass} MRR={rec['gate1_mrr10']:.4f} nDCG={rec['gate1_ndcg10']:.4f} "
                f"Drops={rec['gate1_drops']} | {g2s}",
                flush=True,
            )

            # Confirm at official threads=2 if a candidate clears BOTH Gate 1 AND Gate 2!
            if g1_pass and rec["gate2_fast_pass"]:
                print(f">>> [C4 WINNER CANDIDATE] Confirming {rid} {mode} at official threads=2...", flush=True)
                env2 = os.environ.copy()
                env2["PYTHONPATH"] = f"{REPO}:{SCRIPTS_DIR}"
                env2["ORT_NUM_THREADS"] = "2"
                env2["TRAFFIC_RAG_RERANKER_THREADS"] = "2"
                t2_g1_path = c4_root / rid / f"gate1_t2_{mode}.json"
                run_streamed(
                    [
                        sys.executable,
                        "-B",
                        str(SCRIPTS_DIR / "eval_gate1.py"),
                        "--run-id",
                        f"{rid}-{mode}-t2",
                        "--onnx",
                        str(opath),
                        "--tokenizer-dir",
                        str(onnx_dir),
                        "--bundle",
                        str(BUNDLE),
                        "--threads",
                        "2",
                        "--output",
                        str(t2_g1_path),
                    ],
                    cwd=REPO,
                    env=env2,
                )
                t2_g2_dir = c4_root / rid / f"gate2_t2_{mode}"
                run_streamed(
                    [
                        sys.executable,
                        "-B",
                        str(SCRIPTS_DIR / "eval_gate2.py"),
                        "--model-path",
                        str(opath),
                        "--output",
                        str(t2_g2_dir),
                        "--skip-v83",
                        "--skip-load-test",
                    ],
                    cwd=REPO,
                    env=env2,
                )
                t2_g1 = json.loads(t2_g1_path.read_text(encoding="utf-8"))
                t2_g2 = json.loads((t2_g2_dir / "summary.json").read_text(encoding="utf-8"))["gate2"]
                rec["gate1_t2_pass"] = bool(t2_g1["gate1_pass"])
                rec["gate2_t2_pass"] = bool(t2_g2["gate2_pass"])
                rec["gate2_t2_observed"] = t2_g2["observed"]
                print(
                    f">>> [C4 OFFICIAL t=2 {rid} {mode}] G1={rec['gate1_t2_pass']} G2={rec['gate2_t2_pass']} obs={t2_g2['observed']}",
                    flush=True,
                )
                if rec["gate1_t2_pass"] and rec["gate2_t2_pass"]:
                    verified_winner = rec
                    break
        if verified_winner is not None:
            break

    (c4_root / "c4_eval_summary.json").write_text(json.dumps(c4_results, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    # Repack export_parts cleanly
    out_dir = WORK / "export_parts"
    out_dir.mkdir(parents=True, exist_ok=True)
    rep_zip = out_dir / "canon_reports.zip"
    with zipfile.ZipFile(rep_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for f in (
            WORK / "gpu-preflight.json",
            CANON_DIR / "canonical_fp32_meta.json",
            WORK / "step0" / "s431_step0_summary.json",
            WORK / "step0" / "replay_step0_summary.json",
            WORK / "c2_soup" / "c2_soup_val70_results.json",
            WORK / "eval_c3" / "c3_eval_summary.json",
            c4_root / "c4_eval_summary.json",
        ):
            if f.is_file():
                zf.write(f, f.relative_to(WORK).as_posix())
        for sub in (WORK / "c0", WORK / "runs", WORK / "eval_c3", c4_root):
            if sub.exists():
                for p in sorted(sub.rglob("*")):
                    if p.is_file() and p.suffix in {".json", ".jsonl", ".md"}:
                        zf.write(p, p.relative_to(WORK).as_posix())

    manifest = []
    if verified_winner is not None:
        vid = verified_winner["variant_id"]
        onnx_dir = Path(verified_winner["onnx_dir"])
        chosen_onnx = onnx_dir / verified_winner["onnx_file"]
        final_int8 = onnx_dir / "model-int8.onnx"
        shutil.copy2(chosen_onnx, final_int8)
        tracked = ["config.json", "model-int8.onnx", "sentencepiece.bpe.model", "special_tokens_map.json", "tokenizer.json", "tokenizer_config.json"]
        m_obj = {
            "schema_version": "model-manifest-v1",
            "model_id": f"legal-reranker-{vid}-int8",
            "created_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "model_file": "model-int8.onnx",
            "quantization": f"dynamic_qint8_per_channel_{verified_winner['mode']}_pre_processed",
            "source_checkpoint": verified_winner["run_id"],
            "teacher_model": "Canonical-FP32 + BAAI/bge-reranker-v2-m3",
            "locked_test_read": False,
            "model_promoted": False,
            "test_open_authorized": False,
            "tokenizer_files": [f for f in tracked if f != "model-int8.onnx"],
            "files": [
                {"path": fname, "sha256": sha256_file(onnx_dir / fname), "size_bytes": (onnx_dir / fname).stat().st_size}
                for fname in tracked
                if (onnx_dir / fname).is_file()
            ],
        }
        (onnx_dir / "MANIFEST.json").write_text(json.dumps(m_obj, indent=2) + "\n", encoding="utf-8")

        zpath = out_dir / f"{vid}_onnx_int8.zip"
        with zipfile.ZipFile(zpath, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for fname in tracked + ["MANIFEST.json", verified_winner["onnx_file"]]:
                fp = onnx_dir / fname
                if fp.is_file():
                    zf.write(fp, fname)
        data = zpath.read_bytes()
        parts = []
        chunk = 25 * 1024 * 1024
        for i in range(0, len(data), chunk):
            pname = f"{vid}_onnx_int8.part{len(parts):03d}"
            (out_dir / pname).write_bytes(data[i : i + chunk])
            parts.append(pname)
        meta = {
            "variant_id": vid,
            "run_id": verified_winner["run_id"],
            "mode": verified_winner["mode"],
            "gate1_pass": True,
            "gate2_pass": True,
            "both_pass": True,
            "sha256": hashlib.sha256(data).hexdigest(),
            "size": len(data),
            "parts": parts,
        }
        (out_dir / f"{vid}_onnx_int8.parts.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
        zpath.unlink()
        manifest.append(meta)
        print(f"Packed C4 DUAL-GATE WINNING ONNX INT8 {vid}: {len(parts)} parts", flush=True)

    (out_dir / "export_manifest.json").write_text(
        json.dumps({"both_pass_count": len(manifest), "winners": manifest, "locked_test_read": False}, indent=2) + "\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
