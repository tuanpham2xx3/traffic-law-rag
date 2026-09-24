"""Build a leak-resistant Colab bundle for traffic-law reranker training."""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import zipfile
from collections import defaultdict
from pathlib import Path
from typing import Any

from traffic_rag.runtime.retriever import (
    RETRIEVER_BM25_BASELINE,
    RETRIEVER_BM25_SAFE_ROUTER,
    RETRIEVER_STRUCTURAL_FRAMEWORK_RRF_CANDIDATE,
    RuntimeRetriever,
    RuntimeRetrieverConfig,
    run_variant,
)


BASELINE_VARIANT = "bm25_location_locked_structural_completion"
BASE_MODEL = "cross-encoder/mmarco-mMiniLMv2-L12-H384-v1"
COLAB_INSTALL_SOURCE = '''%pip -q uninstall -y diffusers
%pip -q install "protobuf>=5.29.1,<6" "sympy==1.13.3" "sentence-transformers>=5.1,<6" "datasets>=3,<5" "transformers>=4.48,<5" "accelerate>=1,<2" "optimum[onnxruntime]>=1.24,<3" scikit-learn
'''


def merge_rankings(*rankings: list[str]) -> list[str]:
    merged: list[str] = []
    seen: set[str] = set()
    for ranking in rankings:
        for chunk_id in ranking:
            if chunk_id not in seen:
                seen.add(chunk_id)
                merged.append(chunk_id)
    return merged


def load_external_rankings(path: Path, variant: str) -> dict[str, list[str]]:
    """Load label-free candidate rankings emitted by a retrieval benchmark."""
    report = json.loads(path.read_text(encoding="utf-8"))
    details = (report.get("details") or {}).get(variant)
    if not isinstance(details, list) or not details:
        raise ValueError(f"ranking variant not found: {variant}")
    rankings: dict[str, list[str]] = {}
    for row in details:
        case_id = str(row.get("id") or "")
        candidate_ids = [str(value) for value in row.get("candidate_chunk_ids", [])]
        if not case_id or not candidate_ids:
            raise ValueError(f"invalid external ranking row for variant {variant}")
        if case_id in rankings:
            raise ValueError(f"duplicate external ranking case: {case_id}")
        rankings[case_id] = candidate_ids
    return rankings


def _group_key(case: dict[str, Any]) -> str:
    relevant = sorted(str(value) for value in case.get("relevant_chunk_ids", []))
    return "|".join(relevant) or f"case:{case['id']}"


def split_grouped_cases(
    cases: list[dict[str, Any]], *, seed: int
) -> dict[str, list[dict[str, Any]]]:
    """Split by relevant-chunk signature so query variants cannot cross splits."""
    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for case in cases:
        groups[_group_key(case)].append(case)
    ordered = sorted(
        groups.items(),
        key=lambda item: hashlib.sha256(f"{seed}:{item[0]}".encode()).hexdigest(),
    )
    group_count = len(ordered)
    if group_count < 3:
        raise ValueError("at least three positive-chunk groups are required")
    train_groups = max(1, min(group_count - 2, round(group_count * 0.70)))
    validation_groups = max(
        1, min(group_count - train_groups - 1, round(group_count * 0.15))
    )
    splits = {"train": [], "validation": [], "test": []}
    for index, (_, rows) in enumerate(ordered):
        if index < train_groups:
            split = "train"
        elif index < train_groups + validation_groups:
            split = "validation"
        else:
            split = "test"
        splits[split].extend(rows)
    return splits


def validate_no_leakage(splits: dict[str, list[dict[str, Any]]]) -> None:
    owners: dict[str, str] = {}
    ids: set[str] = set()
    for split, cases in splits.items():
        for case in cases:
            case_id = str(case["id"])
            if case_id in ids:
                raise ValueError(f"duplicate case across splits: {case_id}")
            ids.add(case_id)
            key = _group_key(case)
            previous = owners.setdefault(key, split)
            if previous != split:
                raise ValueError(f"positive-chunk leakage: {key} in {previous} and {split}")
    if any(not splits[name] for name in ("train", "validation", "test")):
        raise ValueError("train, validation and test must all be non-empty")


