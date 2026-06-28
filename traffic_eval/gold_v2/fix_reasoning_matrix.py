"""Restore the Gold v2 reasoning matrix after source-quality polish."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
GOLD_FILES = [
    ROOT / "evals" / "gold" / "dev.yaml",
    ROOT / "evals" / "gold" / "validation.yaml",
    ROOT / "evals" / "gold" / "test.yaml",
]
MANIFEST = ROOT / "evals" / "gold" / "manifest.json"


def main() -> int:
    datasets = []
    changed = False
    for path in GOLD_FILES:
        dataset = yaml.safe_load(path.read_text(encoding="utf-8"))
        for case in dataset.get("cases") or []:
            if case.get("id") == "gqv2_rag_tt65_motorbike_restore_points":
                case["reasoning_type"] = "single_hop"
                changed = True
        path.write_text(yaml.safe_dump(dataset, allow_unicode=True, sort_keys=False), encoding="utf-8")
        datasets.append((path, dataset))

    if MANIFEST.exists():
        manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
        for path, dataset in datasets:
            split = next(iter({case["split"] for case in dataset.get("cases") or []}))
            manifest["splits"][split]["sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
        MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")

    print("changed", changed)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
