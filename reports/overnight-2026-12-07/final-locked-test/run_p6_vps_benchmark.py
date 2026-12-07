"""P6 Target VPS Resource Benchmark (artifact size, Peak RSS, Top-20 100-iter latency)."""
from __future__ import annotations

import sys
sys.dont_write_bytecode = True

import argparse
import json
import os
import statistics
import subprocess
import time
from pathlib import Path
from typing import Any


REPO_ROOT = Path(__file__).resolve().parents[3]
OUT_PATH = Path(__file__).resolve().parent / "p6_vps_benchmark.json"


def _percentile(values: list[float], pct: float) -> float:
    ordered = sorted(values)
    idx = (len(ordered) - 1) * pct
    lo = int(idx)
    hi = min(lo + 1, len(ordered) - 1)
    frac = idx - lo
    return ordered[lo] + (ordered[hi] - ordered[lo]) * frac


def _run_worker(model_path: Path, threads: int, batch_size: int, iterations: int, warmup: int) -> dict[str, Any]:
    import psutil
    from traffic_rag.runtime.onnx_reranker import OnnxCrossEncoderReranker

    proc = psutil.Process(os.getpid())
    corpus_path = REPO_ROOT / "data" / "laws" / "runtime" / "corpus" / "current" / "corpus_v1_chunks.jsonl"
    passages = []
    with corpus_path.open("r", encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            row = json.loads(line)
            txt = str(row.get("passage") or row.get("text") or "").strip()
            if len(txt) > 120:
                passages.append(txt)
            if len(passages) >= 20:
                break
    assert len(passages) == 20

    queries = [
        "Điều khiển xe mô tô vượt quá tốc độ quy định trên 20 km/h bị phạt tiền và trừ điểm giấy phép lái xe như thế nào?",
        "Người điều khiển xe ô tô có nồng độ cồn chưa vượt quá 50 miligam trên 100 mililít máu bị xử phạt ra sao?",
        "Xe mô tô đã sử dụng quá 5 năm có phải kiểm định khí thải theo Thông tư 47/2024/TT-BGTVT không?",
        "Hành vi không chấp hành hiệu lệnh của đèn tín hiệu giao thông đối với xe ô tô bị phạt bao nhiêu tiền?",
        "Thủ tục cấp đổi và phục hồi điểm giấy phép lái xe sau khi bị trừ hết 12 điểm thực hiện thế nào?",
    ]

    reranker = OnnxCrossEncoderReranker(
        model_path,
        tokenizer_dir=model_path.parent,
        batch_size=batch_size,
        max_length=384,
        intra_op_threads=threads,
    )
    peak_rss_mb = proc.memory_info().rss / (1024 * 1024)

    for i in range(warmup):
        scores = reranker.score(queries[i % len(queries)], passages)
        assert len(scores) == 20
        peak_rss_mb = max(peak_rss_mb, proc.memory_info().rss / (1024 * 1024))

    latencies_ms: list[float] = []
    for i in range(iterations):
        q = queries[i % len(queries)]
        t0 = time.perf_counter()
        scores = reranker.score(q, passages)
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        assert len(scores) == 20
        latencies_ms.append(elapsed_ms)
        peak_rss_mb = max(peak_rss_mb, proc.memory_info().rss / (1024 * 1024))

    model_mb = model_path.stat().st_size / (1024 * 1024)
    p95 = _percentile(latencies_ms, 0.95)
    result = {
        "model_path": model_path.relative_to(REPO_ROOT).as_posix(),
        "artifact_mb": round(model_mb, 2),
        "threads": threads,
        "batch_size": batch_size,
        "warmup": warmup,
        "iterations": iterations,
        "peak_rss_mb": round(peak_rss_mb, 2),
        "latency_ms_p50": round(_percentile(latencies_ms, 0.50), 2),
        "latency_ms_p95": round(p95, 2),
        "latency_ms_mean": round(statistics.mean(latencies_ms), 2),
        "latency_ms_max": round(max(latencies_ms), 2),
        "p6_gates": {
            "artifact_le_500mb": model_mb <= 500.0,
            "peak_rss_le_2048mb": peak_rss_mb <= 2048.0,
            "top20_p95_le_2000ms": p95 <= 2000.0,
            "all_p6_pass": (model_mb <= 500.0 and peak_rss_mb <= 2048.0 and p95 <= 2000.0),
        },
    }
    print(json.dumps(result, ensure_ascii=False))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--worker", action="store_true")
    parser.add_argument("--model", type=Path)
    parser.add_argument("--threads", type=int, default=2)
    parser.add_argument("--batch-size", type=int, default=4)
    parser.add_argument("--iterations", type=int, default=100)
    parser.add_argument("--warmup", type=int, default=5)
    args = parser.parse_args()

    if args.worker:
        assert args.model is not None
        _run_worker(args.model.resolve(), args.threads, args.batch_size, args.iterations, args.warmup)
        return

    configs = [
        (REPO_ROOT / "models" / "legal-reranker-int8" / "model-int8.onnx", 2),
        (REPO_ROOT / "models" / "legal-reranker-int8" / "model-int8.onnx", 4),
        (REPO_ROOT / "reports" / "overnight-2026-12-07" / "candidate-onnx-v2" / "model-int8.onnx", 2),
        (REPO_ROOT / "reports" / "overnight-2026-12-07" / "candidate-onnx-v2" / "model-int8.onnx", 4),
    ]
    results = []
    for model_path, threads in configs:
        proc = subprocess.run(
            [
                sys.executable,
                "-B",
                __file__,
                "--worker",
                "--model",
                str(model_path),
                "--threads",
                str(threads),
                "--batch-size",
                "4",
                "--iterations",
                "100",
                "--warmup",
                "5",
            ],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=True,
        )
        results.append(json.loads(proc.stdout.strip().splitlines()[-1]))

    payload = {
        "schema": "train431-p6-vps-resource-benchmark-v1",
        "executed_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "results": results,
    }
    OUT_PATH.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(payload, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
