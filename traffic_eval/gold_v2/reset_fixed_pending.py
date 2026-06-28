"""Reset recently fixed human-rejected cases to pending approval."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import yaml

from traffic_eval.gold_v2.apply_human_rejections import UPDATES


ROOT = Path(__file__).resolve().parents[1]
GOLD_FILES = [
    ROOT / "evals" / "gold" / "dev.yaml",
    ROOT / "evals" / "gold" / "validation.yaml",
    ROOT / "evals" / "gold" / "test.yaml",
]
MANIFEST = ROOT / "evals" / "gold" / "manifest.json"


def main() -> int:
    reset_ids = set(UPDATES)
    seen: set[str] = set()
    datasets = []
    for path in GOLD_FILES:
        dataset = yaml.safe_load(path.read_text(encoding="utf-8"))
        for case in dataset.get("cases") or []:
            if case.get("id") in reset_ids:
                case["status"] = "source_verified"
                review = dict(case.get("review") or {})
                review["human_approval"] = "pending"
                review["reviewer"] = None
                case["review"] = review
                seen.add(case["id"])
        path.write_text(yaml.safe_dump(dataset, allow_unicode=True, sort_keys=False), encoding="utf-8")
        datasets.append((path, dataset))
    missing = reset_ids - seen
    if missing:
        raise SystemExit(f"missing reset targets: {sorted(missing)}")
    if MANIFEST.exists():
        manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
        for path, dataset in datasets:
            split = next(iter({case["split"] for case in dataset.get("cases") or []}))
            manifest["splits"][split]["sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
        MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")
    print(f"reset {len(seen)} cases")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
