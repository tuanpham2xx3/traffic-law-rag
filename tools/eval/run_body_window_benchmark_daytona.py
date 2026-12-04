"""Create-only I/J staging; matrices only, no E5 model upload or serving edits."""
from __future__ import annotations

import json
from pathlib import Path
import shlex

from tools.eval.next_identity_retrieval import BASE, SANDBOX
from tools.eval.body_window_retrieval_benchmark import (
    CORPUS_SHA, ONNX_SHA, TOKENIZER_SHA, RETRIEVER_SHA, ONNX_CODE_SHA,
    digest, verify_cache, verify_condition,
)

ROOT = Path("reports/body-window-channel-v1")
REMOTE = BASE + "/incoming/body-window-channel-benchmark-v1"
CACHE_NAMES = ("preencode-manifest.json", "build-manifest.json", "parent-index.json", "window-vectors.npy", "query-vectors.npy")


def input_files(root: Path = ROOT) -> dict[str, Path]:
    files = {"corpus.jsonl": Path("reports/final-acceptance-next-v1/corpus/tt65-split-v1/corpus_v1_chunks.candidate.jsonl"),
        "dev.yaml": Path("reports/final-acceptance-next-v1/gold/dev.yaml"),
        "validation.yaml": Path("reports/final-acceptance-next-v1/gold/validation.yaml"),
        "channel_diversity_allocation.py": Path("traffic_rag/runtime/channel_diversity_allocation.py"),
        "benchmark_reranker_ab.py": Path("tools/eval/benchmark_reranker_ab.py"),
        "body_window_retrieval.py": Path("tools/eval/body_window_retrieval.py"),
        "body_window_retrieval_benchmark.py": Path("tools/eval/body_window_retrieval_benchmark.py"),
        "union-preflight.json": root / "union-preflight.json", "window-dense-ranks.json": root / "window-dense-ranks.json"}
    files.update({"cache-v1/" + name: root / "cache-v1" / name for name in CACHE_NAMES})
    return files


def command(remote: str = REMOTE) -> str:
    if remote != REMOTE: raise ValueError("unsafe_body_window_remote_scope")
    argv = [BASE + "/venv/bin/python", "-B", remote + "/body_window_retrieval_benchmark.py", "--gold",
        remote + "/dev.yaml", remote + "/validation.yaml", "--chunks", remote + "/corpus.jsonl",
        "--model", BASE + "/models/legal-reranker-v2-int8/model-int8.onnx", "--cache", remote + "/cache-v1",
        "--union", remote + "/union-preflight.json", "--ranks", remote + "/window-dense-ranks.json",
        "--output", remote + "/result.json", "--sources", remote + "/sources.json",
        "--progress", remote + "/progress.json"]
    return "env PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=4 PYTHONPATH=" + BASE + "/app/current " + shlex.join(argv)


def preflight(root: Path = ROOT):
    from traffic_eval.gold_v2.core import load_cases
    if any((root / name).exists() for name in ("retrieval-request.json", "result.json", "sources.json")):
        raise ValueError("immutable_body_window_run_exists_no_retry")
    files = input_files(root)
    verify_condition(files["union-preflight.json"], files["window-dense-ranks.json"])
    pins = {name: digest(path) for name, path in files.items()}
    if pins["corpus.jsonl"] != CORPUS_SHA: raise ValueError("wrong_body_source_corpus")
    corpus = [json.loads(line) for line in files["corpus.jsonl"].read_text(encoding="utf-8").splitlines()]
    cases = load_cases([files["dev.yaml"], files["validation.yaml"]])
    verify_cache(root / "cache-v1", corpus, cases)
    pre = json.loads(files["cache-v1/preencode-manifest.json"].read_text(encoding="utf-8"))
    for group in ("input_pins", "model_pins", "code_pins", "old_query_cache_pins"):
        if any(digest(Path(path)) != value for path, value in pre[group].items()):
            raise ValueError("local_source_model_code_query_provenance_drift")
    # Existing inspected preflight pins corpus/Gold/model/cache evidence; no new labels or encoding.
    proof = json.loads(files["union-preflight.json"].read_text(encoding="utf-8"))
    if any(digest(Path(path)) != value for path, value in proof["source_pins"].items()):
        raise ValueError("frozen_union_source_proof_drift")
    return files, pins


def main() -> int:
    files, pins = preflight()  # All local conditions checked BEFORE SDK creation.
    from tools.deploy.daytona_fs import _client
    box = _client().get(SANDBOX)
    if box.process.exec("mkdir " + shlex.quote(REMOTE), timeout=20).exit_code != 0:
        raise ValueError("remote_body_window_run_exists_or_unavailable")
    if box.process.exec("mkdir " + shlex.quote(REMOTE + "/cache-v1"), timeout=20).exit_code != 0:
        raise ValueError("remote_body_window_cache_failed")
    for name, path in files.items(): box.fs.upload_file(str(path.resolve()), REMOTE + "/" + name)
    checks = {REMOTE + "/" + name: value for name, value in pins.items()}
    checks.update({BASE + "/models/legal-reranker-v2-int8/model-int8.onnx": ONNX_SHA,
        BASE + "/models/legal-reranker-v2-int8/tokenizer.json": TOKENIZER_SHA,
        BASE + "/app/current/traffic_rag/runtime/retriever.py": RETRIEVER_SHA,
        BASE + "/app/current/traffic_rag/runtime/onnx_reranker.py": ONNX_CODE_SHA})
    code = "import hashlib;from pathlib import Path;checks=" + repr(checks) + ";assert all(hashlib.sha256(Path(p).read_bytes()).hexdigest()==h for p,h in checks.items())"
    if box.process.exec("python3 -c " + shlex.quote(code), timeout=45).exit_code != 0:
        raise ValueError("remote_body_window_pin_failed")
    request = {"remote_root": REMOTE, "input_pins": pins, "model_sha": ONNX_SHA, "tokenizer_sha": TOKENIZER_SHA,
        "retriever_sha": RETRIEVER_SHA, "onnx_code_sha": ONNX_CODE_SHA, "provider_calls_in_retrieval": 0,
        "encoding_calls_in_retrieval": 0, "serving_mutations": 0, "retries": 0, "no_e5_model_upload": True,
        "latency_excludes_offline_encoding": True, "ephemeral_progress_file": REMOTE + "/progress.json",
        "raw_reranker_scores": "returned_top20_only_full50_unavailable",
        "runner_sha256": digest(Path(__file__))}
    with (ROOT / "retrieval-request.json").open("x", encoding="utf-8") as stream: json.dump(request, stream, indent=2)
    print(json.dumps({"started": True, "planned_cases": 90, "arms": 3}), flush=True)
    result = box.process.exec(command(), timeout=1200)
    for line in str(result.result or "").splitlines():
        try: value = json.loads(line)
        except ValueError: continue
        if isinstance(value, dict) and set(value) == {"completed", "total"}: print(json.dumps(value), flush=True)
    if result.exit_code != 0:
        print(json.dumps({"complete": False, "error": "body_window_worker_failed"}))
        return 1
    for name in ("result.json", "sources.json"):
        with (ROOT / name).open("xb") as stream: stream.write(box.fs.download_file(REMOTE + "/" + name))
    print(json.dumps({"complete": True, "serving_changes": 0, "encoding_calls": 0}))
    return 0


def cli() -> int:
    try: return main()
    except Exception:
        print(json.dumps({"complete": False, "error": "body_window_transport_or_pin_failed"}))
        return 1


if __name__ == "__main__":
    raise SystemExit(cli())
