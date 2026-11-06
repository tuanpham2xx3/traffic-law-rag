"""Create an immutable Colab bundle derived from the accepted TRAIN431 bundle."""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "reports/train432-ready-to-train-v1/14-colab-bundle-v2/bundle"
CONTRACT = ROOT / "reports/train431-learning-curve-v1/00-contract/contract.json"
DEFAULT_OUTPUT = ROOT / "reports/train431-learning-curve-v1/01-harness-preflight/bundle"
CONTRACT_DIR = ROOT / "reports/train431-learning-curve-v1/00-contract"
RUNNER = ROOT / "tools/eval/train431_learning_curve.py"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def notebook() -> dict[str, Any]:
    cells = [
        {"cell_type": "markdown", "metadata": {}, "source": [
            "# TRAIN431 controlled learning curve\n",
            "This notebook runs the frozen experiment bundle. Do not alter the dataset, configuration, or validation labels.\n",
            "The locked test is not included. The runner will hold model selection until topic/risk labels are added to the frozen validation artifact.\n"]},
        {"cell_type": "code", "execution_count": None, "metadata": {}, "outputs": [], "source": [
            "from google.colab import drive\n", "from pathlib import Path\n", "drive.mount('/content/drive')\n",
            "BUNDLE = Path('/content/drive/MyDrive/TRAIN_COLAB/train431-learning-curve-v1/bundle')\n",
            "RUNNER = BUNDLE / 'train431_learning_curve.py'\n",
            "OUT = Path('/content/drive/MyDrive/TRAIN_COLAB/train431-learning-curve-v1/cpu-fixture.json')\n",
            "assert BUNDLE.is_dir() and RUNNER.is_file()\n"]},
        {"cell_type": "code", "execution_count": None, "metadata": {}, "outputs": [], "source": [
            "# Hash and data-shape preflight. This cell does not load a model or perform optimizer steps.\n",
            "!python {RUNNER} --bundle {BUNDLE} --output {OUT} --action cpu-fixture\n"]},
        {"cell_type": "code", "execution_count": None, "metadata": {}, "outputs": [], "source": [
            "# GPU forward/backward and tokenizer parity preflight. No optimizer step is performed.\n",
            "GPU_PREFLIGHT = Path('/content/drive/MyDrive/TRAIN_COLAB/train431-learning-curve-v1/gpu-preflight.json')\n",
            "!python {RUNNER} --bundle {BUNDLE} --output {GPU_PREFLIGHT} --action gpu-preflight\n"]},
        {"cell_type": "code", "execution_count": None, "metadata": {}, "outputs": [], "source": [
            "# Explicit training stage: 6 checkpoints, validation only. This cell performs optimizer steps.\n",
            "RUNS = Path('/content/drive/MyDrive/TRAIN_COLAB/train431-learning-curve-v1/training-runs')\n",
            "!python {RUNNER} --bundle {BUNDLE} --output {RUNS} --action train-all\n"]},
        {"cell_type": "code", "execution_count": None, "metadata": {}, "outputs": [], "source": [
            "# Validation-only model selection. It will HOLD if frozen topic/risk labels are unavailable.\n",
            "SELECTION = Path('/content/drive/MyDrive/TRAIN_COLAB/train431-learning-curve-v1/selection.json')\n",
            "!python {RUNNER} --bundle {BUNDLE} --runs-dir {RUNS} --output {SELECTION} --action select-validation\n"]},
    ]
    return {"cells": cells, "metadata": {"colab": {"name": "TRAIN431 controlled learning curve"},
        "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
        "language_info": {"name": "python", "version": "3.12"}}, "nbformat": 4, "nbformat_minor": 5}


