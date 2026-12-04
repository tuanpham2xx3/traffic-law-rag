"""Create-only dense E/F staging, preencoded matrices only; no E5 serving/model upload."""
from __future__ import annotations

import json
from pathlib import Path
import shlex

from tools.eval.next_identity_retrieval import BASE, SANDBOX, MODEL_SHA, RETRIEVER_SHA, digest

ROOT = Path("reports/dense-channel-allocation-v1")
REMOTE = BASE + "/incoming/dense-channel-allocation-benchmark-v1"
CACHE_NAMES = ("preencode-manifest.json", "build-manifest.json", "passage-vectors.npy", "query-vectors.npy")
PREENCODE_SHA = "7fdea8922c786eaecdd2183425ae7137e5898bcae64feef4a8e017451def7c25"


def input_files(root: Path = ROOT) -> dict[str, Path]:
    files = {"corpus.jsonl": Path("reports/final-acceptance-next-v1/corpus/tt65-split-v1/corpus_v1_chunks.candidate.jsonl"),
        "dev.yaml": Path("reports/final-acceptance-next-v1/gold/dev.yaml"),
        "validation.yaml": Path("reports/final-acceptance-next-v1/gold/validation.yaml"),
        "aspect_allocation.py": Path("traffic_rag/runtime/aspect_allocation.py"),
        "benchmark_reranker_ab.py": Path("tools/eval/benchmark_reranker_ab.py"),
        "dense_retrieval_benchmark.py": Path("tools/eval/dense_retrieval_benchmark.py")}
    files.update({"cache-v1/" + name: root / "cache-v1" / name for name in CACHE_NAMES})
    return files


def command(remote: str = REMOTE) -> str:
    if remote != REMOTE:
        raise ValueError("unsafe_dense_remote_scope")
    argv = [BASE + "/venv/bin/python", "-B", remote + "/dense_retrieval_benchmark.py", "--gold",
        remote + "/dev.yaml", remote + "/validation.yaml", "--chunks", remote + "/corpus.jsonl",
        "--model", BASE + "/models/legal-reranker-v2-int8/model-int8.onnx", "--cache", remote + "/cache-v1",
        "--output", remote + "/result.json", "--sources", remote + "/sources.json"]
    return "env PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=4 PYTHONPATH=" + BASE + "/app/current " + shlex.join(argv)


def main() -> int:
    from tools.deploy.daytona_fs import _client
    from traffic_eval.gold_v2.core import load_cases
    from tools.eval.dense_retrieval_benchmark import verify_cache, CORPUS_SHA
    if any((ROOT / name).exists() for name in ("retrieval-request.json", "result.json", "sources.json")):
        raise ValueError("immutable_dense_run_exists_no_retry")
    files = input_files()
    pins = {name: digest(path.read_bytes()) for name, path in files.items()}
    if pins["corpus.jsonl"] != CORPUS_SHA:
        raise ValueError("wrong_corpus_pin")
    if pins["cache-v1/preencode-manifest.json"] != PREENCODE_SHA:
        raise ValueError("wrong_frozen_preencode_manifest")
    corpus = [json.loads(line) for line in files["corpus.jsonl"].read_text(encoding="utf-8").splitlines()]
    cases = load_cases([files["dev.yaml"], files["validation.yaml"]])
    verify_cache(ROOT / "cache-v1", corpus, cases)
    # Local builder already pins all inputs/code/weights. Reverify before upload;
    # those heavy model files are attested locally, NEVER staged to Daytona.
    pre = json.loads(files["cache-v1/preencode-manifest.json"].read_text(encoding="utf-8"))
    for group in ("input_pins", "model_pins", "code_pins"):
        if any(digest(Path(path).read_bytes()) != value for path, value in pre[group].items()):
            raise ValueError("local_preencode_source_drift")
    box = _client().get(SANDBOX)
    if box.process.exec("mkdir " + shlex.quote(REMOTE), timeout=20).exit_code != 0:
        raise ValueError("remote_dense_run_exists_or_unavailable")
    if box.process.exec("mkdir " + shlex.quote(REMOTE + "/cache-v1"), timeout=20).exit_code != 0:
        raise ValueError("remote_dense_cache_directory_failed")
    for name, path in files.items():
        box.fs.upload_file(str(path.resolve()), REMOTE + "/" + name)
    checks = {REMOTE + "/" + name: value for name, value in pins.items()}
    checks[BASE + "/models/legal-reranker-v2-int8/model-int8.onnx"] = MODEL_SHA
    checks[BASE + "/app/current/traffic_rag/runtime/retriever.py"] = RETRIEVER_SHA
    code = "import hashlib;from pathlib import Path;checks=" + repr(checks) + ";assert all(hashlib.sha256(Path(p).read_bytes()).hexdigest()==h for p,h in checks.items())"
    if box.process.exec("python3 -c " + shlex.quote(code), timeout=45).exit_code != 0:
        raise ValueError("remote_dense_pin_failed")
    request = {"remote_root": REMOTE, "input_pins": pins, "model_sha": MODEL_SHA, "retriever_sha": RETRIEVER_SHA,
        "provider_calls_in_retrieval": 0, "encoding_calls_in_retrieval": 0, "serving_mutations": 0, "retries": 0,
        "no_e5_model_upload": True, "latency_excludes_offline_encoding": True,
        "runner_sha256": digest(Path(__file__).read_bytes())}
    with (ROOT / "retrieval-request.json").open("x", encoding="utf-8") as stream:
        json.dump(request, stream, indent=2)
    print(json.dumps({"started": True, "planned_cases": 90, "arms": 3}), flush=True)
    result = box.process.exec(command(), timeout=1200)
    for line in str(result.result or "").splitlines():
        try:
            value = json.loads(line)
        except ValueError:
            continue
        if isinstance(value, dict) and set(value) == {"completed", "total"}:
            print(json.dumps(value), flush=True)
    if result.exit_code != 0:
        print(json.dumps({"complete": False, "error": "dense_retrieval_worker_failed"}))
        return 1
    for name in ("result.json", "sources.json"):
        with (ROOT / name).open("xb") as stream:
            stream.write(box.fs.download_file(REMOTE + "/" + name))
    print(json.dumps({"complete": True, "serving_changes": 0, "encoding_calls": 0}))
    return 0


def cli() -> int:
    try:
        return main()
    except Exception:
        # SDK exceptions can embed transport headers/body. Never print them.
        print(json.dumps({"complete": False, "error": "dense_benchmark_transport_or_pin_failed"}))
        return 1


if __name__ == "__main__":
    raise SystemExit(cli())
