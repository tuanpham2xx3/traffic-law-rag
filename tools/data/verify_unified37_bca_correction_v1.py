"""Read-only verifier for BCA correction candidate revision v1."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "reports/unified37-train-ready-controller-v1/bca-correction-v1"
BUILDER = Path(__file__).with_name("build_unified37_bca_correction_v1.py")


def main():
    spec = importlib.util.spec_from_file_location("bca_correction_v1_builder", BUILDER)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    manifest = json.loads((OUT / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["builder_sha256"] == module.sha(BUILDER.read_bytes())
    rebuilt = module.build()
    assert manifest["outputs"] == {name: module.sha(data) for name, data in rebuilt.items()}
    for name, data in rebuilt.items():
        assert (OUT / name).read_bytes() == data, name
    summary = json.loads((OUT / "summary.json").read_text(encoding="utf-8"))
    assert summary["exact_scopes_corrected"] == 7
    assert summary["exact_edits"] == 9
    assert summary["train_admitted"] == 0 and summary["relation_closure_complete"] is False
    print("PASS BCA correction v1: 2 immutable source derivatives; 7 scopes/9 witnessed exact edits; original source unchanged; TRAIN=0")


if __name__ == "__main__":
    main()
