from __future__ import annotations

import hashlib
import json
from collections import Counter
from pathlib import Path

from tools.data.question_pool_admission_guard import load_source_gate

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_jsonl(path: Path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def main():
    report = json.loads((HERE / "admission-audit.json").read_text(encoding="utf-8"))
    manifest = json.loads((HERE / "manifest.json").read_text(encoding="utf-8"))
    assert report["provider_calls"] == manifest["provider_calls"] == 0
    assert manifest["outputs"]["admission-audit.json"] == sha(HERE / "admission-audit.json")
    for name, item in report["inputs"].items():
        path = ROOT / item["path"]
        assert path.is_file() and sha(path) == item["sha256"]
        assert manifest["inputs"][name] == item

    rows = read_jsonl(ROOT / report["inputs"]["label_ledger"]["path"])
    eligible = {row["id"]: row for row in read_jsonl(ROOT / report["inputs"]["eligible_source_inventory"]["path"])}
    gate = load_source_gate(ROOT)
    rejected, bins, total, valid_total = [], Counter(), 0, 0
    for row in rows:
        usable = 0
        for negative in row.get("negatives", []):
            total += 1
            okay = True
            for chunk_id in negative.get("chunk_ids", []):
                candidate = {"id": negative["id"], "canonical_family": negative["candidate_family"], "chunk_id": chunk_id}
                try:
                    gate.require(eligible[row["id"]], "negative", [candidate])
                except ValueError as exc:
                    okay = False
                    rejected.append({"question_id": row["id"], "negative_id": negative["id"],
                                     "candidate_family": negative["candidate_family"], "chunk_id": chunk_id,
                                     "reason": str(exc)})
            if okay and negative.get("label") == "negative":
                usable += 1
                valid_total += 1
        bins[usable] += 1
    findings = report["findings"]
    assert findings["ledger_questions"] == len(rows) == 138
    assert findings["historical_negative_units"] == total == 300
    assert findings["negative_units_backed_by_actually_admitted_train_chunk"] == valid_total == 183
    assert findings["negative_units_rejected_by_current_train_admission_gate"] == total - valid_total == 117
    assert findings["questions_by_admitted_negative_count"] == {str(k): bins[k] for k in sorted(bins)} == {"0": 45, "1": 3, "2": 90}
    assert findings["questions_meeting_two_negative_floor_by_current_source_gate"] == 90
    assert findings["questions_below_two_negative_floor"] == 48
    assert findings["distinct_questions_affected"] == 48
    assert findings["distinct_rejected_chunk_ids"] == 35
    assert report["rejected_candidates"] == rejected
    assert report["controller_snapshot"]["train_ready"] is False
    print("PASS: v55 source-admission reconciliation; 300 negative units -> 183 source-admitted, 117 rejected; 48 questions below 2 admitted negatives; no admission granted.")


if __name__ == "__main__":
    main()
