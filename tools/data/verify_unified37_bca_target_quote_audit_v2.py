"""Read-only verifier for BCA target-side quote audit v2."""
from __future__ import annotations

import importlib.util
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "reports/unified37-train-ready-controller-v1/bca-target-quote-audit-v2"
LINEAGE = ROOT / "reports/unified37-train-ready-controller-v1/bca-target-quote-audit-lineage-v1.json"
BUILDER = Path(__file__).with_name("build_unified37_bca_target_quote_audit_v2.py")


def main() -> None:
    spec = importlib.util.spec_from_file_location("bca_target_quote_audit_v2_builder", BUILDER)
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
    assert summary["schema"] == "unified37-bca-target-quote-audit-v2"
    assert summary["records"] == 102
    assert summary["status_counts"] == {
        "PASS_UNIQUE_TARGET_QUOTE_TEXT": 56,
        "ADDED_TARGET_ABSENCE_AND_PAYLOAD_PROOF_REQUIRED": 8,
        "BLOCKED_TARGET_QUOTE_NOT_UNIQUE_IN_PINNED_TEXT": 8,
        "REPLACED_APPENDIX_TARGET_PAYLOAD_BINDING_REQUIRED": 4,
        "BLOCKED_EXTERNAL_TARGET_SOURCE_NOT_IN_SELECTED37": 26,
    }
    records = [json.loads(line) for line in (OUT / "target-bindings.jsonl").read_text(encoding="utf-8").splitlines() if line]
    appendix_replacements = [r for r in records if r["status"] == "REPLACED_APPENDIX_TARGET_PAYLOAD_BINDING_REQUIRED"]
    assert len(appendix_replacements) == 4
    assert all(r["operation"] == "replaces" and r["target_provisions"] and
               str(r["target_provisions"][0]).startswith("Ph\u1ee5 l\u1ee5c") for r in appendix_replacements)
    additions = [r for r in records if r["status"] == "ADDED_TARGET_ABSENCE_AND_PAYLOAD_PROOF_REQUIRED"]
    assert len(additions) == 8 and all(r["operation"] == "adds" for r in additions)
    assert summary["target_locator_reverified"] is False
    assert summary["relation_closure_complete"] is False
    assert summary["train_admitted"] == 0 and summary["provider_calls"] == 0
    lineage = json.loads(LINEAGE.read_text(encoding="utf-8"))
    assert lineage["current_revision"] == "bca-target-quote-audit-v2"
    for section in ("dispositions", "invalidated_v1", "current_v2"):
        item = lineage[section]
        actual = hashlib.sha256((ROOT / item["path"]).read_bytes()).hexdigest()
        assert actual == item["sha256"], section
    assert lineage["invalidated_v1"]["disposition"] == "INVALIDATED_DO_NOT_USE_FOR_CURRENT_COUNTS"
    assert lineage["current_v2"]["status_counts"] == summary["status_counts"]
    assert lineage["scope_limits"] == {
        "target_locator_reverified": False,
        "relation_closure_complete": False,
        "train_admitted": 0,
    }
    print("PASS BCA target audit v2: 56 unique-text bindings; 8 additions gated; 8 target quote mismatches; 4 appendix replacements gated; 26 external; closure/TRAIN=0")


if __name__ == "__main__":
    main()
