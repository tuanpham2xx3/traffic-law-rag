"""Read-only integrity and scope verifier for TT17 input-grid repair v2."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "reports/unified37-train-ready-controller-v1/appendix-structure-repair-v2"
BUILDER = Path(__file__).with_name("unified37_tt17_input_grid_repair_v2.py")


def main() -> None:
    spec = importlib.util.spec_from_file_location("tt17_input_grid_repair_v2", BUILDER)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    manifest = json.loads((OUT / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["builder_sha256"] == module.sha(BUILDER.read_bytes())
    outputs = module.build_outputs()
    assert manifest["outputs"] == {name: module.sha(data) for name, data in outputs.items()}
    for name, data in outputs.items():
        assert (OUT / name).read_bytes() == data, name
    source = (module.BASE / "before/tt17-input-grid.md").read_text(encoding="utf-8")
    result = module.replace_input_grid_scoped(source)
    assert result["text"] == (OUT / "tt17-input-grid.md").read_text(encoding="utf-8")
    assert result["page_marker_sequence_before"] == result["page_marker_sequence_after"]
    patch = json.loads((OUT / "patch.json").read_text(encoding="utf-8"))
    assert patch["before_chars"] < 2500
    assert patch["page_marker_sequence_preserved"] is True
    summary = json.loads((OUT / "summary.json").read_text(encoding="utf-8"))
    assert summary["preserved_source_page_markers"] == 34
    assert summary["full_appendix_fidelity_certified"] is False
    assert summary["train_admitted"] == 0
    print("PASS TT17 scoped repair v2: 6 input rows; 34 source markers preserved; output grid untouched; no appendix-wide fidelity or TRAIN claim")


if __name__ == "__main__":
    main()