def _compact_chunk(chunk: dict[str, Any]) -> dict[str, Any]:
    return {
        "chunk_id": str(chunk.get("chunk_id") or ""),
        "doc_id": str(chunk.get("doc_id") or ""),
        "text": str(chunk.get("text") or chunk.get("enriched_text") or ""),
        "article": chunk.get("article"),
        "clause": chunk.get("clause"),
        "point": chunk.get("point"),
        "source_pages": chunk.get("source_pages") or [],
    }


def build_examples(
    cases: list[dict[str, Any]],
    rankings: dict[str, list[str]],
    chunks: dict[str, dict[str, Any]],
    *,
    max_negatives: int,
) -> list[dict[str, Any]]:
    examples = []
    for case in cases:
        relevant_ids = [str(value) for value in case.get("relevant_chunk_ids", [])]
        missing = [chunk_id for chunk_id in relevant_ids if chunk_id not in chunks]
        if missing:
            raise ValueError(f"missing positive chunks for {case['id']}: {missing}")
        negative_ids = [
            chunk_id
            for chunk_id in rankings[str(case["id"])]
            if chunk_id not in relevant_ids and chunk_id in chunks
        ][:max_negatives]
        if not negative_ids:
            raise ValueError(f"no hard negatives for {case['id']}")
        positives = [_compact_chunk(chunks[chunk_id]) for chunk_id in relevant_ids]
        negatives = [_compact_chunk(chunks[chunk_id]) for chunk_id in negative_ids]
        examples.append(
            {
                "id": str(case["id"]),
                "query": str(case["query"]),
                "expected_doc_ids": [str(value) for value in case.get("expected_doc_ids", [])],
                "positive": positives[0],
                "additional_positives": positives[1:],
                "hard_negatives": negatives,
                "candidates": [
                    {**chunk, "relevant": chunk["chunk_id"] in relevant_ids}
                    for chunk in [*positives, *negatives]
                ],
            }
        )
    return examples


