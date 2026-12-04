"""Read-only verifier for the pinned BCA source-format rebind revision."""
from __future__ import annotations

import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

from tools.data.unified37_bca_quote_rebind import BUNDLE, OUT, PRIOR, key_offsets, sha


def main() -> int:
    manifest_path = OUT / "manifest.json"
    if not manifest_path.is_file():
        raise SystemExit("FAIL: rebind manifest missing")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    for rel, expected in manifest["inputs"].items():
        path = Path(rel)
        if not path.is_absolute():
            path = Path(__file__).resolve().parents[2] / path
        if not path.is_file() or sha(path.read_bytes()) != expected:
            raise SystemExit(f"FAIL: input hash mismatch: {rel}")
    for name, expected in manifest["outputs"].items():
        path = OUT / name
        if not path.is_file() or sha(path.read_bytes()) != expected:
            raise SystemExit(f"FAIL: output hash mismatch: {name}")
    builder = Path(__file__).with_name("unified37_bca_quote_rebind.py")
    if sha(builder.read_bytes()) != manifest["builder_sha256"]:
        raise SystemExit("FAIL: builder hash mismatch")

    rows = [json.loads(line) for line in (OUT / "bindings.jsonl").read_text(encoding="utf-8").splitlines()]
    prior_rows = {row["edge_id"]: row for row in map(json.loads, (PRIOR / "bindings.jsonl").read_text(encoding="utf-8").splitlines())}
    sources = {row["source_id"]: row for row in map(json.loads, (BUNDLE / "sources.jsonl").read_text(encoding="utf-8").splitlines())
               if row["instrument_id"] in ("ND-236-2026", "ND-184-2025")}
    counts = Counter(row["status"] for row in rows)
    for row in rows:
        for match in row["matches"]:
            source = sources.get(match["source_id"])
            if source is None or source["markdown_sha256"] != match["source_sha256"]:
                raise SystemExit(f"FAIL: source identity mismatch: {row['edge_id']}")
            raw = (BUNDLE / match["markdown_path"]).read_bytes().decode("utf-8")
            excerpt = raw[match["character_start"]:match["character_end"]]
            if excerpt != match["raw_excerpt"] or sha(excerpt.encode()) != match["raw_excerpt_sha256"]:
                raise SystemExit(f"FAIL: offset/excerpt mismatch: {row['edge_id']}")
            prior = prior_rows.get(row["edge_id"])
            if prior is None or prior["source_doc"] != row["source_doc"]:
                raise SystemExit(f"FAIL: prior edge missing/mismatch: {row['edge_id']}")
            if key_offsets(excerpt)[0] != key_offsets(prior["source_quote"].get("quote") or "")[0]:
                raise SystemExit(f"FAIL: normalized source quote mismatch: {row['edge_id']}")
    summary = json.loads((OUT / "summary.json").read_text(encoding="utf-8"))
    if summary["records"] != len(rows) or summary["status_counts"] != dict(counts):
        raise SystemExit("FAIL: summary counts mismatch")
    if summary["closure_complete"] or summary["target_locator_reverified"] or summary["train_admitted"] != 0:
        raise SystemExit("FAIL: unsafe promotion flags")
    if summary["provider_calls"] != 0 or summary["reviewer"] != "Codex /root deterministic format-only rebind":
        raise SystemExit("FAIL: provenance mismatch")
    print(f"PASS BCA rebind verifier: {len(rows)} rows; {dict(counts)}; closure=false; TRAIN=0")
    return 0


if __name__ == "__main__":
    sys.exit(main())
