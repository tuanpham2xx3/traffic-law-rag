from __future__ import annotations

import hashlib
import json
from collections import Counter
from pathlib import Path

from tools.data.question_pool_admission_guard import load_source_gate

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
LEDGER = ROOT / "reports/question-pool-current-label-ledger-v2/per-question-ledger.jsonl"
ELIGIBLE = ROOT / "reports/question-pool-source-coverage-risk-closure-v1/dataset-source-eligible138.jsonl"
V55 = ROOT / "reports/question-pool-admission-audit-v55-codex/admission-audit.json"
DECISIONS = HERE / "codex-decisions-v2.jsonl"
OUT = HERE / "negative-ledger-v58-codex.jsonl"
SUMMARY = HERE / "summary-v58.json"
MANIFEST = HERE / "manifest-v58.json"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_jsonl(path: Path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def main() -> None:
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    summary = json.loads(SUMMARY.read_text(encoding="utf-8"))
    rows = read_jsonl(OUT)
    ledger = {row["id"]: row for row in read_jsonl(LEDGER)}
    eligible = {row["id"]: row for row in read_jsonl(ELIGIBLE)}
    decisions = read_jsonl(DECISIONS)
    v55 = json.loads(V55.read_text(encoding="utf-8"))
    gate = load_source_gate(ROOT)
    for item in manifest["inputs"].values():
        p = ROOT / item["path"]
        assert p.is_file() and sha(p) == item["sha256"]
    assert manifest["outputs"] == {OUT.name: sha(OUT), SUMMARY.name: sha(SUMMARY)}
    assert manifest["provider_calls"] == 0
    assert manifest["controller_admission"] is False and manifest["train_admitted"] is False
    assert len(rows) == len(ledger) == len(eligible) == 138
    assert set(ledger) == set(eligible) == {r["question_id"] for r in rows}
    assert len(decisions) == 96
    decision_by_q = {}
    for d in decisions:
        decision_by_q.setdefault(d["question_id"], []).append(d)
    assert len(decision_by_q) == 48 and all(len(v) == 2 for v in decision_by_q.values())
    dist = Counter()
    source_count = 0
    fresh_count = 0
    for row in rows:
        qid = row["question_id"]
        lrow, erow = ledger[qid], eligible[qid]
        assert row["row_sha256"] == erow["row_sha256"]
        assert row["fact_revision_sha256"] == lrow["fact_revision_sha256"] == erow["fact_revision_sha256"]
        assert row["historical_current_source_admitted_negative_count"] == len(row["historical_negative_ids"])
        assert row["historical_current_source_admitted_negative_count"] + len(row["codex_reviewed_replacements"]) == row["proposed_total_source_admitted_negative_count"]
        assert row["proposed_two_negative_floor"] is (row["proposed_total_source_admitted_negative_count"] >= 2)
        assert row["controller_admission"] is False and row["train_admitted"] is False
        assert row["codex_reviewed_replacements"] == sorted(decision_by_q.get(qid, []), key=lambda d: d["candidate_id"])
        for d in row["codex_reviewed_replacements"]:
            assert d["fact_revision_sha256"] == erow["fact_revision_sha256"]
            gate.require(erow, "negative", [{"id": d["candidate_id"], "canonical_family": d["canonical_family"], "chunk_id": d["chunk_id"]}])
        source_count += row["historical_current_source_admitted_negative_count"]
        fresh_count += len(row["codex_reviewed_replacements"])
        dist[row["proposed_total_source_admitted_negative_count"]] += 1
    assert source_count == 183 and fresh_count == 96
    assert dist == Counter({2: 135, 3: 3})
    assert summary["proposed_negative_count_distribution"] == {str(k): dist[k] for k in sorted(dist)}
    assert summary["questions_below_two_negative_floor_after_proposed_merge"] == 0
    assert v55["controller_snapshot"]["pending_dispositions"] == 178
    print("PASS v58: 138-row derived ledger; 183 historical source-admitted + 96 Codex-reviewed replacements; proposed floor 138/138; controller and TRAIN remain closed.")


if __name__ == "__main__":
    main()
