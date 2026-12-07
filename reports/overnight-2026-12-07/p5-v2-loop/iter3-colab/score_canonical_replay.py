"""Score Runtime-Corpus Replay pairs with Canonical INT8 ONNX in parallel CPU workers."""
from __future__ import annotations

import sys
sys.dont_write_bytecode = True

import argparse
from concurrent.futures import ProcessPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import statistics
import time
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[4]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from traffic_rag.runtime.onnx_reranker import OnnxCrossEncoderReranker

_WORKER_RERANKER: OnnxCrossEncoderReranker | None = None


def _init_worker(model_path: str, tokenizer_dir: str, threads: int) -> None:
    global _WORKER_RERANKER
    _WORKER_RERANKER = OnnxCrossEncoderReranker(
        Path(model_path),
        tokenizer_dir=Path(tokenizer_dir),
        batch_size=4,
        max_length=384,
        intra_op_threads=threads,
    )


def _score_one(item: tuple[int, str, list[str]]) -> tuple[int, list[float]]:
    idx, query, passages = item
    assert _WORKER_RERANKER is not None
    return idx, [float(v) for v in _WORKER_RERANKER.score(query, passages)]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--replay",
        type=Path,
        default=REPO_ROOT / "reports" / "overnight-2026-12-07" / "p5-v2-loop" / "iter3-colab" / "runtime_replay_920.jsonl",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=REPO_ROOT / "reports" / "overnight-2026-12-07" / "p5-v2-loop" / "iter3-colab" / "runtime_replay_920_canon.jsonl",
    )
    parser.add_argument(
        "--model-dir",
        type=Path,
        default=REPO_ROOT / "models" / "legal-reranker-int8",
    )
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--threads", type=int, default=3)
    args = parser.parse_args()

    groups = [json.loads(l) for l in args.replay.read_text(encoding="utf-8").splitlines() if l.strip()]
    tasks = [(i, g["query"], [c["passage"] for c in g["candidates"]]) for i, g in enumerate(groups)]
    model_path = args.model_dir / "model-int8.onnx"
    assert model_path.is_file(), f"Missing {model_path}"

    t0 = time.perf_counter()
    results: dict[int, list[float]] = {}
    with ProcessPoolExecutor(
        max_workers=args.workers,
        initializer=_init_worker,
        initargs=(str(model_path), str(args.model_dir), args.threads),
    ) as pool:
        for idx, vals in pool.map(_score_one, tasks, chunksize=8):
            results[idx] = vals
            if len(results) % 100 == 0 or len(results) == len(tasks):
                print(f"Canonical INT8 scored {len(results)}/{len(tasks)} in {time.perf_counter()-t0:.1f}s", flush=True)

    flat_canon: list[float] = []
    out_lines: list[str] = []
    for i, g in enumerate(groups):
        vals = results[i]
        new_cands = []
        for c, cv in zip(g["candidates"], vals, strict=True):
            cc = dict(c)
            cc["canon_logit"] = float(cv)
            new_cands.append(cc)
            flat_canon.append(float(cv))
        gg = dict(g)
        gg["candidates"] = new_cands
        out_lines.append(json.dumps(gg, ensure_ascii=False))

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text("\n".join(out_lines) + "\n", encoding="utf-8")
    summary = {
        "schema": "canonical-int8-replay-scores-v1",
        "query_count": len(groups),
        "total_candidates": len(flat_canon),
        "canon_model_sha256": hashlib.sha256(model_path.read_bytes()).hexdigest(),
        "canon_mean": statistics.mean(flat_canon),
        "canon_std": statistics.pstdev(flat_canon),
        "elapsed_seconds": round(time.perf_counter() - t0, 2),
        "out_sha256": hashlib.sha256(args.out.read_bytes()).hexdigest(),
        "locked_test_read": False,
    }
    args.out.with_suffix(".summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
