"""Create a scoped obligation-ledger derivative from independently verified receipts."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "reports/unified37-train-ready-controller-v1"
SOURCE = BASE / "obligation-ledger.jsonl"
C4_DIR = BASE / "nd218-220-closure-v1"
OUT = BASE / "obligation-ledger-v2"
EXPECTED_SOURCE_SHA = "816e141e18a62dd620444382068b16c3b4a373f3e5569a8e812852f85f5eeeac"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_rows(path: Path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8-sig").splitlines() if line.strip()]


def write_json(path: Path, obj) -> None:
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    source_hash = sha(SOURCE)
    if EXPECTED_SOURCE_SHA and source_hash != EXPECTED_SOURCE_SHA:
        raise SystemExit("Frozen source ledger changed; create a new reviewed revision.")
    manifest = json.loads((C4_DIR / "manifest.json").read_text(encoding="utf-8"))
    for name, expected in manifest["outputs"].items():
        if sha(C4_DIR / name) != expected:
            raise SystemExit(f"C4 receipt output hash mismatch: {name}")
    edge_rows = read_rows(C4_DIR / "edge-dispositions.jsonl")
    search = json.loads((C4_DIR / "search-ledger.json").read_text(encoding="utf-8"))
    reconciliation = json.loads((C4_DIR / "instrument-edition-reconciliation.json").read_text(encoding="utf-8"))
    if {x.get("target_instrument") for x in edge_rows} != {"ND-218-2026", "ND-220-2026"}:
        raise SystemExit("C4 target queue incomplete")
    if len(edge_rows) != 2 or not all(x.get("disposition") == "QUARANTINED_NO_EXACT_INBOUND_EDGE_WITNESS" for x in edge_rows):
        raise SystemExit("C4 unresolved queues lack explicit quarantine disposition")
    local = {x["target_instrument"]: x for x in search["local_scans"]}
    if set(local) != {"ND-218-2026", "ND-220-2026"} or any(x["exact_citation_hits"] != 0 for x in local.values()):
        raise SystemExit("C4 bounded local reverse scan is not complete for both targets")
    if search["declared_relation_candidate_count"] != 0 or search["discovery_candidate_count"] != 0:
        raise SystemExit("Unexpected C4 candidate requires re-adjudication")
    if search.get("provider_calls") != 0 or manifest.get("provider_calls") != 0:
        raise SystemExit("Provider provenance mismatch")
    rows = read_rows(SOURCE)
    if len(rows) != 15:
        raise SystemExit("Expected frozen 15-obligation baseline")
    changed = []
    for index, row in enumerate(rows):
        item = row.get("item")
        task = item.get("task") if isinstance(item, dict) else None
        doc = item.get("doc_id") if isinstance(item, dict) else None
        if row.get("checkpoint") == "C4" and task == "incoming_reverse_search" and doc in {"ND-218-2026", "ND-220-2026"}:
            row = dict(row)
            row["status"] = "resolved_scoped_obligation"
            row["disposition"] = "Completed a bounded reverse-search ledger over frozen unified37 Markdown, declared relations, discovery mentions, and the listed official Gazette/government search records; no exact incoming edge surfaced in those searched scopes. This resolves only the bounded search-and-disposition task. It does not prove global absence of relations, current legal validity, or canonical/Gold/split safety; target remains quarantined pending that separate obligation."
            row["progress_evidence"] = [
                "reports/unified37-train-ready-controller-v1/nd218-220-closure-v1/manifest.json",
                "reports/unified37-train-ready-controller-v1/nd218-220-closure-v1/search-ledger.json",
                "reports/unified37-train-ready-controller-v1/nd218-220-closure-v1/edge-dispositions.jsonl",
            ]
            row["progress_evidence_sha256"] = {
                "manifest.json": sha(C4_DIR / "manifest.json"),
                "search-ledger.json": sha(C4_DIR / "search-ledger.json"),
                "edge-dispositions.jsonl": sha(C4_DIR / "edge-dispositions.jsonl"),
            }
            changed.append(row["index"])
            rows[index] = row
    if changed != [8, 10]:
        raise SystemExit(f"Expected only C4 incoming search obligations 8 and 10 to change; got {changed}")
    resolved = sum(x["status"] == "resolved_scoped_obligation" for x in rows)
    blocked = sum(x["status"] == "blocked_remaining_evidence" for x in rows)
    if (resolved, blocked) != (6, 9):
        raise SystemExit(f"Unexpected derivative ledger counts: {resolved} resolved, {blocked} blocked")
    ledger_path = OUT / "obligation-ledger-v2.jsonl"
    ledger_path.write_text("".join(json.dumps(x, ensure_ascii=False, separators=(",", ":")) + "\n" for x in rows), encoding="utf-8", newline="\n")
    receipt = {
        "schema": "unified37-obligation-ledger-derivative-v2",
        "source_ledger": "reports/unified37-train-ready-controller-v1/obligation-ledger.jsonl",
        "source_ledger_sha256": source_hash,
        "c4_manifest_sha256": sha(C4_DIR / "manifest.json"),
        "changed_indices": changed,
        "counts": {"total": len(rows), "resolved_scoped": resolved, "blocked_remaining_evidence": blocked},
        "meaning": "Only two bounded reverse-search tasks are completed. Their target edition and Gold/split impact remain blocked; no absence-of-law claim is made.",
        "new_splits": 0,
        "new_questions": 0,
        "train_admitted": 0,
        "provider_calls": 0,
    }
    write_json(OUT / "receipt.json", receipt)
    outputs = {p.name: sha(p) for p in (ledger_path, OUT / "receipt.json")}
    write_json(OUT / "manifest.json", {"schema": "unified37-obligation-ledger-derivative-manifest-v2", "source_ledger_sha256": source_hash, "outputs": outputs})
    print(json.dumps({"status": "PASS_SCOPED_C4_SEARCH", "changed_indices": changed, "resolved_scoped": resolved, "blocked": blocked, "new_train": 0}, indent=2))


if __name__ == "__main__":
    main()
