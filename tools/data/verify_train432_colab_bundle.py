"""Verify bundle provenance and the actual isolated-process dry-run receipt."""
import hashlib
import json
import math
from pathlib import Path
from tools.data.all33_answer_units import ROOT, load_jsonl
from tools.data.build_train432_colab_bundle import OUT, validation_cases
from tools.data.train432_bundle_runtime import verify_bundle
from tools.data.freeze_train432_context_evaluation import OUT as FROZEN, verify as verify_evaluation


def verify() -> dict:
    bundle = OUT / "bundle"
    result = {"gate": "HOLD_REPRODUCIBLE_COLAB_BUNDLE", "subsets": ["S150", "S300", "S431"], "validation_questions": 0, "test_labels_exported": False, "fresh_runtime_dry_run": "PENDING", "cuda_colab_runtime_verified": False, "errors": []}
    if not (bundle / "manifest.json").is_file() or not (OUT / "dry-run.json").is_file():
        result["errors"] = ["bundle_or_dryrun_receipt_missing"]
        return result
    try:
        m = verify_bundle(bundle)
        errors = result["errors"]
        lineage = json.loads((ROOT / "reports/train332-colab-v2/manifest.json").read_text(encoding="utf-8"))
        from huggingface_hub import snapshot_download
        cached = Path(snapshot_download(lineage["base_model"], revision=lineage["base_model_revision"], local_files_only=True))
        copy_bindings = {"runtime.py": ROOT / "tools/data/train432_bundle_runtime.py"}
        copy_bindings.update({f"base-model/{name}": cached / name for name in ("config.json", "model.safetensors")})
        copy_bindings.update({f"tokenizer/{p.name}": p for p in (ROOT / "reports/train332-colab-v2/tokenizer").iterdir() if p.is_file()})
        copy_bindings.update({f"{s}/train-pairs.jsonl": ROOT / "reports/train432-pretrain-v3/06-nested-safe-train431-v4" / s / "train-pairs.jsonl" for s in ("S150", "S300", "S431")})
        if set(m.get("source_inputs", {})) != {str(p.resolve()) for p in copy_bindings.values()}:
            errors.append("bundle_source_input_set_mismatch")
        for name, source in copy_bindings.items():
            if not (bundle / name).is_file() or (bundle / name).read_bytes() != source.read_bytes():
                errors.append(f"bundle_lineage_byte_mismatch:{name}")
        allowed = set(copy_bindings) | {"validation.jsonl", "config.json", "requirements.txt", "train.ipynb"}
        if set(m["sha256"]) != allowed:
            errors.append("bundle_file_allowlist_mismatch")
        config = json.loads((bundle / "config.json").read_text(encoding="utf-8"))
        for key, expected in {"base_model": lineage["base_model"], "base_model_revision": lineage["base_model_revision"], "seed": 20261105, "epochs": 2, "learning_rate": 2e-5, "effective_batch_size": 8, "max_length": 384, "subsets": ["S150", "S300", "S431"], "current_law_certified": False}.items():
            if config.get(key) != expected:
                errors.append(f"bundle_config_contract:{key}")
        checked = verify_evaluation()
        if checked["gate"] != "PASS_FROZEN_ISOLATED_EVALUATION":
            errors.append("frozen_context_evaluation_not_pass")
        for source, expected in m["source_inputs"].items():
            p = Path(source)
            if not p.is_file() or hashlib.sha256(p.read_bytes()).hexdigest() != expected:
                errors.append(f"bundle_source_hash_changed:{p.name}")
        for subset in ("S150", "S300", "S431"):
            original = ROOT / "reports/train432-pretrain-v3/06-nested-safe-train431-v4" / subset / "train-pairs.jsonl"
            if (bundle / subset / "train-pairs.jsonl").read_bytes() != original.read_bytes():
                errors.append(f"bundle_subset_not_byte_identical:{subset}")
        ids = {q["id"] for q in load_jsonl(FROZEN / "validation.jsonl")}
        val = load_jsonl(bundle / "validation.jsonl")
        if len(val) != 70 or {q["query_id"] for q in val} != ids or any(q["split"] != "validation" for q in val):
            errors.append("bundle_validation_set_invalid")
        if val != validation_cases():
            errors.append("bundle_validation_passage_or_labels_changed")
        result["validation_questions"] = len(val)
        if m.get("test_labels_exported") is not False or any("test" in p.name.casefold() for p in bundle.rglob("*") if p.is_file()):
            errors.append("test_data_in_bundle")
        runtime = ROOT / "tools/data/train432_bundle_runtime.py"
        if (bundle / "runtime.py").read_bytes() != runtime.read_bytes():
            errors.append("dryrun_runtime_source_changed")
        dry = json.loads((OUT / "dry-run.json").read_text(encoding="utf-8"))
        if dry.get("gate") != "PASS_OFFLINE_ONE_BATCH_DRY_RUN" or dry.get("bundle_manifest_sha256") != hashlib.sha256((bundle / "manifest.json").read_bytes()).hexdigest() or dry.get("train_forward_shape") != [2, 1] or dry.get("validation_forward_count") != 2 or dry.get("optimizer_steps") != 0 or dry.get("tokenizer_id_parity") is not True:
            errors.append("dryrun_receipt_contract_failed")
        if not isinstance(dry.get("finite_bce_loss"), (int, float)) or not math.isfinite(dry["finite_bce_loss"]) or dry.get("validation_questions") != 70 or dry.get("model_trained") is not False or dry.get("test_labels_exported") is not False:
            errors.append("dryrun_finiteness_and_authority_contract_failed")
        result["fresh_runtime_dry_run"] = "PASS" if not errors else "HOLD"
        result["gate"] = "PASS_REPRODUCIBLE_COLAB_BUNDLE" if not errors else "HOLD_REPRODUCIBLE_COLAB_BUNDLE"
        result["dryrun_environment"] = dry.get("environment")
        return result
    except (OSError, ValueError, KeyError, TypeError) as exc:
        result["errors"].append(str(exc))
        return result


if __name__ == "__main__":
    result = verify()
    print(json.dumps(result, ensure_ascii=False, indent=2))
    raise SystemExit(0 if result["gate"] == "PASS_REPRODUCIBLE_COLAB_BUNDLE" else 2)
