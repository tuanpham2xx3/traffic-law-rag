"""Build a create-only Colab bundle with frozen validation role metadata."""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "reports/train432-ready-to-train-v1/14-colab-bundle-v2/bundle"
CONTRACT_DIR = ROOT / "reports/train431-learning-curve-v1/00-contract-v2"
RUNNER = ROOT / "tools/eval/train431_learning_curve.py"
DEFAULT_OUT = ROOT / "reports/train431-learning-curve-v1/01-harness-preflight/bundle-v5"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def make_notebook() -> dict[str, Any]:
    cells = [
        {"cell_type": "markdown", "metadata": {}, "source": [
            "# TRAIN431 role-aware controlled learning curve\n",
            "This immutable bundle contains S150/S300/S431 and validation70 with separately hashed role labels.\n",
            "Test content and labels are not included. Run preflight before any training cell.\n"]},
        {"cell_type": "code", "execution_count": None, "metadata": {}, "outputs": [], "source": [
            "from google.colab import drive\n", "from pathlib import Path\n", "drive.mount('/content/drive')\n",
            "BUNDLE = Path('/content/drive/MyDrive/TRAIN_COLAB/train431-learning-curve-v2/bundle')\n",
            "RUNNER = BUNDLE / 'train431_learning_curve.py'\n",
            "OUTDIR = Path('/content/drive/MyDrive/TRAIN_COLAB/train431-learning-curve-v2')\n",
            "assert BUNDLE.is_dir() and RUNNER.is_file()\n"]},
        {"cell_type": "code", "execution_count": None, "metadata": {}, "outputs": [], "source": [
            "# CPU/data/role binding fixture: no model and no optimizer steps.\n",
            "!python {RUNNER} --bundle {BUNDLE} --output {OUTDIR / 'cpu-fixture.json'} --action cpu-fixture\n"]},
        {"cell_type": "code", "execution_count": None, "metadata": {}, "outputs": [], "source": [
            "# GPU forward/backward + tokenizer parity preflight; optimizer steps remain zero.\n",
            "!python {RUNNER} --bundle {BUNDLE} --output {OUTDIR / 'gpu-preflight.json'} --action gpu-preflight\n"]},
        {"cell_type": "code", "execution_count": None, "metadata": {}, "outputs": [], "source": [
            "# Explicit training cell: executes six optimizer runs. Run only after the separate training decision.\n",
            "RUNS = OUTDIR / 'training-runs'\n",
            "!python {RUNNER} --bundle {BUNDLE} --output {RUNS} --action train-all\n"]},
        {"cell_type": "code", "execution_count": None, "metadata": {}, "outputs": [], "source": [
            "# Validation-only selection; small groups are descriptive and zero-count groups are not measured.\n",
            "!python {RUNNER} --bundle {BUNDLE} --runs-dir {RUNS} --output {OUTDIR / 'selection.json'} --action select-validation\n"]},
    ]
    return {"cells": cells, "metadata": {"colab": {"name": "TRAIN431 role-aware controlled learning curve"},
        "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
        "language_info": {"name": "python", "version": "3.12"}}, "nbformat": 4, "nbformat_minor": 5}


def build(output: Path) -> dict[str, Any]:
    if output.exists():
        raise FileExistsError(f"immutable_output_exists:{output}")
    source_manifest = read_json(SOURCE / "manifest.json")
    if source_manifest.get("test_labels_exported") is not False:
        raise ValueError("source_bundle_contains_test_labels")
    contract = read_json(CONTRACT_DIR / "contract.json")
    contract_manifest = read_json(CONTRACT_DIR / "manifest.json")
    role_sidecar = CONTRACT_DIR / "validation-roles.jsonl"
    if contract.get("schema") != "train431-experiment-contract-v2" or contract.get("gate") != "PASS_EXPERIMENT_CONTRACT":
        raise ValueError("role_aware_contract_not_passed")
    for name, digest in contract_manifest.get("outputs", {}).items():
        if sha(CONTRACT_DIR / name) != digest:
            raise ValueError(f"role_aware_contract_output_hash_mismatch:{name}")
    if contract.get("role_sidecar", {}).get("sha256") != sha(role_sidecar):
        raise ValueError("role_aware_sidecar_contract_hash_mismatch")

    output.mkdir(parents=True)
    try:
        names = ["config.json", "requirements.txt", "validation.jsonl",
                 "base-model/config.json", "base-model/model.safetensors",
                 "S150/train-pairs.jsonl", "S300/train-pairs.jsonl", "S431/train-pairs.jsonl",
                 "tokenizer/config.json", "tokenizer/sentencepiece.bpe.model", "tokenizer/special_tokens_map.json",
                 "tokenizer/tokenizer.json", "tokenizer/tokenizer_config.json"]
        for name in names:
            src, dst = SOURCE / name, output / name
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
        shutil.copy2(CONTRACT_DIR / "contract.json", output / "contract.json")
        shutil.copy2(role_sidecar, output / "validation-roles.jsonl")
        shutil.copy2(RUNNER, output / "train431_learning_curve.py")
        (output / "train431_learning_curve.ipynb").write_text(
            json.dumps(make_notebook(), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        (output / "README.md").write_text(
            "# TRAIN431 role-aware controlled learning curve\n\n"
            "Bundle v5 adds independently reviewed validation role metadata as a sidecar bound to query IDs and query hashes. "
            "The frozen validation and TRAIN rows are copied from the accepted parent bundle; test data is excluded.\n\n"
            "Run the CPU fixture and Colab GPU preflight before training. Selection uses all 70 validation queries for macro gates. "
            "Topic, risk, difficulty, style and diagnostic groups with at least five rows receive the declared nDCG guard; "
            "smaller groups are descriptive-only and empty groups are not measured in revision v1.\n\n"
            "Training remains six runs (S150/S300/S431 x epoch 1/2). The explicit notebook training cell performs optimizer steps; "
            "the builder and preflight do not. The locked test is not packaged.\n", encoding="utf-8")
        files = sorted(p.relative_to(output).as_posix() for p in output.rglob("*") if p.is_file())
        manifest = {"schema": "train431-learning-curve-bundle-v2",
                    "parent_bundle_manifest_sha256": sha(SOURCE / "manifest.json"),
                    "contract_manifest_sha256": sha(CONTRACT_DIR / "manifest.json"),
                    "contract_sha256": sha(output / "contract.json"),
                    "validation_roles_sha256": sha(output / "validation-roles.jsonl"),
                    "base_model_revision": source_manifest["base_model_revision"],
                    "test_labels_exported": False, "model_trained": False,
                    "sha256": {name: sha(output / name) for name in files}}
        (output / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        return {"gate": "PASS_ROLE_AWARE_BUNDLE_BUILD", "bundle": str(output), "file_count": len(files),
                "total_bytes": sum((output / name).stat().st_size for name in files),
                "validation_roles": 70, "test_labels_exported": False, "model_trained": False,
                "manifest_sha256": sha(output / "manifest.json")}
    except Exception:
        shutil.rmtree(output, ignore_errors=True)
        raise


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    print(json.dumps(build(args.output.resolve()), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
