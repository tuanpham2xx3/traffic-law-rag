"""Read-only verifier for bounded BCA target-quote audit v1."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "reports/unified37-train-ready-controller-v1/bca-target-quote-audit-v1"
BUILDER = Path(__file__).with_name("build_unified37_bca_target_quote_audit_v1.py")


def main():
    spec = importlib.util.spec_from_file_location("bca_target_quote_audit_v1_builder", BUILDER)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    manifest = json.loads((OUT / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["builder_sha256"] == module.sha(BUILDER.read_bytes())
    outputs = module.build()
    assert manifest["outputs"] == {name: module.sha(data) for name, data in outputs.items()}
    for name, data in outputs.items():
        assert (OUT / name).read_bytes() == data, name
    summary = json.loads((OUT / "summary.json").read_text(encoding="utf-8"))
    assert summary["records"] == 102
    assert summary["status_counts"] == {
        "PASS_UNIQUE_TARGET_QUOTE_TEXT": 56,
        "BLOCKED_TARGET_QUOTE_NOT_UNIQUE_IN_PINNED_TEXT": 16,
        "ADDITION_TARGET_PAYLOAD_BINDING_REQUIRED": 4,
        "BLOCKED_EXTERNAL_TARGET_SOURCE_NOT_IN_SELECTED37": 26,
    }
    assert summary["target_locator_reverified"] is False and summary["relation_closure_complete"] is False
    assert summary["train_admitted"] == 0 and summary["provider_calls"] == 0
    print("PASS BCA bounded target audit: 56 unique local texts; 16 unresolved; 4 addition payloads; 26 external; closure/TRAIN=0")


if __name__ == "__main__":
    main()
