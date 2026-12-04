"""Read-only verifier for all 102 BCA source bindings on correction v1."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "reports/unified37-train-ready-controller-v1/bca-corrected-source-bindings-v1"
BUILDER = Path(__file__).with_name("build_unified37_bca_corrected_source_bindings_v1.py")


def main():
    spec = importlib.util.spec_from_file_location("bca_corrected_source_bindings_v1_builder", BUILDER)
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
    assert summary["records"] == 102 and summary["status_counts"] == {"PASS_UNIQUE_SOURCE_BINDING": 102}
    assert not summary["target_locator_reverified"] and not summary["relation_closure_complete"]
    assert summary["train_admitted"] == 0 and summary["provider_calls"] == 0
    print("PASS BCA corrected-source binding: 102/102 unique source bindings; target/reverse closure still false; TRAIN=0")


if __name__ == "__main__":
    main()
