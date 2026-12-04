"""Read-only checks for the scoped C4 obligation-ledger derivative."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "reports/unified37-train-ready-controller-v1"
OUT = BASE / "obligation-ledger-v2"
SOURCE = BASE / "obligation-ledger.jsonl"
EXPECTED_SOURCE_SHA = "816e141e18a62dd620444382068b16c3b4a373f3e5569a8e812852f85f5eeeac"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rows(path: Path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8-sig").splitlines() if line.strip()]


def main() -> None:
    manifest = json.loads((OUT / "manifest.json").read_text(encoding="utf-8"))
    if sha(SOURCE) != EXPECTED_SOURCE_SHA or manifest["source_ledger_sha256"] != EXPECTED_SOURCE_SHA:
        raise SystemExit("FAIL: source ledger pin")
    for name, expected in manifest["outputs"].items():
        if sha(OUT / name) != expected:
            raise SystemExit(f"FAIL: output hash {name}")
    data = rows(OUT / "obligation-ledger-v2.jsonl")
    if len(data) != 15:
        raise SystemExit("FAIL: total obligation count")
    changed = [r for r in data if r["index"] in (8, 10)]
    if len(changed) != 2 or any(r["status"] != "resolved_scoped_obligation" for r in changed):
        raise SystemExit("FAIL: scoped search rows")
    if any("does not prove global absence" not in r["disposition"] for r in changed):
        raise SystemExit("FAIL: scoped limitations missing")
    c4_manifest = BASE / "nd218-220-closure-v1/manifest.json"
    if any(r["progress_evidence_sha256"].get("manifest.json") != sha(c4_manifest) for r in changed):
        raise SystemExit("FAIL: C4 evidence manifest hash")
    counts = {s: sum(r["status"] == s for r in data) for s in ("resolved_scoped_obligation", "blocked_remaining_evidence")}
    if counts != {"resolved_scoped_obligation": 6, "blocked_remaining_evidence": 9}:
        raise SystemExit(f"FAIL: counts {counts}")
    receipt = json.loads((OUT / "receipt.json").read_text(encoding="utf-8"))
    if receipt["new_splits"] or receipt["new_questions"] or receipt["train_admitted"] or receipt["provider_calls"]:
        raise SystemExit("FAIL: downstream/provider claim")
    print("PASS_SCOPED_C4_SEARCH: obligations 8 and 10 resolved only for bounded ledger+quarantine disposition; 9 blockers remain; no global absence, split, question, or TRAIN claim.")


if __name__ == "__main__":
    main()