def build_notebook(drive_folder_name: str) -> dict[str, Any]:
    setup = f'''from google.colab import drive
drive.mount("/content/drive")

from pathlib import Path
ROOT = Path("/content/drive/MyDrive/{drive_folder_name}")
BUNDLE = ROOT / "bundle"
OUTPUT = ROOT / "output"
OUTPUT.mkdir(parents=True, exist_ok=True)
print("Bundle:", BUNDLE)
print("Output:", OUTPUT)
'''
    smoke = '''import sympy
import sympy.printing
import torch
print("Environment:", {"torch": torch.__version__, "sympy": sympy.__version__})
assert hasattr(sympy, "printing"), "SymPy installation is incompatible with PyTorch"
print("Training dependencies installed. Warnings about unused preinstalled Colab apps (for example gradio/diffusers) can be ignored.")
'''
    train = f'''import json, hashlib, subprocess, sys, time
from pathlib import Path
import torch
from datasets import Dataset
from sentence_transformers.cross_encoder import CrossEncoder, CrossEncoderTrainer, CrossEncoderTrainingArguments
from sentence_transformers.cross_encoder.losses import BinaryCrossEntropyLoss

BASE_MODEL = "{BASE_MODEL}"
print("CUDA:", torch.cuda.is_available(), torch.cuda.get_device_name(0) if torch.cuda.is_available() else "CPU")
assert torch.cuda.is_available(), "Hãy chọn T4 GPU trước khi Run all"

manifest = json.loads((BUNDLE / "manifest.json").read_text(encoding="utf-8"))
for rel, expected in manifest["sha256"].items():
    actual = hashlib.sha256((BUNDLE / rel).read_bytes()).hexdigest()
    assert actual == expected, f"Checksum sai: {{rel}}"

def load_jsonl(name):
    return [json.loads(line) for line in (BUNDLE / name).read_text(encoding="utf-8").splitlines() if line.strip()]

train_cases = load_jsonl("train.jsonl")
validation_cases = load_jsonl("validation.jsonl")
test_cases = load_jsonl("test.jsonl")

def pair_rows(cases):
    rows = []
    for case in cases:
        for positive in [case["positive"], *case.get("additional_positives", [])]:
            rows.append({{"sentence1": case["query"], "sentence2": positive["text"], "label": 1.0}})
        for negative in case["hard_negatives"]:
            rows.append({{"sentence1": case["query"], "sentence2": negative["text"], "label": 0.0}})
    return rows

train_ds = Dataset.from_list(pair_rows(train_cases)).shuffle(seed=20260924)
validation_ds = Dataset.from_list(pair_rows(validation_cases))
model = CrossEncoder(BASE_MODEL, num_labels=1, max_length=384)
loss = BinaryCrossEntropyLoss(model)
args = CrossEncoderTrainingArguments(
    output_dir=str(OUTPUT / "checkpoints"),
    num_train_epochs=4,
    per_device_train_batch_size=16,
    per_device_eval_batch_size=32,
    learning_rate=2e-5,
    warmup_ratio=0.1,
    fp16=True,
    eval_strategy="epoch",
    save_strategy="epoch",
    save_total_limit=2,
    logging_steps=10,
    load_best_model_at_end=True,
    metric_for_best_model="eval_loss",
    greater_is_better=False,
    report_to="none",
    seed=20260924,
)
trainer = CrossEncoderTrainer(model=model, args=args, train_dataset=train_ds, eval_dataset=validation_ds, loss=loss)
started = time.time()
trainer.train()
MODEL_DIR = OUTPUT / "model"
model.save_pretrained(str(MODEL_DIR))
print("Training seconds:", round(time.time() - started, 1))
'''
    evaluate = '''import numpy as np

def evaluate(cases, model):
    reciprocal = []
    all_hits = 0
    for case in cases:
        candidates = case["candidates"]
        scores = model.predict([(case["query"], row["text"]) for row in candidates], batch_size=32, show_progress_bar=False)
        order = np.argsort(-np.asarray(scores).reshape(-1))
        relevant_ranks = [rank for rank, index in enumerate(order, 1) if candidates[index]["relevant"]]
        reciprocal.append(1.0 / min(relevant_ranks) if relevant_ranks else 0.0)
        all_hits += int(len(relevant_ranks) == sum(row["relevant"] for row in candidates))
    return {"cases": len(cases), "mrr": float(np.mean(reciprocal)), "all_recall": all_hits / len(cases)}

results = {
    "base_model": BASE_MODEL,
    "validation": evaluate(validation_cases, model),
    "test": evaluate(test_cases, model),
    "manifest_commit": manifest["git_commit"],
}
(OUTPUT / "benchmark_results.json").write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps(results, ensure_ascii=False, indent=2))
'''
    export = '''import glob
ONNX_DIR = OUTPUT / "onnx"
subprocess.run(["optimum-cli", "export", "onnx", "--model", str(MODEL_DIR), "--task", "text-classification", "--library-name", "transformers", str(ONNX_DIR)], check=True)
from onnxruntime.quantization import QuantType, quantize_dynamic
onnx_files = list(ONNX_DIR.glob("*.onnx"))
assert onnx_files, "Không tìm thấy ONNX sau export"
quantize_dynamic(str(onnx_files[0]), str(ONNX_DIR / "model-int8.onnx"), weight_type=QuantType.QInt8)
print("Saved:", OUTPUT)
print("Hãy tải thư mục output hoặc dùng rclone để kéo về local.")
'''
    def code(source: str) -> dict[str, Any]:
        return {"cell_type": "code", "execution_count": None, "metadata": {}, "outputs": [], "source": source.splitlines(True)}
    return {
        "nbformat": 4,
        "nbformat_minor": 5,
        "metadata": {"accelerator": "GPU", "kernelspec": {"name": "python3", "display_name": "Python 3"}, "colab": {"gpuType": "T4"}},
        "cells": [
            {"cell_type": "markdown", "metadata": {}, "source": ["# Traffic RAG reranker training\n", "Chọn T4 GPU rồi bấm **Run all**. Không sửa cell.\n"]},
            code(setup), code(COLAB_INSTALL_SOURCE), code(smoke), code(train), code(evaluate), code(export),
        ],
    }


