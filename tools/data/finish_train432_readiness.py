"""Resume final acceptance stages from verified receipts without user prompts.

Review holds are reported explicitly. This command never invents labels, changes
sources, runs optimizer steps, or opens locked test model metrics.
"""
from __future__ import annotations
import json
import os
import subprocess
import sys
from tools.data.all33_answer_units import ROOT
from tools.data.verify_train432_context_pool_reviews import verify as review_gate
from tools.data.freeze_train432_context_evaluation import OUT as EVALUATION, derive, verify as evaluation_gate
from tools.data.build_train432_colab_bundle import OUT as BUNDLE_STAGE, main as build_bundle
from tools.data.verify_train432_colab_bundle import verify as bundle_gate
from tools.data.train432_readiness_artifacts import snapshot, encode
from tools.data.train432_readiness_supervisor import inspect


def run() -> dict:
    reviews = review_gate()
    if reviews["gate"] != "PASS_CONTEXT_POOL_REVIEW":
        return {"gate": "HOLD_CONTEXT_LABEL_REVIEW", "reviewed_pairs": reviews["reviewed_pairs"], "expected_pairs": 8500, "uncertain": reviews["uncertain"], "errors": reviews["errors"], "model_training_authorized": False, "next_action": "Complete assigned review shards and fix only evidence-backed HOLDs; rerun this command."}
    if not EVALUATION.exists():
        files, _, inputs = derive()
        snapshot(EVALUATION, files, inputs)
    evaluation = evaluation_gate()
    if evaluation["gate"] != "PASS_FROZEN_ISOLATED_EVALUATION":
        return {"gate": "HOLD_EVALUATION_REFREEZE", "errors": evaluation["errors"], "model_training_authorized": False}
    if not BUNDLE_STAGE.exists():
        build_bundle()
    if not (BUNDLE_STAGE / "dry-run.json").is_file():
        environment = {**os.environ, "HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1", "TOKENIZERS_PARALLELISM": "false"}
        subprocess.run([sys.executable, "-I", str(BUNDLE_STAGE / "bundle/runtime.py"), "--bundle", str(BUNDLE_STAGE / "bundle"), "--output", str(BUNDLE_STAGE / "dry-run.json")], check=True, env=environment)
    checked_bundle = bundle_gate()
    if checked_bundle["gate"] != "PASS_REPRODUCIBLE_COLAB_BUNDLE":
        return {"gate": "HOLD_REPRODUCIBLE_BUNDLE", "errors": checked_bundle["errors"], "model_training_authorized": False}
    result = inspect()
    final = ROOT / "reports/train432-ready-to-train-v1/15-final-acceptance-v1"
    if result["gate"] == "READY_TO_TRAIN" and not final.exists():
        snapshot(final, {"STATUS.json": encode(result), "bundle-check.json": encode(checked_bundle)}, [EVALUATION / "manifest.json", BUNDLE_STAGE / "bundle/manifest.json", BUNDLE_STAGE / "dry-run.json", ROOT / "tools/data/train432_readiness_supervisor.py"])
    return result


if __name__ == "__main__":
    result = run()
    print(json.dumps(result, ensure_ascii=False, indent=2))
    raise SystemExit(0 if result["gate"] == "READY_TO_TRAIN" else 2)