def build(output: Path) -> dict[str, Any]:
    if output.exists():
        raise FileExistsError(f"immutable_output_exists:{output}")
    source_manifest = json.loads((SOURCE / "manifest.json").read_text(encoding="utf-8"))
    if source_manifest.get("test_labels_exported") is not False:
        raise ValueError("source_bundle_contains_test_labels")
    contract_manifest = json.loads((CONTRACT_DIR / "manifest.json").read_text(encoding="utf-8"))
    contract = json.loads(CONTRACT.read_text(encoding="utf-8"))
    if contract.get("gate") != "PASS_EXPERIMENT_CONTRACT":
        raise ValueError("experiment_contract_not_passed")
    if contract_manifest.get("outputs", {}).get("contract.json") != sha(CONTRACT):
        raise ValueError("frozen_contract_output_hash_mismatch")
    expected_inputs = {
        "readiness_status": ROOT / "reports/train432-ready-to-train-v1/15-final-acceptance-v1/STATUS.json",
        "readiness_manifest": ROOT / "reports/train432-ready-to-train-v1/15-final-acceptance-v1/manifest.json",
        "evaluation_manifest": ROOT / "reports/train432-ready-to-train-v1/13-frozen-context-evaluation-v2/manifest.json",
        "parent_bundle_manifest": SOURCE / "manifest.json",
    }
    for input_name, path in expected_inputs.items():
        if contract_manifest.get("inputs", {}).get(input_name) != sha(path):
            raise ValueError(f"frozen_contract_input_hash_mismatch:{input_name}")
    output.mkdir(parents=True)
    try:
        names = ["config.json", "requirements.txt", "validation.jsonl",
                 "base-model/config.json", "base-model/model.safetensors",
                 "S150/train-pairs.jsonl", "S300/train-pairs.jsonl", "S431/train-pairs.jsonl",
                 "tokenizer/config.json", "tokenizer/sentencepiece.bpe.model", "tokenizer/special_tokens_map.json",
                 "tokenizer/tokenizer.json", "tokenizer/tokenizer_config.json"]
        for name in names:
            src = SOURCE / name
            dst = output / name
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
        (output / "contract.json").write_bytes(CONTRACT.read_bytes())
        shutil.copy2(RUNNER, output / "train431_learning_curve.py")
        (output / "train431_learning_curve.ipynb").write_text(json.dumps(notebook(), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        (output / "README.md").write_text(
            "# TRAIN431 controlled learning curve\n\n"
            "Upload the contents of this folder to `MyDrive/TRAIN_COLAB/train431-learning-curve-v1/bundle/`. "
            "Open `train431_learning_curve.ipynb` in Colab and select a T4 or L4 GPU. Run the CPU/data preflight, "
            "then GPU preflight. Only after both pass, run the explicit training cell.\n\n"
            "The package contains S150/S300/S431, 70 validation pools, the pinned base model and tokenizer. It contains "
            "no locked-test labels. Training is six runs (three subsets by epochs 1 and 2). Selection is validation-only. "
            "The current frozen validation artifact lacks authoritative topic/risk labels, so selection is expected to HOLD "
            "until those labels are added in a new, reviewed evaluation revision. Do not open the locked test while held.\n",
            encoding="utf-8")
        listed = sorted(p.relative_to(output).as_posix() for p in output.rglob("*") if p.is_file())
        manifest = {"schema": "train431-learning-curve-bundle-v1",
                    "parent_bundle_manifest_sha256": sha(SOURCE / "manifest.json"),
                    "contract_sha256": sha(output / "contract.json"),
                    "base_model_revision": source_manifest["base_model_revision"],
                    "test_labels_exported": False,
                    "model_trained": False,
                    "sha256": {name: sha(output / name) for name in listed}}
        (output / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        return {"gate": "PASS_BUNDLE_BUILD", "bundle": str(output), "file_count": len(listed),
                "total_bytes": sum((output / name).stat().st_size for name in listed), "test_labels_exported": False,
                "manifest_sha256": sha(output / "manifest.json")}
    except Exception:
        shutil.rmtree(output, ignore_errors=True)
        raise


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    print(json.dumps(build(args.output.resolve()), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