def build_environment_check_notebook(drive_folder_name: str) -> dict[str, Any]:
    def code(source: str) -> dict[str, Any]:
        return {"cell_type": "code", "execution_count": None, "metadata": {}, "outputs": [], "source": source.splitlines(True)}

    setup = f'''from google.colab import drive
drive.mount("/content/drive")

from pathlib import Path
ROOT = Path("/content/drive/MyDrive/{drive_folder_name}")
BUNDLE = ROOT / "bundle"
print("Checking:", ROOT)
'''
    check = '''import importlib
import importlib.metadata as metadata
import json
import shutil
import sys
import traceback
from pathlib import Path
from packaging.specifiers import SpecifierSet

checks = []

def record(name, passed, detail):
    checks.append({"name": name, "passed": bool(passed), "detail": str(detail)})
    print(("PASS" if passed else "FAIL"), "-", name, "-", detail)

def check_import(label, module_name):
    try:
        module = importlib.import_module(module_name)
        record(label, True, getattr(module, "__version__", "import OK"))
        return module
    except Exception as exc:
        record(label, False, f"{type(exc).__name__}: {exc}")
        return None

def check_version(distribution, requirement):
    try:
        version = metadata.version(distribution)
        record(f"version:{distribution}", version in SpecifierSet(requirement), f"{version} expected {requirement}")
    except Exception as exc:
        record(f"version:{distribution}", False, f"{type(exc).__name__}: {exc}")

record("python", (3, 10) <= sys.version_info[:2] < (3, 14), sys.version.split()[0])
for distribution, requirement in {
    "protobuf": ">=5.29.1,<6",
    "sympy": "==1.13.3",
    "sentence-transformers": ">=5.1,<6",
    "datasets": ">=3,<5",
    "transformers": ">=4.48,<5",
    "accelerate": ">=1,<2",
    "optimum": ">=1.24,<3",
}.items():
    check_version(distribution, requirement)

sympy = check_import("import:sympy", "sympy")
check_import("import:sympy.printing", "sympy.printing")
torch = check_import("import:torch", "torch")
check_import("import:transformers", "transformers")
check_import("import:sentence_transformers", "sentence_transformers")
check_import("import:datasets", "datasets")
check_import("import:accelerate", "accelerate")
onnxruntime = check_import("import:onnxruntime", "onnxruntime")
check_import("import:sklearn", "sklearn")
check_import("import:google.protobuf", "google.protobuf")

if torch is not None:
    cuda_ok = torch.cuda.is_available()
    gpu = torch.cuda.get_device_name(0) if cuda_ok else "No CUDA GPU"
    record("cuda", cuda_ok, gpu)
    if cuda_ok:
        props = torch.cuda.get_device_properties(0)
        record("gpu_memory", props.total_memory >= 12 * 1024**3, f"{props.total_memory / 1024**3:.1f} GiB")

try:
    from sentence_transformers.cross_encoder import CrossEncoder, CrossEncoderTrainer, CrossEncoderTrainingArguments
    from sentence_transformers.cross_encoder.losses import BinaryCrossEntropyLoss
    record("cross_encoder_training_api", True, "CrossEncoderTrainer + BinaryCrossEntropyLoss")
except Exception as exc:
    record("cross_encoder_training_api", False, f"{type(exc).__name__}: {exc}")

record("optimum-cli", shutil.which("optimum-cli") is not None, shutil.which("optimum-cli") or "not found")
record("bundle_directory", BUNDLE.is_dir(), BUNDLE)
manifest_path = BUNDLE / "manifest.json"
record("manifest.json", manifest_path.is_file(), manifest_path)

report = {
    "status": "PASS" if all(item["passed"] for item in checks) else "FAIL",
    "checks": checks,
}
report_path = ROOT / "environment_report.json"
report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
print("\\nReport:", report_path)
if report["status"] == "PASS":
    print("\\nCOLAB ENVIRONMENT: PASS - safe to run train_reranker.ipynb")
else:
    print("\\nCOLAB ENVIRONMENT: FAIL")
    failed = [item for item in checks if not item["passed"]]
    raise RuntimeError("Preflight failed: " + "; ".join(f'{item["name"]}: {item["detail"]}' for item in failed))
'''
    return {
        "nbformat": 4,
        "nbformat_minor": 5,
        "metadata": {"accelerator": "GPU", "kernelspec": {"name": "python3", "display_name": "Python 3"}, "colab": {"gpuType": "T4"}},
        "cells": [
            {"cell_type": "markdown", "metadata": {}, "source": ["# Colab environment check\n", "Chọn T4 GPU rồi bấm **Run all**. Notebook này chỉ kiểm tra môi trường, không huấn luyện.\n"]},
            code(setup),
            code(COLAB_INSTALL_SOURCE),
            code(check),
        ],
    }


