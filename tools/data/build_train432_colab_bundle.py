"""Export immutable TRAIN subsets + validation; omit every test label."""
from __future__ import annotations
import hashlib
import json
import shutil
from pathlib import Path
from huggingface_hub import snapshot_download
from tools.data.all33_answer_units import ROOT, load_jsonl
from tools.data.verify_train432_readiness_baseline import verify as verify_baseline
from tools.data.freeze_train432_context_evaluation import verify as verify_evaluation, OUT as FROZEN

FLOW = ROOT / "reports/train432-ready-to-train-v1"
OUT = FLOW / "14-colab-bundle-v2"


def validation_cases() -> list[dict]:
    ids = {q["id"] for q in load_jsonl(FROZEN / "validation.jsonl")}
    pools = [p for p in load_jsonl(FROZEN / "pools.jsonl") if p["query_id"] in ids]
    labels = {(r["query_id"], r["candidate_chunk_id"]): r for r in load_jsonl(FROZEN / "judgments.jsonl") if r["query_id"] in ids}
    for pool in pools:
        for candidate in pool["candidates"]:
            receipt = labels[(pool["query_id"], candidate["chunk_id"])]
            candidate["relevance_verdict"] = receipt["verdict"]
            candidate["supported_fact_indices"] = receipt["supported_fact_indices"]
            candidate["fully_supported_fact_indices"] = receipt["fully_supported_fact_indices"]
    return pools


def main() -> None:
    if OUT.exists():
        raise FileExistsError(f"immutable_output_exists:{OUT}")
    if verify_baseline() or verify_evaluation()["gate"] != "PASS_FROZEN_ISOLATED_EVALUATION":
        raise ValueError("bundle_upstream_prerequisite_failed")
    lineage = json.loads((ROOT / "reports/train332-colab-v2/manifest.json").read_text(encoding="utf-8"))
    cached = Path(snapshot_download(lineage["base_model"], revision=lineage["base_model_revision"], local_files_only=True))
    bundle = OUT / "bundle"
    bundle.mkdir(parents=True)
    inputs = []
    def copy(source: Path, name: str) -> None:
        target = bundle / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
        inputs.append(source)
    for subset in ("S150", "S300", "S431"):
        copy(ROOT / "reports/train432-pretrain-v3/06-nested-safe-train431-v4" / subset / "train-pairs.jsonl", f"{subset}/train-pairs.jsonl")
    for name in ("config.json", "model.safetensors"):
        copy(cached / name, f"base-model/{name}")
    for source in (ROOT / "reports/train332-colab-v2/tokenizer").iterdir():
        if source.is_file():
            copy(source, f"tokenizer/{source.name}")
    copy(ROOT / "tools/data/train432_bundle_runtime.py", "runtime.py")
    frozen = FROZEN
    pools = validation_cases()
    (bundle / "validation.jsonl").write_text("".join(json.dumps(p, ensure_ascii=False, sort_keys=True) + "\n" for p in pools), encoding="utf-8")
    config = {"base_model": lineage["base_model"], "base_model_revision": lineage["base_model_revision"], "seed": 20261105, "epochs": 2, "learning_rate": 2e-5, "effective_batch_size": 8, "max_length": 384, "subsets": ["S150", "S300", "S431"], "selection": "validation only; test retained outside training bundle", "current_law_certified": False}
    (bundle / "config.json").write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8")
    (bundle / "requirements.txt").write_text("transformers==4.57.6\ntokenizers==0.22.2\nsafetensors==0.7.0\n", encoding="utf-8")
    cells = [
        {"cell_type": "markdown", "metadata": {}, "source": ["# TRAIN431 reproducible preflight\n", "Mount Drive, set BUNDLE, then run all cells. This notebook verifies data and forward/eval readiness; optimizer training is a separate controlled experiment.\n"]},
        {"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "source": ["from google.colab import drive\ndrive.mount('/content/drive')\nfrom pathlib import Path\nBUNDLE = Path('/content/drive/MyDrive/TRAIN_COLAB/train431-ready/bundle')\nassert (BUNDLE / 'manifest.json').is_file(), BUNDLE\n"]},
        {"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "source": ["import subprocess, sys\nsubprocess.run([sys.executable, '-m', 'pip', 'install', '-r', str(BUNDLE / 'requirements.txt')], check=True)\n"]},
        {"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "source": ["import subprocess, sys\nsubprocess.run([sys.executable, str(BUNDLE / 'runtime.py'), '--bundle', str(BUNDLE), '--output', str(BUNDLE.parent / 'colab-environment-report.json')], check=True)\n"]},
    ]
    (bundle / "train.ipynb").write_text(json.dumps({"nbformat": 4, "nbformat_minor": 5, "metadata": {"kernelspec": {"name": "python3", "display_name": "Python 3"}}, "cells": cells}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    files = {p.relative_to(bundle).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in bundle.rglob("*") if p.is_file()}
    manifest = {"schema": "train431-ready-bundle-v1", "sha256": files, "base_model": lineage["base_model"], "base_model_revision": lineage["base_model_revision"], "test_labels_exported": False, "source_inputs": {str(p.resolve()): hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs}, "validation_source_sha256": hashlib.sha256((frozen / "validation.jsonl").read_bytes()).hexdigest(), "model_trained": False}
    (bundle / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"bundle": str(bundle), "files": len(files), "bytes": sum(p.stat().st_size for p in bundle.rglob('*') if p.is_file()), "test_labels_exported": False}))


if __name__ == "__main__":
    main()
