"""Portable offline preflight for the source-relative reranker experiment."""
from __future__ import annotations
import argparse
import hashlib
import importlib.metadata
import json
import platform
from pathlib import Path


def verify_bundle(bundle: Path) -> dict:
    manifest = json.loads((bundle / "manifest.json").read_text(encoding="utf-8"))
    for name, expected in manifest["sha256"].items():
        path = (bundle / name).resolve()
        if Path(name).is_absolute() or not path.is_relative_to(bundle.resolve()):
            raise ValueError(f"bundle_unsafe_path:{name}")
        if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            raise ValueError(f"bundle_hash_mismatch:{name}")
    names = set(manifest["sha256"])
    actual = {p.relative_to(bundle).as_posix() for p in bundle.rglob("*") if p.is_file() and p != bundle / "manifest.json"}
    if names != actual:
        raise ValueError("bundle_unmanifested_or_missing_files")
    required = {"validation.jsonl", "config.json", "runtime.py", "train.ipynb", "tokenizer/tokenizer.json", "base-model/config.json", "base-model/model.safetensors", *(f"{s}/train-pairs.jsonl" for s in ("S150", "S300", "S431"))}
    if not required.issubset(names) or any("test" in name.casefold() for name in names):
        raise ValueError("bundle_required_files_or_test_exclusion_failed")
    return manifest


def dry_run(bundle: Path, output: Path) -> dict:
    import torch
    from transformers import AutoTokenizer, AutoModelForSequenceClassification
    from tokenizers import Tokenizer
    manifest = verify_bundle(bundle)
    config = json.loads((bundle / "config.json").read_text(encoding="utf-8"))
    tokenizer = AutoTokenizer.from_pretrained(bundle / "tokenizer", local_files_only=True)
    rust = Tokenizer.from_file(str(bundle / "tokenizer/tokenizer.json"))
    rust.no_truncation()
    pairs = [json.loads(line) for line in (bundle / "S150/train-pairs.jsonl").read_text(encoding="utf-8").splitlines()]
    sample = pairs[:2]
    for row in sample:
        if tokenizer(row["query"], row["passage"])["input_ids"] != rust.encode(row["query"], row["passage"]).ids:
            raise ValueError("tokenizer_id_parity_failed")
    torch.set_num_threads(2)
    torch.manual_seed(config["seed"])
    model = AutoModelForSequenceClassification.from_pretrained(bundle / "base-model", local_files_only=True).eval()
    encoded = tokenizer([r["query"] for r in sample], [r["passage"] for r in sample], padding=True, truncation=True, max_length=384, return_tensors="pt")
    with torch.inference_mode():
        logits = model(**encoded).logits.float()
        labels = torch.tensor([r["label"] for r in sample], dtype=torch.float32)
        loss = torch.nn.functional.binary_cross_entropy_with_logits(logits.reshape(-1), labels)
    if tuple(logits.shape) != (2, 1) or not torch.isfinite(logits).all() or not torch.isfinite(loss):
        raise ValueError("one_batch_forward_or_loss_invalid")
    validation = [json.loads(line) for line in (bundle / "validation.jsonl").read_text(encoding="utf-8").splitlines()]
    case = validation[0]
    candidates = case["candidates"][:2]
    with torch.inference_mode():
        eval_batch = tokenizer([case["query"]] * len(candidates), [c["passage"] for c in candidates], padding=True, truncation=True, max_length=384, return_tensors="pt")
        scores = model(**eval_batch).logits.reshape(-1)
    if len(validation) != 70 or not torch.isfinite(scores).all():
        raise ValueError("validation_forward_invalid")
    result = {"gate": "PASS_OFFLINE_ONE_BATCH_DRY_RUN", "environment": "fresh isolated Python subprocess; installed local libraries", "python": platform.python_version(), "versions": {n: importlib.metadata.version(n) for n in ("torch", "transformers", "tokenizers", "safetensors")}, "device": "cpu", "cuda_colab_runtime_verified": False, "bundle_manifest_sha256": hashlib.sha256((bundle / "manifest.json").read_bytes()).hexdigest(), "tokenizer_id_parity": True, "train_forward_shape": list(logits.shape), "finite_bce_loss": float(loss), "validation_forward_count": len(scores), "validation_questions": len(validation), "optimizer_steps": 0, "model_trained": False, "test_labels_exported": False}
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(dry_run(args.bundle.resolve(), args.output.resolve()), ensure_ascii=False, indent=2))