def _write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--chunks", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--drive-folder-name", default="traffic-rag-reranker-v1")
    parser.add_argument("--max-negatives", type=int, default=8)
    parser.add_argument("--ranking-report", type=Path)
    parser.add_argument("--ranking-variant", default="structural_bm25_e5")
    parser.add_argument("--bundle-version", default="traffic-rag-reranker-v1")
    args = parser.parse_args()

    source = json.loads(args.report.read_text(encoding="utf-8"))
    cases = []
    for dataset in source["datasets"].values():
        cases.extend(row for row in dataset["results"] if row["variant"] == BASELINE_VARIANT)
    seen = set()
    cases = [case for case in cases if not (case["id"] in seen or seen.add(case["id"]))]
    splits = split_grouped_cases(cases, seed=20260924)
    validate_no_leakage(splits)

    retriever = RuntimeRetriever(RuntimeRetrieverConfig(variant=RETRIEVER_STRUCTURAL_FRAMEWORK_RRF_CANDIDATE, chunks_path=args.chunks, top_k=10, candidate_k=50))
    external_rankings = (
        load_external_rankings(args.ranking_report, args.ranking_variant)
        if args.ranking_report
        else {}
    )
    rankings = {}
    for case in cases:
        route_rankings = []
        for variant in (
            RETRIEVER_STRUCTURAL_FRAMEWORK_RRF_CANDIDATE,
            RETRIEVER_BM25_SAFE_ROUTER,
            RETRIEVER_BM25_BASELINE,
        ):
            rows, _ = run_variant(
                variant=variant,
                query=str(case["query"]),
                index=retriever.index,
                top_k=20,
                candidate_k=50,
            )
            route_rankings.append([str(row["chunk_id"]) for row in rows])
        case_id = str(case["id"])
        rankings[case_id] = merge_rankings(external_rankings.get(case_id, []), *route_rankings)

    out = args.out_dir
    if out.exists():
        shutil.rmtree(out)
    bundle = out / "bundle"
    bundle.mkdir(parents=True)
    split_examples = {}
    referenced_ids = set()
    for name, split_cases in splits.items():
        examples = build_examples(split_cases, rankings, retriever.chunks_by_id, max_negatives=args.max_negatives)
        split_examples[name] = examples
        _write_jsonl(bundle / f"{name}.jsonl", examples)
        for row in examples:
            referenced_ids.add(row["positive"]["chunk_id"])
            referenced_ids.update(item["chunk_id"] for item in row.get("additional_positives", []))
            referenced_ids.update(item["chunk_id"] for item in row["hard_negatives"])
    _write_jsonl(bundle / "chunks.jsonl", [_compact_chunk(retriever.chunks_by_id[chunk_id]) for chunk_id in sorted(referenced_ids)])

    notebook = build_notebook(args.drive_folder_name)
    (out / "train_reranker.ipynb").write_text(json.dumps(notebook, ensure_ascii=False, indent=2), encoding="utf-8")
    environment_check = build_environment_check_notebook(args.drive_folder_name)
    (out / "check_colab_environment.ipynb").write_text(json.dumps(environment_check, ensure_ascii=False, indent=2), encoding="utf-8")
    (out / "README.md").write_text("# Colab reranker bundle\n\nFirst run `check_colab_environment.ipynb`. If it reports PASS, open `train_reranker.ipynb`, select T4 GPU, then Run all. Outputs are written to Drive `output/`.\n", encoding="utf-8")
    tracked = ["train.jsonl", "validation.jsonl", "test.jsonl", "chunks.jsonl"]
    commit = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
    manifest = {
        "version": args.bundle_version,
        "git_commit": commit,
        "base_model": BASE_MODEL,
        "source_corpus": str(args.chunks),
        "source_report": str(args.report),
        "split_policy": "group_by_relevant_chunk_signature_70_15_15",
        "case_counts": {name: len(rows) for name, rows in split_examples.items()},
        "max_hard_negatives": args.max_negatives,
        "external_ranking_report": str(args.ranking_report) if args.ranking_report else None,
        "external_ranking_variant": args.ranking_variant if args.ranking_report else None,
        "sha256": {name: _sha256(bundle / name) for name in tracked},
    }
    (bundle / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    zip_path = out.with_suffix(".zip")
    if zip_path.exists():
        zip_path.unlink()
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in out.rglob("*"):
            if path.is_file():
                archive.write(path, path.relative_to(out.parent))
    print(json.dumps({"out_dir": str(out), "zip": str(zip_path), **manifest}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
